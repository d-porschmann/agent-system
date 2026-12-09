---
name: phpstorm-debug
description: Look along in David's PhpStorm debug session through the MCP server "phpstorm" (plugin MCP Control): read breakpoints, the paused line, variables and the call stack, and explain what happens. Use when David asks to debug together, says "kijk mee", "kan je meekijken", "hij staat op een breakpoint", or when runtime values are needed to explain a bug. Also covers fixing the connection.
---

# Look along in PhpStorm's debugger

David starts the debug session in PhpStorm as usual (Xdebug, ddev, browser).
You look at the same session through the `phpstorm` MCP server and explain
what happens. He drives, you read and teach.

Tools live in Code Mode under `tools.phpstorm.*`. Find them with
`search({ namespace: "phpstorm" })`.

## Which tools you may use

Without asking, these only read:

- `breakpoint_list`, `session_list`
- `debug_snapshot`: the paused line with source, variables and stack.
  Pass `include: ["source", "variables"]` to skip the stack.
- `debug_variable_detail`: expand a nested variable, with `offset`/`limit`
  for big arrays.
- `debug_console`: output of the script.

Ask David first, every time, and say what it will do:

- `breakpoint_add`, `breakpoint_add_exception`, `breakpoint_update`,
  `breakpoint_remove`: they change his breakpoints.
- `debug_step`, `debug_run_to_line`: they move the session he is looking at.
- `debug_evaluate`: runs PHP in the paused request and can change data,
  send mail or call an API. Only expressions that read, such as
  `count($items)` or `$entity->id()`.
- `session_stop`: ends his session.

Exception: when David asks you to debug yourself, you may add and remove
your own breakpoints and step or continue in the session you started.
Never remove or change his breakpoints, and `debug_evaluate` still only
gets expressions that read.

Read only agents only get the reading tools, enforced through
`permissions` in their agent file.

## How to look along

1. `session_list`. No session: ask David to trigger the request, or to
   set a breakpoint where he wants to stop.
2. `debug_snapshot` once it is paused. Name the file and line, and what
   the code is about to do.
3. Point at one or two variables that matter, in plain words. Expand with
   `debug_variable_detail` only what the question needs.
4. Suggest the next step (step over, step into, a breakpoint further on),
   and let David do it or ask whether you may.

Do not dump the whole snapshot. Personal data in variables (names,
addresses, ID numbers, tokens) stays out of the answer: summarise or mask.

## How to debug yourself

Only on a local site, and only when David asked for it.

1. PhpStorm must listen for debug connections (phone icon, or Run > Start
   Listening for PHP Debug Connections). You cannot turn that on. Check it
   from WSL (only reads):
   `powershell.exe -NoProfile -Command 'Get-NetTCPConnection -State Listen -LocalPort 9003'`
2. Check that Xdebug is on and starts by itself:
   `ddev exec 'php -i | grep -E "^xdebug\.(mode|start_with_request|client_host) "'`.
   With `start_with_request => yes` every request connects, no trigger
   cookie needed.
3. Set a breakpoint: `breakpoint_add({ location: "path/to/File.php:123" })`.
   The path is relative to the project open in PhpStorm. Note the ID it
   returns, so you only remove your own.
4. Fire the request in the background (`background: true`), because it
   hangs until you continue: `curl -sk -o /dev/null -w "HTTP %{http_code}\n" -m 300 'https://<site>.ddev.site/<path>?debug-by-agent=1'`.
   Set the breakpoint first, a request sent before it runs straight through.
   A unique query parameter lets you check you stopped on your own request
   (`$request->getRequestUri()`).
5. `session_list`, then `debug_snapshot`. Read variables, step, move on.
6. Clean up: remove your breakpoints first, then `debug_step({ action:
   "continue" })` so the request finishes. Check with `breakpoint_list`
   that only David's breakpoints remain.

Pages that need a real browser (JavaScript forms, external logins) still
need David to click. A logged in page may work with a one time link from
`ddev drush uli`, not tested yet.

From Drupal 11.4, the scaffolded `index.php` only returns a closure and
Symfony Runtime calls the kernel (11.3 and older still call
`$kernel->handle($request)` in `index.php` itself). A breakpoint that every
request hits, in any version, is the line
`$response = $this->getHttpKernel()->handle($request, $type, $catch);` in
`DrupalKernel::handle()` (`core/lib/Drupal/Core/DrupalKernel.php`, find the
line number with `grep -n`). There `$type` 1 is the main request
(`HttpKernelInterface::MAIN_REQUEST`), 2 a sub request.
[verified 2026-12-04: core/assets/scaffold/files/index.php on 11.3.x and
11.4.x, breakpoint hit with curl on 11.4.14]

## How the connection works

```
opencode (WSL) --stdio--> node.exe + mcp-remote (Windows) --http--> 127.0.0.1:6969 (PhpStorm)
```

The plugin only listens on `127.0.0.1` of Windows. WSL in NAT mode has its
own `localhost`, so opencode starts a Windows `node.exe` that runs
`mcp-remote` as a bridge. Nothing listens on the network.

- Plugin: MCP Control, https://github.com/brannow/idea-mcp-control,
  installed from the release zip (not "Code > Download ZIP").
  The server belongs to one project window, default port 6969.
- Node: the portable Windows zip in `%LOCALAPPDATA%\Programs` (the MSI
  from winget needs admin rights).
- Bridge: `mcp-remote`, pinned, in `%LOCALAPPDATA%\opencode-mcp-bridge`.
- Config: server `phpstorm` in `~/.config/opencode/opencode.jsonc`.

Do not switch WSL to `networkingMode=mirrored` to avoid the bridge: it
breaks Xdebug in ddev and can hang Rancher Desktop.

## When the connection fails

`ECONNREFUSED 127.0.0.1:6969` means the PhpStorm side does not listen.

1. Check from WSL whether PhpStorm listens (only reads):
   `powershell.exe -NoProfile -Command 'Get-NetTCPConnection -State Listen -LocalPort 6969'`
2. Nothing there: ask David to open the MCP Control tool window and click
   Start Server (or turn on Auto-start in Settings > Tools > MCP Control).
3. Opencode connects once and does not retry. After the server is up,
   reconnect: David runs `/mcps` and connects `phpstorm`, or
   `opencode api post '/api/experimental/mcp/phpstorm/connect?location[directory]=<session folder>'`.
   Without `location[directory]` the API answers "MCP server not found".
4. Still failing: run the bridge by hand and read its stderr. Keep stdin
   open with a `sleep`, or it shuts down before the answer arrives.

No breakpoint is hit while the session is set up: that is Xdebug or
PhpStorm (`ddev xdebug status`, path mappings, listening for connections),
not this bridge.
