#!/usr/bin/env bash
# Masks the tokens in a results folder, then checks that no token and no password remain.
#
#   docs/06-securite/scans/mask-results.sh <results folder> <.env file>
#
# Called by the EXIT trap of zap-compose.sh, so that it runs even when the scan stops early.
# - Tokens: three base64url segments whose first starts with the JWT header, the separators
#   being "." or its URL-encoded form (%2E, any case); each is replaced by <masked-token>.
# - Then counters (never a value): tokens left, and files that contain a password of the .env
#   (values of 8 characters or more, also looked for in their URL-encoded form).
# Exit code: 0 clean; 2 if a token or a password remains. In that case the folder is emptied
# except LEAK-DETECTED.txt, which says why, so that nothing sensitive can be uploaded.
set -euo pipefail

[[ $# -eq 2 ]] || { echo "Usage: $0 <results folder> <.env file>" >&2; exit 1; }
DIR="$1"
ENV_FILE="$2"
[[ -d "$DIR" ]] || exit 0

for f in "$DIR"/*; do
  [[ -f "$f" ]] || continue
  perl -pi -e 's/ey[J](?:[\w-]|%[0-9A-Fa-f]{2})*(?:(?:\.|%2[Ee])(?:[\w-]|%[0-9A-Fa-f]{2})+){0,2}/<masked-token>/g' "$f"
done

patterns="$(mktemp "${TMPDIR:-/tmp}/mask-patterns.XXXXXX")"
trap 'rm -f "$patterns"' EXIT
chmod 600 "$patterns"
if [[ -f "$ENV_FILE" ]]; then
  { grep -E '^[A-Z_]*(PASSWORD|SECRET|TOKEN|KEY)[A-Z_]*=' "$ENV_FILE" | cut -d= -f2- \
      | awk 'length($0) >= 8'; } > "$patterns" || true
  # URL-encoded form of each value (the reports copy URLs).
  python3 -I -c '
import sys, urllib.parse
values = [line.rstrip("\n") for line in open(sys.argv[1]) if line.strip()]
with open(sys.argv[1], "a") as out:
    for value in values:
        encoded = urllib.parse.quote(value, safe="")
        if encoded != value:
            out.write(encoded + "\n")
' "$patterns"
fi

n_pw=0
if [[ -s "$patterns" ]]; then
  n_pw="$({ grep -rlaF -f "$patterns" "$DIR" 2>/dev/null || true; } | wc -l | tr -d ' ')"
fi
n_jwt="$({ grep -rlaF -- "ey$(printf 'J')" "$DIR" 2>/dev/null || true; } | wc -l | tr -d ' ')"
echo "== Counters (expected 0): files containing a token ${n_jwt}; files containing a .env password ${n_pw}"

if [[ "${n_jwt}${n_pw}" != "00" ]]; then
  find "$DIR" -mindepth 1 -delete
  printf 'A token or a password was found in the scan results after masking.\nThe results were deleted (%s tokens, %s files with a password).\n' \
    "$n_jwt" "$n_pw" > "$DIR/LEAK-DETECTED.txt"
  echo "WARNING: a token or a password appears in the results: folder emptied." >&2
  exit 2
fi
exit 0
