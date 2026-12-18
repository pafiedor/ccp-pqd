#!/bin/sh
# Checks, before anything is published, that the tracked files hold nothing that should stay private:
# no personal addresses, no local paths, no browser User-Agent, no source data, no large files.
# Run from the repository root. Exits non-zero and lists the offending lines if a check fails.
set -u
fail=0
SELF="tools/audit_public.sh"
files() { git ls-files | grep -v "^$SELF\$"; }
report() { echo "AUDIT: $1"; echo "$2" | head -20; fail=1; }

hits=$(files | grep -v -e '^pyproject.toml$' -e '^LICENSE$' | xargs grep -nIE '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}' 2>/dev/null)
[ -n "$hits" ] && report "email address" "$hits"

hits=$(files | xargs grep -nIiE 'gmail|/Users/|/sessions/|Investing|episode|hormuz|margin bend|risk array|\bTTF\b|\bIRM\b' 2>/dev/null)
[ -n "$hits" ] && report "private or out-of-scope term" "$hits"

hits=$(files | grep -v '^tests/test_fetch.py$' | xargs grep -nI 'Mozilla' 2>/dev/null)
[ -n "$hits" ] && report "browser User-Agent" "$hits"

hits=$(git ls-files | grep -iE '\.(xlsx|xls|zip|parquet|pdf)$')
[ -n "$hits" ] && report "source or output data file tracked" "$hits"

hits=$(git ls-files | while read -r f; do [ "$(wc -c < "$f")" -gt 1048576 ] && echo "$f"; done)
[ -n "$hits" ] && report "file over 1 MB" "$hits"

[ "$fail" -eq 0 ] && echo "audit: clean ($(git ls-files | wc -l | tr -d ' ') tracked files)"
exit "$fail"
