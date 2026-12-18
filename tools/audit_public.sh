#!/bin/sh
# Checks, before anything is published, that the tracked files hold nothing that should stay private:
# no personal addresses, no local paths, no browser User-Agent, no source or output data, no large files.
# Run from the repository root. Exits non-zero and lists the offending lines if a check fails.
set -u
fail=0
SELF="tools/audit_public.sh"
SELF_TEST="tests/test_audit.py"   # holds the planted examples the audit must catch
tracked=$(git ls-files 2>/dev/null)
if [ -z "$tracked" ]; then echo "AUDIT: no tracked files (run from the repository root, after git add)"; exit 1; fi
files() { echo "$tracked" | grep -v -e "^$SELF\$" -e "^$SELF_TEST\$"; }
report() { echo "AUDIT: $1"; echo "$2" | head -20; fail=1; }

hits=$(files | grep -v -e '^pyproject.toml$' -e '^LICENSE$' | xargs grep -nIE '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}' 2>/dev/null)
[ -n "$hits" ] && report "email address" "$hits"

terms='gmail|/Users/|/sessions/|Investing|episode|hormuz|margin bend|risk[-_ ]?array|ttf|(^|[^a-z])irm([^a-z]|$)'
hits=$(files | xargs grep -nIiE "$terms" 2>/dev/null)
[ -n "$hits" ] && report "private or out-of-scope term" "$hits"

hits=$(files | grep -v '^tests/test_fetch.py$' | xargs grep -nI 'Mozilla' 2>/dev/null)
[ -n "$hits" ] && report "browser User-Agent" "$hits"

hits=$(echo "$tracked" | grep -iE '\.(xlsx|xlsm|xls|zip|parquet|pdf)$')
[ -n "$hits" ] && report "source or output data file tracked" "$hits"

hits=$(echo "$tracked" | grep -iE '\.csv$' | grep -v -e '^manifest/' -e '^src/ccp_pqd/data/')
[ -n "$hits" ] && report "data table tracked outside manifest/ and the package data" "$hits"

hits=$(echo "$tracked" | while read -r f; do [ -f "$f" ] && [ "$(wc -c < "$f")" -gt 1048576 ] && echo "$f"; done)
[ -n "$hits" ] && report "file over 1 MB" "$hits"

[ "$fail" -eq 0 ] && echo "audit: clean ($(echo "$tracked" | wc -l | tr -d ' ') tracked files)"
exit "$fail"
