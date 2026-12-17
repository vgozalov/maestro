#!/usr/bin/env python3
# The local server of one page step, started by page.sh. Standard library only; it never opens an
# outside connection and never writes a file. Settings arrive on standard input, one
# "name<TAB>value" line each. It serves one page at a random address on 127.0.0.1 and prints:
#   url<TAB>ADDRESS                        once it listens
#   error<TAB>WHY                          when it cannot start
#   state<TAB>finished|closed|left|limit|stopped
#   component<TAB>loaded|failed|unknown<TAB>REASON     as the last page load reported it
#   reported<TAB>WHAT                      each error the component reported while working
#   left<TAB>ADDRESS                       where the page went (empty when the browser did not say)
#   answer<TAB>ROW<TAB>VALUE               the sent answers, else the last draft
# The address opens the page once: the first load gets an HttpOnly, SameSite=Strict cookie, and
# every later load and post needs it. Each load gets its own token; a post needs the cookie, the
# token of the last load and the page's own Host and Origin.
# "page-server.py --patterns" reads secret patterns, one per line, and prints why for each one it
# cannot use. gt check runs it, and the server refuses to start on such a pattern.
import hmac
import json
import os
import re
import secrets
import signal
import sys
import threading
import time
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer

MAX_BODY = 16384
MAX_TEXT = 2000
MAX_REPORTS = 5
LEFT_WITHIN = 2
COOKIE = "gt_page"
# Practice only: the stand-in may load and fetch nothing but this server. A real page gets no
# policy at all, so nothing here can block the service's scripts, frames, popups or sign-in windows.
PRACTICE_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-src 'none'; form-action 'self'; base-uri 'none'"
)
ALREADY_OPEN = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
    'content="width=device-width, initial-scale=1"><title>Guided test page</title></head>'
    '<body style="font:18px/1.5 system-ui,sans-serif;max-width:40rem;margin:0 auto;padding:1rem">'
    "<h1>This test page is already open in another tab or browser</h1><p>Use the tab where it first "
    "opened. If you did not open it anywhere else, go back to the terminal and press Ctrl-C: "
    "someone else on this computer may have opened it first.</p></body></html>"
).encode("utf-8")
# POSIX classes as the C locale reads them: patterns are written for grep -E and sed -E.
CLASSES = {
    "alnum": "A-Za-z0-9", "alpha": "A-Za-z", "blank": " \\t", "cntrl": "\\x00-\\x1f\\x7f",
    "digit": "0-9", "graph": "!-~", "lower": "a-z", "print": " -~", "punct": "!-/:-@\\[-`{-~",
    "space": " \\t\\n\\r\\f\\v", "upper": "A-Z", "xdigit": "0-9A-Fa-f",
}
STOP = []


def one_line(value):
    return re.sub(r"[\t\r\n]+", " ", value).strip()[:MAX_TEXT]


def same(given, kept):
    return isinstance(given, str) and bool(kept) and hmac.compare_digest(given.encode("utf-8"), kept.encode("utf-8"))


def bracket(pattern, i):
    """The ERE bracket expression whose "[" is at i - 1, as Python re, and the index after it."""
    out = ["["]
    if pattern.startswith("^", i):
        out.append("^")
        i += 1
    start = i
    while i < len(pattern) and (pattern[i] != "]" or i == start):
        if pattern.startswith("[:", i):
            end = pattern.find(":]", i + 2)
            name = pattern[i + 2:end] if end > 0 else ""
            if name not in CLASSES:
                raise ValueError("[:%s:] is not a character class" % name)
            out.append(CLASSES[name])
            i = end + 2
            continue
        out.append("\\" + pattern[i] if pattern[i] in "\\[]&|~" else pattern[i])
        i += 1
    if i >= len(pattern):
        raise ValueError("a [ is not closed")
    return "".join(out) + "]", i + 1


def compile_pattern(pattern):
    out, i = [], 0
    try:
        while i < len(pattern):
            if pattern[i] == "[":
                part, i = bracket(pattern, i + 1)
            else:
                step = 2 if pattern[i] == "\\" else 1
                part, i = pattern[i:i + step], i + step
            out.append(part)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            return re.compile("".join(out))
    except (re.error, ValueError, Warning) as why:
        raise ValueError("the page server cannot use the secret pattern %s (%s)" % (pattern, why)) from None


def read_settings(stream):
    settings = {"do": [], "ask": [], "pattern": [], "values": {}}
    for line in stream:
        name, _, value = line.rstrip("\n").partition("\t")
        if name in ("do", "ask", "pattern"):
            settings[name].append(value)
        elif name == "value":
            key, _, secret = value.partition("\t")
            settings["values"][key] = secret
        else:
            settings[name] = value
    return settings


class Page:
    def __init__(self, settings):
        self.practice = settings.get("practice") == "1"
        self.title = settings.get("title", "")
        self.values = settings["values"]
        self.base = "/" + secrets.token_hex(16) + "/"
        self.lock = threading.Lock()
        self.cookie = self.token = ""
        self.spent = set()
        self.final = self.over = False
        self.answers = {}
        self.component, self.reported, self.left = ["unknown", ""], [], None
        self.closed_at = self.left_at = None
        self.host = self.origin = ""
        self.ask = []
        for line in settings["ask"]:
            parts = line.split("|")
            self.ask.append({"row": parts[0], "question": parts[1], "choices": parts[2:]})
        self.rows = [a["row"] for a in self.ask]
        self.choices = {a["row"]: a["choices"] + ["cannot tell"] for a in self.ask if a["choices"]}
        self.do = settings["do"]
        self.patterns = [compile_pattern(p) for p in settings["pattern"]]
        self.exact = [v for k, v in self.values.items() if k == "session" and v]
        with open(settings["shell"], encoding="utf-8") as f:
            shell = f.read()
        with open(settings["page"], encoding="utf-8") as f:
            part = f.read()
        head, mark, tail = shell.partition("<!--GT_COMPONENT-->")
        if not mark or "/*GT_CONFIG*/null" not in head:
            raise ValueError("page.html has no place for the component")
        self.head, self.tail = head, part + tail
        self.seconds = int(settings.get("seconds", "900"))
        self.grace = int(settings.get("grace", "30"))

    def secret_in(self, text):
        return any(e in text for e in self.exact) or any(p.search(text) for p in self.patterns)

    def redact(self, text):
        for e in self.exact:
            text = text.replace(e, "REDACTED")
        for p in self.patterns:
            text = p.sub("REDACTED", text)
        return text

    def text(self, data, name):
        value = data.get(name)
        return self.redact(one_line(value))[:300] if isinstance(value, str) else ""

    def clean_answers(self, raw):
        """The answers to this page's rows, and the rows whose answer is not one of their choices."""
        if not isinstance(raw, dict):
            return {}, []
        answers = {r: one_line(raw[r]) for r in self.rows if isinstance(raw.get(r), str)}
        bad = [r for r, v in answers.items() if r in self.choices and v not in self.choices[r]]
        return {r: v for r, v in answers.items() if r not in bad}, bad

    def load(self, path, cookie):
        """A GET: the page and its values for the browser that loaded it first, else no values."""
        if path != self.base or self.final or self.over:
            return 404, None, None
        first = not self.cookie
        if first:
            self.cookie = secrets.token_hex(16)
        elif not same(cookie, self.cookie):
            return 409, ALREADY_OPEN, None
        if self.token:
            self.spent.add(self.token)
        self.token = secrets.token_hex(16)
        self.closed_at = None
        self.component, self.reported, self.left = ["unknown", ""], [], None
        config = {
            "practice": self.practice, "title": self.title, "do": self.do, "ask": self.ask,
            "token": self.token, "values": self.values,
            "seconds": max(0, int(self.deadline - time.monotonic())),
        }
        text = json.dumps(config)
        for char, code in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
            text = text.replace(char, code)
        page = self.head.replace("/*GT_CONFIG*/null", text, 1) + self.tail
        return 200, page.encode("utf-8"), self.cookie if first else None

    def post(self, event, cookie, data):
        if self.final or self.over:
            return 410, {"error": "over"}
        token = data.get("token")
        if not same(cookie, self.cookie) or not isinstance(token, str):
            return 403, {}
        if not same(token, self.token):
            return (409, {"error": "replaced"}) if token in self.spent else (403, {})
        return self.event(data) if event else self.submit(data)

    def event(self, data):
        kind, now = data.get("kind"), time.monotonic()
        if kind not in ("left", "closed"):
            self.left = None
        if kind == "draft":
            self.answers = {r: self.redact(v) for r, v in self.clean_answers(data.get("answers"))[0].items()}
        elif kind == "loaded":
            if self.component[0] != "failed":
                self.component = ["loaded", ""]
        elif kind == "failed":
            self.component = ["failed", self.text(data, "reason") or "no reason given"]
        elif kind == "reported":
            what = self.text(data, "what") or "an error with no description"
            if what not in self.reported and len(self.reported) < MAX_REPORTS:
                self.reported.append(what)
        elif kind == "left":
            to = data.get("to") if isinstance(data.get("to"), str) else ""
            self.left, self.left_at = self.redact(one_line(re.split(r"[?#]", to)[0]))[:300], now
        elif kind == "closed":
            self.closed_at = now
            if self.left is not None and now - self.left_at > LEFT_WITHIN:
                self.left = None
        else:
            return 400, {"error": "unknown event"}
        return 200, {"ok": True}

    def submit(self, data):
        answers, bad = self.clean_answers(data.get("answers"))
        if bad:
            return 422, {"choice": bad}
        flagged = [r for r, v in answers.items() if self.secret_in(v)]
        if flagged:
            return 422, {"secret": flagged}
        self.answers = answers
        self.final = True
        return 200, {"saved": True}

    def end_state(self, parent):
        now = time.monotonic()
        if self.final:
            return "finished"
        if STOP or os.getppid() != parent:
            return "stopped"
        if now >= self.deadline:
            return "limit"
        if self.closed_at is not None and now - self.closed_at >= self.grace:
            return "closed" if self.left is None else "left"
        return ""


def cookie_of(headers):
    for part in (headers.get("Cookie") or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            return value
    return ""


def handler_for(page):
    class Handler(BaseHTTPRequestHandler):
        timeout = 10
        server_version = "guided-testing-page"
        sys_version = ""

        def log_message(self, *args):
            pass

        def reply(self, status, body=None, kind="application/json", cookie=None):
            data = body if isinstance(body, bytes) else json.dumps(body or {}).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            if cookie:
                self.send_header("Set-Cookie", "%s=%s; Path=%s; HttpOnly; SameSite=Strict" % (COOKIE, cookie, page.base))
            if page.practice:
                self.send_header("Content-Security-Policy", PRACTICE_POLICY)
            self.end_headers()
            self.wfile.write(data)

        def allowed(self, need_origin):
            if self.headers.get("Host") != page.host:
                return False
            origin = self.headers.get("Origin")
            return origin == page.origin if origin is not None or need_origin else True

        def do_GET(self):
            if not self.allowed(False):
                return self.reply(403)
            with page.lock:
                status, body, cookie = page.load(self.path, cookie_of(self.headers))
            self.reply(status, body, "text/html" if body else "application/json", cookie)

        def do_POST(self):
            if not self.allowed(True):
                return self.reply(403)
            if self.path not in (page.base + "event", page.base + "answers"):
                return self.reply(404)
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                return self.reply(415)
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self.reply(411)
            if length < 0 or length > MAX_BODY:
                return self.reply(413)
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
            except ValueError:
                return self.reply(400)
            if not isinstance(data, dict):
                return self.reply(400)
            with page.lock:
                status, body = page.post(self.path.endswith("/event"), cookie_of(self.headers), data)
            self.reply(status, body)

    return Handler


def say(*fields):
    sys.stdout.write("\t".join(fields) + "\n")
    sys.stdout.flush()


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer resolves the hostname here. This numeric loopback address needs no DNS.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def main():
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:] == ["--patterns"]:
        for line in sys.stdin:
            try:
                compile_pattern(line.rstrip("\n"))
            except ValueError as why:
                say(one_line(str(why)))
        return 0
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: STOP.append(1))
    parent = os.getppid()
    try:
        page = Page(read_settings(sys.stdin))
        server = LocalServer(("127.0.0.1", 0), handler_for(page))
    except (OSError, ValueError, KeyError, IndexError) as problem:
        say("error", one_line(str(problem)) or type(problem).__name__)
        return 1
    server.daemon_threads = True
    server.handle_error = lambda *_: None
    page.host = "127.0.0.1:%d" % server.server_address[1]
    page.origin = "http://" + page.host
    with page.lock:
        threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True).start()
        say("url", page.origin + page.base)
        page.deadline = time.monotonic() + page.seconds
    state = ""
    while not state:
        time.sleep(0.1)
        with page.lock:
            state = page.over = page.end_state(parent)
    server.shutdown()
    server.server_close()
    with page.lock:
        say("state", state)
        say("component", *page.component)
        for what in page.reported:
            say("reported", what)
        if state == "left":
            say("left", page.left)
        for row in page.rows:
            if row in page.answers:
                say("answer", row, page.answers[row])
    return 0


if __name__ == "__main__":
    sys.exit(main())
