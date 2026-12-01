#!/usr/bin/env bash
#
# Checks that this repository stays free of work information, so it can be
# shared or reused without leaking anything from the employer.
#
# Usage: bin/check-boundaries.sh
# Exit code 0 means clean, 1 means a forbidden word was found.

set -euo pipefail

cd "$(dirname "$0")/.."

# Words that only belong in the work layer (~/agent-work).
pattern='acerta|\b(crd|trx|oea|pnp|iws|zloket)\b|rijksregister|national number|\bckb\b|\bprd\b'

if grep -rn -i -E "$pattern" --exclude-dir=.git --exclude-dir=.idea --exclude=check-boundaries.sh .; then
  echo "Work information found above. Move it to ~/agent-work." >&2
  exit 1
fi

echo "OK: no work information found."
