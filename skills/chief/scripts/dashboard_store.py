"""The chief dashboard's store: one SQLite file holding what the board needs from Claude Code's transcripts and
Codex's logs, so a request never parses a transcript, and the final card of every finished or archived run, so
it stays readable after its transcripts or worktree are gone.

Transcripts are read incrementally. Each file's byte offset is kept with a checksum of the bytes just before it;
only lines appended since are parsed. A file that shrank, was replaced, or whose bytes before the offset changed
is read again from the start. A last line without its newline is taken only once it parses as JSON, so a line
still being written is read on the next pass.

What a transcript line means is not decided here: the caller's `facts(line_text, line_number)` returns it.
"""
import hashlib
import json
import os
import re
import sqlite3
import threading

SCHEMA_VERSION = 6
CHECK_BYTES = 256  # bytes before the offset whose checksum proves the file was only appended to
RUN_TOKEN = re.compile(r"\d{8}-\d{4}[A-Za-z0-9-]*")  # a run id, or the start of one
RUNS_MARK = "/.chief/runs/"
DIR_REACH = 1024  # how far back from a run folder mention its path may start

TRANSCRIPT_TABLES = """
CREATE TABLE IF NOT EXISTS files(
  id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, size INTEGER, mtime_ns INTEGER, ino INTEGER, offset INTEGER, lines INTEGER,
  checksum TEXT, version INTEGER, head_ok INTEGER, head TEXT, last_text TEXT, ours INTEGER,
  custom_title TEXT, ai_title TEXT, cwd TEXT, kept INTEGER);
CREATE TABLE IF NOT EXISTS records(
  file INTEGER, line INTEGER, ts TEXT, at REAL, side INTEGER, kind TEXT, key TEXT, msg INTEGER, msg_id TEXT,
  model TEXT, usage INTEGER, input NUMERIC, output NUMERIC, cache_read NUMERIC, cache_create NUMERIC,
  write_1h NUMERIC, write_5m NUMERIC, stop TEXT, acts TEXT, PRIMARY KEY(file, line)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS mentions(file INTEGER, kind TEXT, text TEXT, PRIMARY KEY(file, kind, text)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS mentions_by_text ON mentions(kind, text);
CREATE TABLE IF NOT EXISTS codex_logs(path TEXT PRIMARY KEY, size INTEGER, mtime_ns INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS context(
  file INTEGER, line INTEGER, at REAL, part TEXT, ref TEXT, name TEXT, chars INTEGER, PRIMARY KEY(file, line, part, ref)) WITHOUT ROWID;
"""
KEPT_TABLES = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS cards(key TEXT PRIMARY KEY, card TEXT, saved_at TEXT, digest TEXT);
"""
RECORD_FIELDS = ("ts", "at", "side", "kind", "key", "msg", "msg_id", "model", "usage", "input", "output", "cache_read",
                 "cache_create", "write_1h", "write_5m", "stop", "acts")


def mentions_in(line):
    """(run id tokens, text around run folder paths) a raw transcript line mentions."""
    ids = set(RUN_TOKEN.findall(line)) if "-" in line else set()
    dirs, at = set(), line.find(RUNS_MARK)
    while at != -1:
        start = max(line.rfind('"', 0, at) + 1, at - DIR_REACH, 0)
        token = RUN_TOKEN.match(line, at + len(RUNS_MARK))
        end = token.end() if token else at + len(RUNS_MARK)
        dirs.add(line[start:end])
        at = line.find(RUNS_MARK, end)
    return ids, dirs


class Store:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        if path != ":memory:":
            os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
        created = path != ":memory:" and not os.path.exists(path)
        self.db = sqlite3.connect(path, timeout=30, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        if created:
            os.chmod(path, 0o600)
        if self.db.execute("PRAGMA auto_vacuum").fetchone()[0] != 2:  # let prune() hand freed pages back to the disk
            self.db.execute("PRAGMA auto_vacuum=INCREMENTAL")
            self.db.execute("VACUUM")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(KEPT_TABLES)
        version = self.meta("schema")
        if version != str(SCHEMA_VERSION):  # transcript tables are derived: rebuild them; saved cards are kept
            self.db.executescript("DROP TABLE IF EXISTS files; DROP TABLE IF EXISTS records; DROP TABLE IF EXISTS mentions;"
                                  " DROP TABLE IF EXISTS codex_logs; DROP TABLE IF EXISTS context;")
            self.set_meta("schema", str(SCHEMA_VERSION))
        self.db.executescript(TRANSCRIPT_TABLES)

    def close(self):
        with self.lock:
            self.db.close()

    # ---- meta and saved cards ------------------------------------------------------------------

    def meta(self, key, default=None):
        with self.lock:
            row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_meta(self, key, value):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES(?, ?)", (key, value))

    def save_card(self, key, card, saved_at):
        """Keep a run's card; written only when it changed. Returns whether it was written."""
        text = json.dumps(card, sort_keys=True)
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
        with self.lock:
            row = self.db.execute("SELECT digest FROM cards WHERE key = ?", (key,)).fetchone()
            if row and row["digest"] == digest:
                return False
            self.db.execute("INSERT OR REPLACE INTO cards VALUES(?, ?, ?, ?)", (key, text, saved_at, digest))
        return True

    def card(self, key):
        with self.lock:
            row = self.db.execute("SELECT card FROM cards WHERE key = ?", (key,)).fetchone()
        return json.loads(row["card"]) if row else None

    def cards(self):
        """Every saved card, keyed by run key."""
        with self.lock:
            rows = self.db.execute("SELECT key, card FROM cards").fetchall()
        return {row["key"]: json.loads(row["card"]) for row in rows}

    def card_keys(self):
        with self.lock:
            return {row["key"] for row in self.db.execute("SELECT key FROM cards")}

    def forget_card(self, key):
        with self.lock:
            self.db.execute("DELETE FROM cards WHERE key = ?", (key,))

    # ---- transcripts ---------------------------------------------------------------------------

    def file(self, path):
        with self.lock:
            row = self.db.execute("SELECT * FROM files WHERE path = ?", (path,)).fetchone()
        return dict(row) if row else None

    def sync(self, path, facts, main=False):
        """Bring a transcript's rows up to date and return its file row. Raises OSError when it cannot be read.

        A main session (main=True) keeps its records and run mentions only once it is a chief's (`ours`): any other
        chat is tracked by its offset alone, and read again from the start the moment it becomes a chief's."""
        for _ in range(3):  # another process may write the same file's rows between our read and our write
            stat = os.stat(path)
            known = self.file(path)
            if known and (known["size"], known["mtime_ns"], known["ino"]) == (stat.st_size, stat.st_mtime_ns, stat.st_ino):
                return known
            with open(path, "rb") as handle:
                fresh = not known or known["ino"] != stat.st_ino or stat.st_size < known["offset"] or not self._same_prefix(handle, known)
                result = self._read(handle, path, facts, None if fresh else known, main)
                if main and not fresh and not known["kept"] and result["state"]["ours"]:
                    fresh, result = True, self._read(handle, path, facts, None, main)  # it just became a chief's
            if self._write(path, stat, known, fresh, result, main):
                return self.file(path)
        raise OSError(f"{path} kept changing while it was read")

    @staticmethod
    def _checksum(handle, offset):
        handle.seek(max(offset - CHECK_BYTES, 0))
        return hashlib.sha1(handle.read(min(offset, CHECK_BYTES))).hexdigest()

    def _same_prefix(self, handle, known):
        return self._checksum(handle, known["offset"]) == known["checksum"]

    def _read(self, handle, path, facts, known, main):
        offset, line_no = (known["offset"], known["lines"]) if known else (0, 0)
        handle.seek(offset)
        rows, ids, dirs, parts = [], set(), set(), []
        state = {key: (known or {}).get(key) for key in ("head_ok", "head", "last_text", "ours", "custom_title", "ai_title", "cwd")}
        for raw in handle:
            complete = raw.endswith(b"\n")
            text = raw.decode("utf-8", errors="replace")
            found = facts(text, line_no)
            if not complete and found.get("parsed") is not True:
                break  # a line still being written: read it next time
            offset += len(raw)
            if found.get("record"):
                rows.append((line_no,) + tuple(found["record"][field] for field in RECORD_FIELDS))
            at = (found.get("record") or {}).get("at", found.get("at"))
            parts.extend((line_no, at, part, ref, name, chars) for part, ref, name, chars in found.get("context") or ())
            if "head_ok" in found and state["head_ok"] is None:  # the first line that offers one gives the head
                state["head_ok"], state["head"] = int(bool(found["head_ok"])), found.get("head")
            for key in ("last_text", "custom_title", "ai_title"):
                if found.get(key):
                    state[key] = found[key]
            if found.get("cwd") and not state["cwd"]:
                state["cwd"] = found["cwd"]
            if found.get("ours"):
                state["ours"] = 1
            if main:
                more_ids, more_dirs = mentions_in(text)
                ids |= more_ids
                dirs |= more_dirs
            line_no += 1
        checksum = self._checksum(handle, offset)
        return {"offset": offset, "lines": line_no, "checksum": checksum, "rows": rows, "ids": ids, "dirs": dirs, "parts": parts, "state": state}

    def _write(self, path, stat, known, fresh, result, main):
        """Rows are keyed by the file's id, not its path: a path is written once, in `files`."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                now = self.db.execute("SELECT id, offset, version FROM files WHERE path = ?", (path,)).fetchone()
                expected = (known["offset"], known["version"]) if known else None
                if ((now["offset"], now["version"]) if now else None) != expected:  # another process got there first
                    self.db.execute("ROLLBACK")
                    return False
                file_id = now["id"] if now else self.db.execute("INSERT INTO files(path) VALUES(?)", (path,)).lastrowid
                if fresh:
                    for table in ("records", "mentions", "context"):
                        self.db.execute(f"DELETE FROM {table} WHERE file = ?", (file_id,))
                kept = 0 if main and not result["state"]["ours"] else 1
                if not kept:
                    result = {**result, "rows": [], "ids": set(), "dirs": set(), "parts": []}
                self.db.executemany(f"INSERT OR REPLACE INTO records VALUES({','.join('?' * (2 + len(RECORD_FIELDS)))})",
                                    [(file_id,) + row for row in result["rows"]])
                self.db.executemany("INSERT OR REPLACE INTO context VALUES(?, ?, ?, ?, ?, ?, ?)", [(file_id,) + part for part in result["parts"]])
                self.db.executemany("INSERT OR IGNORE INTO mentions VALUES(?, 'id', ?)", [(file_id, text) for text in result["ids"]])
                self.db.executemany("INSERT OR IGNORE INTO mentions VALUES(?, 'dir', ?)", [(file_id, text) for text in result["dirs"]])
                state = result["state"]
                self.db.execute("UPDATE files SET size = ?, mtime_ns = ?, ino = ?, offset = ?, lines = ?, checksum = ?, version = ?,"
                                " head_ok = ?, head = ?, last_text = ?, ours = ?, custom_title = ?, ai_title = ?, cwd = ?, kept = ? WHERE id = ?", (
                    stat.st_size, stat.st_mtime_ns, stat.st_ino, result["offset"], result["lines"], result["checksum"],
                    (known["version"] if known else 0) + 1, state["head_ok"], state["head"], state["last_text"],
                    state["ours"] or 0, state["custom_title"], state["ai_title"], state["cwd"], kept, file_id))
                self.db.execute("COMMIT")
                return True
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def records(self, path, from_line=0):
        with self.lock:
            return self.db.execute(f"SELECT line, {', '.join(RECORD_FIELDS)} FROM records WHERE file = (SELECT id FROM files WHERE path = ?) AND line >= ? ORDER BY line",
                                   (path, from_line)).fetchall()

    def context(self, path):
        """What each line of a transcript added to the context: (line, at, part, ref, name, chars), in order."""
        with self.lock:
            return self.db.execute("SELECT line, at, part, ref, name, chars FROM context WHERE file = (SELECT id FROM files WHERE path = ?) ORDER BY line", (path,)).fetchall()

    def names_run(self, path, run_id):
        """Whether the transcript mentions the run id."""
        with self.lock:
            return self.db.execute("SELECT 1 FROM mentions WHERE file = (SELECT id FROM files WHERE path = ?) AND kind = 'id' AND text >= ? AND text < ? LIMIT 1",
                                   (path, run_id, run_id + "\uffff")).fetchone() is not None

    def names_dir(self, path, run_dir):
        """Whether the transcript mentions the run's folder by its path."""
        with self.lock:
            rows = self.db.execute("SELECT text FROM mentions WHERE file = (SELECT id FROM files WHERE path = ?) AND kind = 'dir'", (path,)).fetchall()
        return any(run_dir in row["text"] for row in rows)

    def files_naming(self, run_id):
        """Transcripts that mention the run id."""
        with self.lock:
            rows = self.db.execute("SELECT DISTINCT files.path FROM mentions JOIN files ON files.id = mentions.file"
                                   " WHERE mentions.kind = 'id' AND mentions.text >= ? AND mentions.text < ?",
                                   (run_id, run_id + "\uffff")).fetchall()
        return {row["path"] for row in rows}

    # ---- Codex logs ----------------------------------------------------------------------------

    def codex_log(self, path, read):
        """read(path) for a Codex event log, remembered until the log changes."""
        stat = os.stat(path)
        with self.lock:
            row = self.db.execute("SELECT size, mtime_ns, data FROM codex_logs WHERE path = ?", (path,)).fetchone()
        if row and (row["size"], row["mtime_ns"]) == (stat.st_size, stat.st_mtime_ns):
            return json.loads(row["data"])
        data = read(path)
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO codex_logs VALUES(?, ?, ?, ?)", (path, stat.st_size, stat.st_mtime_ns, json.dumps(data)))
        return data

    # ---- upkeep --------------------------------------------------------------------------------

    def prune(self, before_ns):
        """Forget transcripts and Codex logs last written before `before_ns`, and those that no longer exist, then
        hand the freed pages back to the disk. A forgotten file is read again from the start if it is ever needed.
        Returns how many files were forgotten."""
        def gone(row):
            return (row["mtime_ns"] or 0) < before_ns or not os.path.exists(row["path"])
        with self.lock:
            files = [row["id"] for row in self.db.execute("SELECT id, path, mtime_ns FROM files") if gone(row)]
            logs = [row["path"] for row in self.db.execute("SELECT path, mtime_ns FROM codex_logs") if gone(row)]
        if not files and not logs:
            return 0
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                for table in ("records", "mentions", "context"):
                    self.db.executemany(f"DELETE FROM {table} WHERE file = ?", [(file_id,) for file_id in files])
                self.db.executemany("DELETE FROM files WHERE id = ?", [(file_id,) for file_id in files])
                self.db.executemany("DELETE FROM codex_logs WHERE path = ?", [(path,) for path in logs])
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("PRAGMA incremental_vacuum")
        return len(files) + len(logs)

    def size(self):
        try:
            return sum(os.path.getsize(self.path + suffix) for suffix in ("", "-wal") if os.path.exists(self.path + suffix))
        except OSError:
            return None
