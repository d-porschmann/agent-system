#!/usr/bin/env python3
"""Record and read HTTP traffic from Charles Proxy, with sensitive data
masked before anyone (or any AI) reads it.

Usage:
  traffic.py start [--clear]          start recording, optionally clear first
  traffic.py stop                     save a masked copy, then stop recording
  traffic.py summary [--host TEXT]    one line per request
  traffic.py show N [--host TEXT]     details of request N from the summary

Charles listens on 127.0.0.1:8888. The web interface login is read from
~/.charles.config and never printed. A masked copy of the export is saved
in /tmp/opencode/charles/ for later reading.
"""

import base64
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PROXY = "http://127.0.0.1:8888"
CONFIG = Path.home() / ".charles.config"
OUTPUT = Path("/tmp/opencode/charles")

MASK = "[masked]"
SENSITIVE_NAME = re.compile(
    r"auth|token|secret|password|passwd|cookie|session|api[-_]?key|insz|rrn|ssn|national", re.I)
SENSITIVE_VALUE = [
    re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+"),                      # JWT
    re.compile(r"\b\d{2}\.?\d{2}\.?\d{2}-?\d{3}\.?\d{2}\b"),        # Belgian national ID
    re.compile(r"\b[A-Z]{2}\d{2}(?: ?\d{4}){3}\b"),                 # IBAN
    re.compile(r"(?i)bearer\s+[\w.~+/=-]+"),
]
BODY_LIMIT = 4000


def opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY}))


def login_header():
    text = CONFIG.read_text()
    match = re.search(r"<remoteControlUser>\s*<username>([^<]*)</username>\s*"
                      r"<password>([^<]*)</password>", text)
    if not match:
        sys.exit("No remote control login found in ~/.charles.config")
    token = base64.b64encode(f"{match.group(1)}:{match.group(2)}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def control(path):
    request = urllib.request.Request(f"http://control.charles{path}", headers=login_header())
    with opener().open(request, timeout=30) as response:
        return response.headers.get("Content-Type", ""), response.read()


def mask_text(text):
    for pattern in SENSITIVE_VALUE:
        text = pattern.sub(MASK, text)
    return text


def mask_json(value):
    if isinstance(value, dict):
        return {k: MASK if SENSITIVE_NAME.search(k) else mask_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_json(v) for v in value]
    if isinstance(value, str):
        return mask_text(value)
    return value


def mask_url(url):
    parts = urlsplit(url)
    query = [(k, MASK if SENSITIVE_NAME.search(k) else mask_text(v))
             for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit(parts._replace(query=urlencode(query, safe="[]")))


def mask_headers(headers):
    return [{"name": h["name"], "value": MASK if SENSITIVE_NAME.search(h["name"]) else mask_text(h["value"])}
            for h in headers]


def mask_body(text):
    if not text:
        return ""
    try:
        return json.dumps(mask_json(json.loads(text)), indent=2, ensure_ascii=False)
    except ValueError:
        pass
    if "=" in text and "&" in text and "\n" not in text:
        pairs = [(k, MASK if SENSITIVE_NAME.search(k) else mask_text(v))
                 for k, v in parse_qsl(text, keep_blank_values=True)]
        return urlencode(pairs)
    return mask_text(text)


def response_text(content):
    text = content.get("text", "")
    if content.get("encoding") == "base64":
        try:
            text = base64.b64decode(text).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return f"(binary, {content.get('size', '?')} bytes)"
    return text


def latest_saved():
    saved = sorted(OUTPUT.glob("traffic-*.json"))
    return saved[-1] if saved else None


def export_masked():
    """Export the live session, mask it and save it. Charles headless only
    exports while recording, so this returns None when recording is off."""
    content_type, data = control("/session/export-har")
    if "har" not in content_type and not data.startswith(b"{"):
        return None
    entries = []
    for entry in json.loads(data)["log"]["entries"]:
        request, response = entry["request"], entry["response"]
        # Skip the calls this script makes to Charles itself.
        if urlsplit(request["url"]).netloc == "control.charles":
            continue
        entries.append({
            "started": entry.get("startedDateTime", "")[11:19],
            "time_ms": round(entry.get("time", 0)),
            "method": request["method"],
            "url": mask_url(request["url"]),
            "request_headers": mask_headers(request.get("headers", [])),
            "request_body": mask_body(request.get("postData", {}).get("text", "")),
            "status": response.get("status"),
            "response_headers": mask_headers(response.get("headers", [])),
            "response_body": mask_body(response_text(response.get("content", {}))),
        })
    OUTPUT.mkdir(parents=True, exist_ok=True)
    saved = OUTPUT / f"traffic-{time.strftime('%Y%m%d-%H%M%S')}.json"
    saved.write_text(json.dumps(entries, indent=2, ensure_ascii=False))
    return saved


def masked_entries(host_filter):
    saved = export_masked() or latest_saved()
    if not saved:
        sys.exit("No recorded traffic yet. Run: traffic.py start")
    entries = json.loads(saved.read_text())
    if host_filter:
        entries = [e for e in entries if host_filter in urlsplit(e["url"]).netloc]
    return entries, saved


def summary(host_filter):
    entries, saved = masked_entries(host_filter)
    print(f"{len(entries)} requests, masked copy: {saved}\n")
    print("| # | Time | Method | Status | ms | URL |")
    print("|---|---|---|---|---|---|")
    for number, e in enumerate(entries, 1):
        url = e["url"] if len(e["url"]) <= 120 else e["url"][:117] + "..."
        print(f"| {number} | {e['started']} | {e['method']} | {e['status']} | {e['time_ms']} | {url} |")


def show(number, host_filter):
    entries, _ = masked_entries(host_filter)
    if not 1 <= number <= len(entries):
        sys.exit(f"No request {number}, there are {len(entries)}")
    e = entries[number - 1]
    print(f"# {e['method']} {e['url']}\n\nStatus {e['status']}, {e['time_ms']} ms\n")
    for title, headers, body in (("Request", e["request_headers"], e["request_body"]),
                                 ("Response", e["response_headers"], e["response_body"])):
        print(f"## {title} headers\n")
        for h in headers:
            print(f"- {h['name']}: {h['value']}")
        if body:
            cut = body if len(body) <= BODY_LIMIT else body[:BODY_LIMIT] + "\n... (cut)"
            print(f"\n## {title} body\n\n{cut}\n")


def main():
    args = sys.argv[1:]
    host = None
    if "--host" in args:
        position = args.index("--host")
        host = args[position + 1]
        del args[position:position + 2]
    command = args[0] if args else ""

    if command == "start":
        if "--clear" in args:
            control("/session/clear")
        control("/recording/start")
        print("Recording. Reproduce the flow, then run: traffic.py stop")
    elif command == "stop":
        saved = export_masked()
        control("/recording/stop")
        print(f"Recording stopped. Masked copy: {saved}" if saved else "Recording stopped, nothing recorded.")
        if saved:
            print("Read it with: traffic.py summary")
    elif command == "summary":
        summary(host)
    elif command == "show" and len(args) == 2:
        show(int(args[1]), host)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
