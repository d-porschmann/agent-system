---
name: charles-proxy
description: Inspect or export HTTP traffic recorded by Charles Proxy on this machine (port 8888), for example to see which requests a browser or ddev site sends.
---

# HTTP traffic inspection

Charles Proxy runs on WSL and listens on port 8888.
Its web interface is only reachable through the proxy itself:

    curl -s -x http://127.0.0.1:8888 http://control.charles/

The `/session/export-*` endpoints need HTTP basic auth. Without credentials they
answer 401, and the response body confusingly contains the text "404 Not Found".
Always check the real status code with `curl -i`, not the body. The username and
password live in `~/.charles.config` under `remoteControlConfiguration`.

Reading the recorded traffic from the command line does work:

    curl -s -u USER:PASS -x http://127.0.0.1:8888 \
      http://control.charles/session/export-har -o sessie.har

Other verified endpoints: `/session/export-json`, `/session/export-csv`,
`/session/download`, `/session/clear`, `/recording/start`, `/recording/stop`.
Clearing the session first keeps an export small and focused on one flow.

Charles also has a command line mode (`charles --headless`) plus `convert` and
`filter` subcommands for reshaping saved sessions. Headless starts with
recording switched off, so call `/recording/start` before capturing anything.

Charles only sees traffic from clients that are configured to use it. Server to
server calls from a ddev container do not pass through it unless
`$settings['http_client_config']['proxy']` is set. Always check that first
before assuming the traffic is visible.
