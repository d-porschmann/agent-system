#!/usr/bin/env python3
"""Check which Drupal security advisories hit a project, per git ref.

Usage:
  sa-check.py <repo> [--ref LABEL=REF ...] [--days N] [--json]

Without --ref it checks HEAD. For every ref it reads composer.json and
composer.lock straight from git, so nothing is checked out. A repo written
as github:<owner>/<name> is read from GitHub instead. Two sources:

- composer audit: every known advisory, old and new.
- the drupal.org security feeds: advisories of the last N days (default 14),
  with their risk level. A fresh advisory can show up here before composer
  audit knows it. Announcements (PSA) of upcoming critical releases are
  listed on their own, since they do not name a module yet.

Only reads. Fetch tags yourself first (git fetch --tags) when a ref is new.
"""

import argparse
import email.utils
import html
import json
import operator
import re
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

FEEDS = [
    "https://www.drupal.org/security/rss.xml",
    "https://www.drupal.org/security/contrib/rss.xml",
]
# Public service announcements warn ahead of a critical release, before the
# advisory and the affected module are known.
PSA_FEED = "https://www.drupal.org/security/psa/rss.xml"
DRUPAL_ORG = "https://packages.drupal.org/8/downloads"
GITHUB = "github:"
RISKS = ["Highly critical", "Critical", "Moderately critical", "Less critical", "Not critical"]
# "Critical" also appears inside the other names, so look for it last.
RISK_LOOKUP = sorted(RISKS, key=lambda risk: risk == "Critical")
SEVERITIES = ["critical", "high", "medium", "low"]
OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
       "=": operator.eq, "==": operator.eq}


def git_file(repo, ref, path):
    # "github:<owner>/<name>" reads from GitHub, for sites that are not cloned.
    if str(repo).startswith(GITHUB):
        command = ["gh", "api", "-H", "Accept: application/vnd.github.raw",
                   f"repos/{str(repo).removeprefix(GITHUB)}/contents/{path}?ref={ref}"]
    else:
        command = ["git", "-C", str(repo), "show", f"{ref}:{path}"]
    result = subprocess.run(command, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def drupal_packages(lock):
    """Packages that drupal.org security advisories can be about, by project
    machine name. Modules from other repositories can share a name with a
    drupal.org project, so only count what really came from drupal.org."""
    found = {}
    for package in lock.get("packages", []) + lock.get("packages-dev", []):
        name = package["name"]
        if name == "drupal/core":
            found["drupal"] = (name, package["version"])
        elif name.startswith("drupal/") and package.get("notification-url") == DRUPAL_ORG:
            found[name.removeprefix("drupal/")] = (name, package["version"])
    return found


def parse_version(text):
    match = re.match(r"^v?(\d+(?:\.\d+)*)(?:-?(alpha|beta|rc)\.?(\d*))?", text.strip(), re.I)
    if not match:
        return None
    numbers = [int(n) for n in match.group(1).split(".")][:3]
    numbers += [0] * (3 - len(numbers))
    # A release counts as newer than its alpha, beta and rc versions.
    stage = {"alpha": 0, "beta": 1, "rc": 2}.get((match.group(2) or "").lower(), 3)
    return tuple(numbers) + (stage, int(match.group(3) or 0))


def is_affected(version, constraint):
    """True, False, or None when the version cannot be compared."""
    current = parse_version(version)
    if current is None:
        return None
    for group in constraint.split("||"):
        parts = re.findall(r"(<=|>=|<|>|==|=)?\s*(\d[\w.\-]*)", group)
        bounds = [(OPS[op or "="], parse_version(v)) for op, v in parts]
        if bounds and all(bound and check(current, bound) for check, bound in bounds):
            return True
    return False


def risk_of(text):
    return next((risk for risk in RISK_LOOKUP if risk.lower() in text.lower()), "?")


def field(description, label):
    match = re.search(rf"{label}:.*?field-item even\">(.*?)</div>", description, re.S)
    # Strip tags before decoding, otherwise "<10.6.23" looks like a tag too.
    return html.unescape(re.sub(r"<[^>]+>", " ", match.group(1))).strip() if match else ""


def feed_items(url, days):
    """Items of one feed from the last N days, with their publish date."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    request = urllib.request.Request(url, headers={"User-Agent": "sa-check"})
    with urllib.request.urlopen(request, timeout=60) as response:
        root = ET.fromstring(response.read())
    for item in root.iter("item"):
        published = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
        if published >= since:
            yield item, published


def feed_advisories(days):
    found = []
    for url in FEEDS:
        for item, published in feed_items(url, days):
            title = item.findtext("title")
            description = item.findtext("description") or ""
            risk = field(description, "Security risk")
            found.append({
                "id": title.rsplit(" - ", 1)[-1].strip(),
                "title": title,
                "link": item.findtext("link"),
                "date": published.strftime("%Y-%m-%d"),
                "project": field(description, "Project machine name"),
                "affected": field(description, "Affected versions"),
                "risk": risk_of(risk),
                # The risk score marks known attacks with "E:Exploit".
                "exploited": "E:Exploit" in risk,
            })
    return found


def feed_announcements(days):
    """PSAs of the last N days. They name no module or version, so they
    cannot be matched to a lock file and are shown on their own."""
    found = []
    for item, published in feed_items(PSA_FEED, days):
        title = item.findtext("title")
        # The first paragraph says what is coming and when.
        summary = field(item.findtext("description") or "", "Description").split("\n")[0]
        found.append({
            "id": title.rsplit(" - ", 1)[-1].strip(),
            "title": title,
            "link": item.findtext("link"),
            "date": published.strftime("%Y-%m-%d"),
            "summary": re.sub(r"\s+([.,])", r"\1", " ".join(summary.split())),
        })
    return found


def print_announcements(announcements):
    if not announcements:
        return
    print("## Announcements (PSA)\n")
    for a in announcements:
        print(f"- [{a['id']}]({a['link']}) {a['date']}: {a['title']}. {a['summary']}")
    print()


def composer_audit(composer_json, composer_lock):
    """Advisories composer knows for this lock file. composer audit needs
    composer.json for the repository list, so both go in a temp folder."""
    with tempfile.TemporaryDirectory(prefix="sa-check-") as folder:
        Path(folder, "composer.json").write_text(composer_json)
        Path(folder, "composer.lock").write_text(composer_lock)
        result = subprocess.run(
            ["composer", "audit", "--locked", "--ignore-unreachable", "--no-plugins",
             "--no-scripts", "--no-interaction", "--abandoned=ignore", "--format=json",
             "-d", folder],
            capture_output=True, text=True)
    # composer audit exits non-zero when it finds something, so check the output.
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"composer audit failed: {result.stderr.strip()[-300:]}")
    return [{"id": a["advisoryId"], "title": a["title"], "link": a.get("link"),
             "package": package, "affected": a.get("affectedVersions", ""),
             "date": (a.get("reportedAt") or "")[:10],
             # Drupal advisories name their risk in the title, others have a severity.
             "risk": risk_of(a["title"]) if a["advisoryId"].startswith("SA-") else (a.get("severity") or "?")}
            for package, advisories in (report.get("advisories") or {}).items()
            for a in advisories]


def check_ref(repo, label, ref, feed, audits):
    result = {"label": label, "ref": ref, "core": None, "hits": [], "clear": [], "error": None}
    composer_json = git_file(repo, ref, "composer.json")
    composer_lock = git_file(repo, ref, "composer.lock")
    if not composer_json or not composer_lock:
        result["error"] = f"no composer.json or composer.lock at {ref}"
        return result

    lock = json.loads(composer_lock)
    packages = drupal_packages(lock)
    result["core"] = packages.get("drupal", (None, None))[1]
    versions = {p["name"]: p["version"] for p in lock.get("packages", []) + lock.get("packages-dev", [])}

    # Production and acceptance often run the same lock file, audit it only once.
    if composer_lock not in audits:
        try:
            audits[composer_lock] = (composer_audit(composer_json, composer_lock), None)
        except RuntimeError as error:
            audits[composer_lock] = ([], str(error))
    audit, result["error"] = audits[composer_lock]

    hits = {}
    for advisory in audit:
        hits[advisory["id"]] = {**advisory, "version": versions.get(advisory["package"], "?"),
                                "source": "audit", "exploited": False}
    for advisory in feed:
        if advisory["project"] not in packages:
            continue
        package, version = packages[advisory["project"]]
        affected = is_affected(version, advisory["affected"])
        entry = {**advisory, "package": package, "version": version}
        if advisory["id"] in hits:
            # composer audit wins when the two sources disagree.
            hits[advisory["id"]].update(source="audit+feed", exploited=advisory["exploited"])
        elif affected is False:
            result["clear"].append(entry)
        else:
            hits[advisory["id"]] = {**entry, "source": "feed" if affected else "feed, check by hand"}

    def most_urgent_first(advisory):
        risk = advisory["risk"]
        rank = RISKS.index(risk) if risk in RISKS else SEVERITIES.index(risk) if risk in SEVERITIES else 9
        return (not advisory.get("exploited"), rank, advisory["id"])

    result["hits"] = sorted(hits.values(), key=most_urgent_first)
    return result


def by_package(hits):
    """One row per package, the most urgent package first. hits are already
    sorted most urgent first, so the first hit of a package is its worst."""
    rows = {}
    for advisory in hits:
        rows.setdefault(advisory["package"], []).append(advisory)
    return rows


def print_table(title, hits):
    print(f"{title}\n")
    print("| Package | Version | Worst risk | Advisories |")
    print("|---|---|---|---|")
    for package, advisories in by_package(hits).items():
        worst = advisories[0]
        risk = worst["risk"] + (", exploited" if worst.get("exploited") else "")
        links = ", ".join(f"[{a['id']}]({a['link']})"
                          + ("" if a["source"].startswith("audit") else f" ({a['source']})")
                          for a in advisories)
        print(f"| {package} | {worst['version']} | {risk} | {links} |")
    print()


def print_markdown(repo, results, feed, days, announcements=()):
    print(f"# Drupal security check: {Path(repo).resolve().name}\n")
    print(f"Feed window: last {days} days, {len(feed)} advisories published.\n")
    print_announcements(announcements)
    for result in results:
        print(f"## {result['label']} ({result['ref']}), core {result['core'] or '?'}\n")
        if result["error"]:
            print(f"Error: {result['error']}\n")
        drupal = [a for a in result["hits"] if a["package"].startswith("drupal/")]
        other = [a for a in result["hits"] if not a["package"].startswith("drupal/")]
        if drupal:
            print_table("Drupal advisories:", drupal)
        if other:
            print_table("Other PHP packages:", other)
        if not result["hits"] and not result["error"]:
            print("No known advisories.\n")
        for a in result["clear"]:
            print(f"- Not affected: [{a['id']}]({a['link']}), {a['package']} {a['version']} "
                  f"is outside {a['affected']}")
        if result["clear"]:
            print()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("repo")
    parser.add_argument("--ref", action="append", default=[], metavar="LABEL=REF")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    refs = [r.split("=", 1) if "=" in r else (r, r) for r in args.ref] or [("HEAD", "HEAD")]
    feed = feed_advisories(args.days)
    announcements = feed_announcements(args.days)
    audits = {}
    results = [check_ref(args.repo, label, ref, feed, audits) for label, ref in refs]

    if args.json:
        json.dump({"feed": feed, "announcements": announcements, "results": results},
                  sys.stdout, indent=1)
    else:
        print_markdown(args.repo, results, feed, args.days, announcements)


if __name__ == "__main__":
    main()
