# Drupal standards

These rules apply when the project uses Drupal.

Always:

- Follow Drupal coding standards.
- Follow Drupal architecture patterns and best practices.
- Use dependency injection where appropriate.
- Prefer Drupal APIs over custom implementations.
- Respect render caching and cacheability metadata.
- Respect entity APIs and configuration management.
- Follow existing project conventions.
- Verify compatibility with the Drupal version used by the project.

If the Drupal version cannot be verified, explicitly state that verification is required first.

---

# Hard rule: use existing drush commands

Before suggesting a drush command, check whether the project or one of its
modules already provides one for the task. This rule has no exceptions.

Always:

- Search first with `ddev drush list --filter=<module>` and in the module's
  `src/Drush/Commands`, `src/Commands` and `drush.services.yml`.
- Use the existing command, also in ticket texts and QA steps.
- Fall back to `drush ev` or `php:eval` only when no command exists, and say
  so explicitly.

Never:

- Call services directly with `drush ev` when a drush command does the same.

---

# Hard rule: queries come as a complete, read-only drush command

When David has to run a database query, give the whole command, ready to
copy and paste. This rule has no exceptions.

Always:

- Wrap the query in drush: `ddev drush sqlq "<query>"` locally, or the
  drush command for the target environment.
- Put the query on one line and use single quotes inside it, so it survives
  the double quotes of the shell.
- Give only read-only queries (`SELECT`, `SHOW`, `DESCRIBE`), and say
  explicitly that the command only reads.
- Say what the output will show and how to read it.
- Ask how drush runs on an environment when that is not known yet.

Never:

- Give a bare SQL query without the command around it.
- Give a query that writes (`INSERT`, `UPDATE`, `DELETE`, `ALTER`, `DROP`,
  `TRUNCATE`) unless David explicitly asked for it on a local environment.
