---
name: charles-proxy
description: Record and read HTTP traffic with Charles Proxy on this machine (port 8888), with tokens, cookies and personal data masked. Use when David wants to see which requests a browser or ddev site sends, or says "neem verkeer op".
---

# HTTP traffic with Charles

Always use `scripts/traffic.py` (next to this file). It masks tokens,
cookies, passwords, JWTs, IBANs and national ID numbers before you see
anything. Never read Charles exports directly, and never print the login
from `~/.charles.config`.

## Typical flow

1. `scripts/traffic.py start --clear` starts a fresh recording.
2. Ask David to reproduce the flow, and wait until he says he is done.
3. `scripts/traffic.py stop` saves a masked copy and stops recording.
4. `scripts/traffic.py summary --host <part of host>` gives one line per
   request. `scripts/traffic.py show <N>` shows headers and bodies of one.
5. Explain what happened in plain language: which calls, in which order,
   what failed and why.

Masked copies stay in `/tmp/opencode/charles/`.

## Good to know

- Headless Charles starts with recording switched off, and only exports
  while recording. That is why `stop` exports first.
- `start --clear` throws away the current Charles session. Only clear when
  David starts a new flow.
- Charles only sees traffic from clients that use it as proxy. Server to
  server calls from a ddev container do not pass through it unless
  `$settings['http_client_config']['proxy']` is set. Check that first
  before assuming the traffic is visible.
- Without login, the web interface answers 401 with a body that says
  "404 Not Found". Check the status code, not the body.
- Charles also has `charles convert` and `charles filter` to reshape saved
  sessions.
