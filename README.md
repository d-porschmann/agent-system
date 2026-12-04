# agent-system

My personal rules and knowledge for AI coding assistants. Built for
OpenCode, written in plain Markdown so other tools can be added later.

## Layers

| Layer | What | Where |
|---|---|---|
| 1. Personal | How I want to work, in every project | `rules/personal.md` |
| 2. Expertise | Drupal knowledge I can use in any Drupal project | `rules/drupal.md` |
| 3. Organisation | Rules that only apply at work | Not in this repo, see below |

A higher layer may build on a lower one, never the other way around.
Layer 1 and 2 must not mention a specific employer, project or client.
`bin/check-boundaries.sh` checks this, and runs on every commit through
`.githooks/pre-commit`.

## Contents

| Path | What |
|---|---|
| `rules/*.md` | Always loaded, keep them short |
| `rules/knowledge.md` | How agents propose and keep knowledge |
| `skills/<id>/SKILL.md` | Only loaded when the task needs it |
| `skills/phpstorm-debug` | Look along in PhpStorm's debugger through MCP |
| `agents/<id>.md` | Agents, linked into `~/.config/opencode/agents` |
| `plugins/project-knowledge` | Adds `<dir>/<project>.md` to every request in that project |
| `bin/check-boundaries.sh` | Fails when work information ends up here |

Rule of thumb: if something is only needed now and then, it is a skill, not
a rule. Rules cost context in every session.

## Knowledge per project

Agents do not remember anything between sessions. Knowledge files do. The
`project-knowledge` plugin loads `<directory>/<project>.md` automatically,
where `<project>` is the folder name of the checkout. Enable it in any
`opencode.jsonc`:

```jsonc
"plugins": [
  {
    "package": "/home/<user>/agent-system/plugins/project-knowledge",
    "options": { "directories": ["~/path/to/knowledge"] }
  }
]
```

`rules/knowledge.md` describes how agents propose additions: with a status
per entry, and only written after approval.

## Why work rules are not here

Work information does not belong in a personal repository. Keeping it out
also means this system can be reused for other projects later without
cleaning it up first.

Work rules live in a separate local repository, `~/agent-work`, linked
into `~/projects`.

## How OpenCode loads this

In `~/.config/opencode/opencode.jsonc`:

```jsonc
"instructions": ["~/agent-system/rules/*.md"],
"skills": ["~/agent-system/skills"],
```

Agents are linked one by one:

```bash
ln -s ~/agent-system/agents/reviewer.md ~/.config/opencode/agents/reviewer.md
```

## Setting this up on a new machine

```bash
git clone https://github.com/d-porschmann/agent-system.git ~/agent-system
cd ~/agent-system && git config core.hooksPath .githooks
```

Then add the two config lines and the agent links above.

## PhpStorm debugger

Agents look along in PhpStorm's debug session through the plugin
[MCP Control](https://github.com/brannow/idea-mcp-control). How to use it,
and how to fix the connection, is in `skills/phpstorm-debug/SKILL.md`.

Setup on a new Windows machine with WSL:

1. Install the plugin from the release zip, start its server once.
2. Unpack the portable Node zip from nodejs.org into
   `%LOCALAPPDATA%\Programs` (check it against `SHASUMS256.txt`).
3. In `%LOCALAPPDATA%\opencode-mcp-bridge`, run
   `npm install --save-exact mcp-remote@<version>` with that Node.
4. Add server `phpstorm` to `~/.config/opencode/opencode.jsonc`, starting
   that `node.exe` with `mcp-remote` and `http://127.0.0.1:6969/mcp`.

Read only agents must deny `phpstorm_*` and allow only the tools that read.

## Checking what is loaded

```bash
opencode debug agents
```

Or ask a new session: "List every 'Instructions from:' path in your context."
