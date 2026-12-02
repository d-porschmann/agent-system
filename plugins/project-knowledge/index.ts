// Adds knowledge files to every model request, so the AI always knows what
// was learned before without having to remember to read it.
//
// Options:
//   directories: folders that hold one "<project>.md" file per project. The
//   project is found by walking up from the session folder, so a session
//   started inside a module of a project still gets the project file.
//   files: knowledge files that are always loaded, in every project.

import { readFileSync } from "node:fs"
import { homedir } from "node:os"
import { basename, dirname, join } from "node:path"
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

function stringList(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string").map(expandHome)
    : []
}

// Folder names from the given folder up to the root, closest first.
function folderNames(start: string): string[] {
  const names: string[] = []
  let current = start
  while (dirname(current) !== current) {
    names.push(basename(current))
    current = dirname(current)
  }
  return names
}

export default Plugin.define({
  id: "project-knowledge",
  async setup(ctx) {
    const directories = stringList(ctx.options.directories)
    const files = stringList(ctx.options.files)
    const project = ctx.location.project
    const names = [
      basename(project.canonical ?? project.directory),
      ...folderNames(ctx.location.directory),
    ]

    await ctx.session.hook("context", (event) => {
      // Read on every request, so approved additions apply right away.
      for (const path of files) {
        const content = readIfExists(path)
        if (!content) continue
        event.system.push({
          type: "text",
          text: `Shared knowledge from ${path}. Propose changes to this file as described in the knowledge rules.\n\n${content}`,
        })
      }

      for (const directory of directories) {
        // Only the closest matching project, so a parent folder never adds a second file.
        for (const name of names) {
          const path = join(directory, `${name}.md`)
          const content = readIfExists(path)
          if (!content) continue
          event.system.push({
            type: "text",
            text: `Project knowledge for "${name}" from ${path}. Propose changes to this file as described in the knowledge rules.\n\n${content}`,
          })
          break
        }
      }
    })
  },
})
