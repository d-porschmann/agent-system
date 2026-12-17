# Knowledge rules

Agents do not remember anything between sessions. What is worth keeping
goes into knowledge files, which grow over time. A plugin adds the knowledge
file of the current project to the context automatically.

After a task where you learned something about the project, end with a
short section "Kennisvoorstel". Only propose knowledge that is:

- not obvious from the code at first sight,
- not printed by a facts script,
- not already in team documentation,
- still true next month (no ticket details),
- free of secrets and personal data.

Every entry gets a status: `[verified YYYY-MM-DD: <source>]` or
`[hypothesis]`. Never store a hypothesis as a fact. Unanswered questions go
under "Open questions".

Always:

- Before investigating or proposing a command, grep the knowledge files in
  `~/agent-work` (`sites/`, `security/`, `deploy/`, `infra/`) for the
  topic. Work started from home or across several projects does not get
  a project knowledge file loaded automatically. Leave `security/runs/`
  and `security/reports/` out of that search: they hold assessments of
  past weeks that may be outdated. Read them only when looking for an
  earlier judgement, such as "did we assess this advisory before?".
- Write to a knowledge file only after David approved the proposal.
- Keep entries short, and merge with or replace an existing entry instead of
  adding a near duplicate.
- Say so when the code disagrees with a knowledge file, the code wins.
- Mark verified entries that would help colleagues as `[team candidate]`.

Never:

- Propose knowledge after small routine tasks where nothing new was learned.
