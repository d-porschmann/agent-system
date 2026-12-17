---
name: drupal-security
description: Check whether a Drupal project is hit by a security advisory (SA-CORE, SA-CONTRIB, PHP packages), judge the risk, and patch it. Use when David asks "zijn wij geraakt", "moeten we patchen", mentions a security advisory, SA-CORE or SA-CONTRIB, or on Wednesday security release day.
---

# Drupal security advisories

Drupal publishes security advisories on Wednesdays between 16:00 and 22:00
UTC: contrib every Wednesday, core usually on the third Wednesday of the
month. Highly critical issues that are exploited in the wild can come
outside that window, usually announced by a PSA a few days before.
[verified 2026-12-02: https://www.drupal.org/drupal-security-team/security-release-numbers-and-release-timing#s-release-timing]
Three different questions hide in "are we infected?":

1. **Vulnerable**: does the code that runs somewhere contain an affected
   version? A lock file answers this, so it can be checked fully.
2. **Exploitable**: can an attacker reach the flaw in this setup? That
   depends on the code that calls the affected part and on the server in
   front of it (for example RoadRunner versus PHP-FPM behind nginx).
   Check it per site, the same version can be exploitable on one site and
   not on another.
3. **Compromised**: did someone actually use it? That needs logs and data of
   the environment itself. Never answer this from code alone. Say what to
   check and who can check it.

Per site, say which of these questions is answered, and say "not checked
yet" where it is not. Never let a "yes" on question 1 sound like a "yes"
on question 2. [verified 2026-12-16: Symfony 7.4.27 assessment]

## Checking

Use `scripts/sa-check.py` (next to this file). It reads `composer.lock` of a
git ref without checking anything out, runs `composer audit` on it, and adds
the drupal.org feeds of the last 14 days (core, contrib and PSA). A PSA
announces a critical release ahead of time without naming the module: report
it first, with the release window, so time can be planned for it.
`security/all/rss.xml` holds only the last 50 items, too few on a big
release day, so the script reads the three separate feeds instead.
[verified 2026-12-09: curl of all four feeds, 46 advisories on 2026-12-02]
[team candidate]

```bash
git -C <repo> fetch --tags --quiet
scripts/sa-check.py <repo> --ref live=<tag> --ref acceptance=<tag> --ref main=origin/main
```

- Always check the ref that really runs on an environment, not the local
  checkout. Local is usually far ahead.
- `drush pm:security` no longer exists in Drush 13. `composer audit` replaces
  it, and knows the drupal.org advisories through packages.drupal.org.
- Feed matches marked "check by hand" could not be compared by version:
  open the advisory. When the two sources disagree, composer audit wins.
- Feed matches only count packages that came from drupal.org. A private
  module named `drupal/<x>` can share its name with a drupal.org project.
- A fix that is on the main branch but not in the environment's tag means
  "waiting for a release", not "write a new fix".
- Symfony, Twig and other PHP packages publish their own security releases,
  outside the drupal.org feeds and not on a fixed day. `composer audit`
  knows them right away through Packagist (`PKSA-` ids), the GitHub
  Advisory Database can lag hours behind. So a Wednesday watch needs the
  Packagist API (`https://packagist.org/api/security-advisories/`) as well
  as the drupal.org feeds. [verified 2026-12-16: Symfony 7.4.27, composer
  audit had it, GitHub had none of it] [team candidate]
- In zsh, write `git show "${ref}:composer.lock"`, not `"$ref:composer.lock"`.
  zsh reads `:c` after a variable as a modifier, so the second form silently
  reads nothing. Count the packages found, so an empty read is not mistaken
  for "not affected". [verified 2026-12-02]

## Judging an advisory

Read the advisory itself, not just the title. Per advisory, tell David:

- **Risk**: the level and the score. `E:Exploit` in the score means attacks
  are already known: act today. `A:None` means no login is needed.
- **Applies to us?** Often only a specific module, setting or permission is
  affected. Check the project's config (`config/sync`) and code before saying
  "yes, exploitable".
- **Can a WAF or the web server block it?** Yes when the attack goes
  through a fixed path or a recognizable request (for example
  `/core/install.php`, a specific route or upload endpoint): block it at the
  edge or in the web server as a stopgap until the update is live. Usually no
  for access bypass, XSS in stored content, logic errors behind a login, and
  gadget chains, because a normal request looks the same as an attack. A WAF
  never replaces the update, it buys time.
- **Extra steps**: some advisories need `drush updb`, a config change or a
  check for signs of abuse (for example "check user 1"). Name them.
- **End of life**: a minor version without security support (for example
  10.5 when 10.6 is current) gets no fix at all. Say so, an upgrade is needed.

## Patching

Only after David says so, one project and code line at a time. Follow the
branch rules from the personal rules (clean tree, fetch, branch from the
fresh remote base without tracking).

1. Look at how core is required in `composer.json`:
   - A range (`^11.3`): `composer update "drupal/core-*" drupal/core -W`.
   - An exact pin (`11.4.14`): change every `drupal/core-*` pin to the fixed
     version first, then run the same update.
   - Contrib: `composer update drupal/<project> -W`, and raise the
     constraint when it blocks the fixed version.
2. Check that only the expected packages moved: `git diff composer.lock`.
   Report any surprise.
3. Check that composer patches still apply (look for "Could not apply
   patch" in the output). A patch that no longer applies can silently drop
   a fix.
4. `drush updb` and `drush cr` locally, and open the site once.
5. Run `composer audit --locked` in the project and check that the advisory
   is gone. (`sa-check.py` reads committed refs, so it cannot see
   uncommitted work.)
6. Stop. Report the changed files and suggest a commit message, for example
   `fix: update drupal core to 11.4.14 (SA-CORE-2026-019)`.
