// Adds the knowledge file of the current project to every model request, so
// the AI always knows what was learned before without having to remember to
// read it.
//
// Options:
//   directories: folders that hold one "<project>.md" file per project. The
//   project name is the folder name of the project checkout.

import { readFileSync } from "node:fs"
import { homedir } from "node:os"
import { basename, join } from "node:path"
import { Plugin } from "@opencode/plugin"

function expandHome(path: string): string {
  return path.startsWith("~/") ? join(homedir(), path.slice(2)) : path
}

function readIfExists(path: string): string | undefined {
  try {
    return readFileSync(path, "utf8")
  } catch {
    return undefined
  }
}

export default Plugin.define({
  id: "project-knowledge",
  async setup(ctx) {
    const directories = Array.isArray(ctx.options.directories)
      ? ctx.options.directories.filter((d): d is string => typeof d === "string").map(expandHome)
      : []
    const project = ctx.location.project
    const name = basename(project.canonical ?? project.directory)

    await ctx.session.hook("context", (event) => {
      for (const directory of directories) {
        const path = join(directory, `${name}.md`)
        // Read on every request, so approved additions apply right away.
        const content = readIfExists(path)
        if (!content) continue
        event.system.push({
          type: "text",
          text: `Project knowledge for "${name}" from ${path}. Propose changes to this file as described in the knowledge rules.\n\n${content}`,
        })
      }
    })
  },
})
