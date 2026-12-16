#!/usr/bin/env python3
# The local server of one page step, started by page.sh. Standard library only; it never opens an
# outside connection and never writes a file. Settings arrive on standard input, one
# "name<TAB>value" line each. It serves one page at a random address on 127.0.0.1 and prints:
#   url<TAB>ADDRESS                        once it listens
#   error<TAB>WHY                          when it cannot start
#   state<TAB>finished|closed|limit|stopped
#   component<TAB>loaded|failed|unknown<TAB>REASON
#   answer<TAB>ROW<TAB>VALUE               the sent answers, else the last draft
import hmac
import json
import os
import re
import secrets
import signal
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_BODY = 16384
MAX_TEXT = 2000
# Practice only: the stand-in may reach nothing but this server. A real page gets no policy at
# all, so nothing here can block the service's scripts, frames, popups or sign-in windows.
PRACTICE_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-src 'none'; form-action 'self'; base-uri 'none'"
)
STOP = []


def one_line(value):
    return re.sub(r"[\t\r\n]+", " ", value).strip()[:MAX_TEXT]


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
        self.token = ""
        self.final = False
        self.answers = {}
        self.component = ["unknown", ""]
        self.closed_at = None
        self.host = self.origin = ""
        self.ask = []
        for line in settings["ask"]:
            parts = line.split("|")
            self.ask.append({"row": parts[0], "question": parts[1], "choices": parts[2:]})
        self.rows = [a["row"] for a in self.ask]
        self.do = settings["do"]
        self.patterns = []
        for pattern in settings["pattern"]:
            try:
                self.patterns.append(re.compile(pattern))
            except re.error:
                pass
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
        self.deadline = time.monotonic() + self.seconds

    def secret_in(self, text):
        return any(e in text for e in self.exact) or any(p.search(text) for p in self.patterns)

    def redact(self, text):
        for e in self.exact:
            text = text.replace(e, "REDACTED")
        for p in self.patterns:
            text = p.sub("REDACTED", text)
        return text

    def clean_answers(self, raw):
        if not isinstance(raw, dict):
            return {}
        return {r: one_line(raw[r]) for r in self.rows if isinstance(raw.get(r), str)}

    def serve(self):
        self.token = secrets.token_hex(16)
        self.closed_at = None
        config = {
            "practice": self.practice, "title": self.title, "do": self.do, "ask": self.ask,
            "token": self.token, "values": self.values,
            "seconds": max(0, int(self.deadline - time.monotonic())),
        }
        text = json.dumps(config)
        for char, code in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
            text = text.replace(char, code)
        return self.head.replace("/*GT_CONFIG*/null", text, 1) + self.tail

    def event(self, data):
        kind = data.get("kind")
        if kind == "draft":
            self.answers = {r: self.redact(v) for r, v in self.clean_answers(data.get("answers")).items()}
        elif kind == "loaded":
            if self.component[0] != "failed":
                self.component = ["loaded", ""]
        elif kind == "failed":
            reason = data.get("reason") if isinstance(data.get("reason"), str) else ""
            self.component = ["failed", self.redact(one_line(reason)) or "no reason given"]
        elif kind == "closed":
            self.closed_at = time.monotonic()
        elif kind == "opened":
            self.closed_at = None
        else:
            return 400, {"error": "unknown event"}
        return 200, {"ok": True}

    def submit(self, data):
        answers = self.clean_answers(data.get("answers"))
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
            return "closed"
        return ""


def handler_for(page):
    class Handler(BaseHTTPRequestHandler):
        timeout = 10
        server_version = "guided-testing-page"
        sys_version = ""

        def log_message(self, *args):
            pass

        def reply(self, status, body=None, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body or {}).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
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
            if self.path != page.base or page.final:
                return self.reply(404)
            self.reply(200, page.serve().encode("utf-8"), "text/html")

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
            token = data.get("token") if isinstance(data, dict) else None
            if not isinstance(token, str) or not page.token or not hmac.compare_digest(token.encode("utf-8"), page.token.encode("utf-8")):
                return self.reply(403)
            if page.final:
                return self.reply(409)
            status, body = page.event(data) if self.path.endswith("/event") else page.submit(data)
            self.reply(status, body)

    return Handler


def say(*fields):
    sys.stdout.write("\t".join(fields) + "\n")
    sys.stdout.flush()


def main():
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: STOP.append(1))
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parent = os.getppid()
    try:
        page = Page(read_settings(sys.stdin))
        server = HTTPServer(("127.0.0.1", 0), handler_for(page))
    except (OSError, ValueError, KeyError, IndexError) as problem:
        say("error", one_line(str(problem)) or type(problem).__name__)
        return 1
    server.timeout = 0.2
    server.handle_error = lambda *_: None
    page.host = "127.0.0.1:%d" % server.server_address[1]
    page.origin = "http://" + page.host
    say("url", page.origin + page.base)
    state = ""
    while not state:
        server.handle_request()
        state = page.end_state(parent)
    server.server_close()
    say("state", state)
    say("component", *page.component)
    for row in page.rows:
        if row in page.answers:
            say("answer", row, page.answers[row])
    return 0


if __name__ == "__main__":
    sys.exit(main())
