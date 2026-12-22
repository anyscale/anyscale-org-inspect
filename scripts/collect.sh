#!/usr/bin/env bash
# Collect an org-wide Anyscale snapshot into a fresh folder of JSON files.
#
# Usage: collect.sh [running|all] [output-root]
#   running (default)  jobs, services and workspaces in running states, plus clouds and projects
#   all                every state and archived item, plus schedules, people, images, quotas, scheduler
# The last line printed is OUT=<folder>; pass that folder to the other scripts.
# Read-only: it runs list commands only. Each failure is logged and collection continues.
set -u
SCOPE="${1:-running}"
ROOT="${2:-${TMPDIR:-/tmp}/anyscale-org-inspect}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "$SCOPE" in running|all) ;; *) echo "usage: collect.sh [running|all] [output-root]" >&2; exit 2;; esac

if anyscale auth show 2>&1 | grep -q "Not authenticated"; then
  echo "Not logged in: ask the user to run 'anyscale login'" >&2; exit 1
fi
OUT="$ROOT/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT" && cd "$OUT" || exit 1
echo "$SCOPE" > scope.txt
echo "Writing to $OUT ($SCOPE)"

B=(--no-interactive --max-items 100000 --page-size 50 -o json)
why() {  # last error-looking lines of a .err file
  local m; m=$(grep -iE "error|fail|forbidden|denied|permission|not found" "$1" | tail -n 2 | tr '\n' ' ')
  echo "${m:-$(tail -c 200 "$1" | tr '\n' ' ')}"
}
run() {  # run <file> <command...>: save stdout to <file>, log failures, keep going
  local f="$1"; shift
  if "$@" > "$f" 2> "$f.err" && [ -s "$f" ]; then echo "ok    $f"; rm -f "$f.err"
  else echo "FAIL  $f: $(why "$f.err")"; rm -f "$f"; fi
}
services() {  # service list output carries query_auth_token, a live bearer token: drop it before saving
  if anyscale service list --include-archived "$@" "${B[@]}" 2> services.json.err \
      | python3 -c 'import json,sys; d=json.load(sys.stdin); [s.pop("query_auth_token",None) for s in d]; json.dump(d,sys.stdout,indent=1)' \
      > services.json 2> /dev/null; then  # on failure, the CLI's own error is in services.json.err
    echo "ok    services.json"; rm -f services.json.err
  else echo "FAIL  services.json: $(why services.json.err)"; rm -f services.json; fi
}

run clouds.json   anyscale cloud list "${B[@]}"
run projects.json anyscale project list "${B[@]}"
if [ "$SCOPE" = running ]; then
  run jobs.json       anyscale job list --v2 --include-all-users --include-archived -s STARTING -s RUNNING "${B[@]}"
  run workspaces.json anyscale workspace_v2 list -s STARTING -s RUNNING -s UPDATING "${B[@]}"
  services -s STARTING -s RUNNING -s UPDATING -s ROLLING_OUT -s ROLLING_BACK -s UNHEALTHY
else
  run jobs.json       anyscale job list --v2 --include-all-users --include-archived "${B[@]}"
  run workspaces.json anyscale workspace_v2 list "${B[@]}"
  run schedules.json  anyscale schedule list --v2 --include-all-users "${B[@]}"
  run job_queues.json anyscale job-queue list --include-all-users "${B[@]}"
  services
  # People and access (owner-level; collaborators may get permission errors)
  run users.json            anyscale user list "${B[@]}"
  run service_accounts.json anyscale service-account list --max-items 100000 -o json
  run user_groups.json      anyscale user-group list --max-items 50 -o json
  run invitations.json      anyscale organization-invitation list -o json
  run permissions.json      anyscale user list-permissions --output-format json
  # Images, quotas and capacity (machine pools and the scheduler are Beta and may be disabled)
  run images.json             anyscale image list --include-archived "${B[@]}"
  run resource_quotas.json    anyscale resource-quota list --max-items 1000 -o json
  run machine_pools.json      anyscale machine-pool list -o json
  run scheduler_overview.json anyscale scheduler overview -o json
  run top_consumers.json      anyscale scheduler top-consumers --max-items 100 -o json
fi

# One job with an empty entrypoint makes `job list` fail for the whole org; read the API directly instead.
if [ ! -f jobs.json ] && grep -q "entrypoint' cannot be empty" jobs.json.err 2>/dev/null; then
  echo "NOTE  job list hit the empty-entrypoint bug; using the API fallback"
  python3 "$HERE/jobs_fallback.py" "$OUT" 2>&1 | grep -v Warning && rm -f jobs.json.err
fi

python3 - <<'EOF'
import glob, json
for f in sorted(glob.glob("*.json")):
    d = json.load(open(f))
    print(f"{len(d) if isinstance(d, list) else 'doc':>7}  {f}")
EOF
echo "OUT=$OUT"
