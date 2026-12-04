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
