---
name: "anyscale-org-inspect"
description: "Read-only, org-wide Anyscale inventory with the Anyscale CLI. Find, count and audit jobs, services, workspaces, schedules, clouds, projects, users and usage across every cloud and project."
---

# Anyscale org inspect

This skill gives a read-only, organization-wide view of an Anyscale account through the `anyscale` CLI. It answers questions such as "what's running across our org?", "which jobs failed this week, by project?", "who owns the running workspaces?" and "give me a full inventory".

It works alongside `/anyscale-platform-inspect`, which diagnoses one workload at a time. Use this skill to find workloads across the org. To dig into a specific job, service or workspace, hand it to `/anyscale-platform-inspect <id or console URL>` if that skill is installed.

## Default scope: running workloads

Unless the user asks for more, list only the jobs, services and workspaces that are running now. Here, "running" means the workload is up, or coming up, and holding compute:

| Kind | States counted as running |
|---|---|
| Jobs | STARTING, RUNNING |
| Services | STARTING, RUNNING, UPDATING, ROLLING_OUT, ROLLING_BACK, UNHEALTHY |
| Workspaces | STARTING, RUNNING, UPDATING |

Collect the full inventory (every state, archived items, schedules, people, images and quotas) only when the user asks for it, for example with "all", "everything", "full inventory", "audit", "history", "terminated" or "failed". If the user names one state, filter on exactly that state. Say which scope you used at the top of every answer.

## Rules

1. **Read-only.** Run only these subcommands: `list`, `get`, `status`, `show`, `get-default`, `list-permissions`, `overview` and `top-consumers`. `aggregated-instance-usage download-csv` is also allowed, because it only writes a local zip file. Never run `archive`, `delete`, `terminate`, `submit`, `deploy`, `rollback`, `create`, `update`, `apply`, `set`, `set-default`, `add-collaborators`, `pause`, `resume`, `run`, `register`, `setup`, `token`, tag changes, `scim enforce-groups`, `login` or `logout`. If the user wants something changed, report what you found and leave the change to them.
2. **Check identity first.** Run `anyscale auth show`. It prints the user, the organization name and ID, and the `organization role`.
   - An `owner` sees every resource in the org.
   - A `collaborator` sees only the clouds and projects they have been granted.
   - Service accounts are always collaborators.

   Start every answer by stating the identity and how much of the org it covers.
3. **Don't trust list defaults.** The CLI trims results without warning:
   - **10-item limit:** without a terminal, or with `-o json`, list commands run in batch mode and return only **10 items** unless `--max-items` is set. An agent never has a terminal, so always pass `--no-interactive --max-items 100000 --page-size 50 -o json`.
   - **"Mine only" by default:** `job list` needs `--include-all-users`, and so do `schedule list --v2` and `job-queue list`. `compute-config list` needs `--include-shared`. Services, workspaces and images include everyone's unless you pass `--created-by-me`.
   - **Archived items are hidden:** add `--include-archived` for jobs, services and images.
   - **Cloud and project:** leave out `--cloud` and `--project` to cover the whole org. Some help text says these default to your default cloud or project. For list commands, no filter is applied when you leave them out.
4. **Protect secrets.**
   - `service list -o json` includes `query_auth_token`, which is a live bearer token for querying the service. Remove it before saving or showing the output; the commands below already do this.
   - Job `entrypoint` values and workspace `config` can hold credentials. Summarize them instead of pasting them.
5. **Use files, not the conversation.** Write raw JSON to a scratch folder and do the math with Python. Don't page large JSON through the conversation.
6. **Handle failures.**
   - `Not authenticated` from `anyscale auth show`, "Credentials not found" or a 401 error: ask the user to run `anyscale login` themselves, or to set `ANYSCALE_CLI_TOKEN` in their shell. Never ask for a token in chat. A non-default control plane also needs `ANYSCALE_HOST`.
   - 403 or permission errors: record the gap in the report and keep going.
   - Errors from Beta commands (scheduler, machine pools, warm pools) usually mean the feature isn't enabled. Note it and move on.
   - Retry a failing call at most once.
7. **One org per login.** The CLI only sees the org that the current credentials belong to. To inspect another org, the user must log in with an account in that org.

If `anyscale` is missing, install it with `pip install -U anyscale`. If it can't reach Anyscale from this machine, tell the user. The skill needs a machine where they are logged in.

## Pick the smallest path

For a single question, use the targeted commands under "Common questions". Otherwise:

- **Running workloads (default):** step 1, step 2a, then "Clouds for jobs and services" and "Job creators" (the SDK version) from step 3, then step 4. Both are quick when only running workloads are listed.
- **Full inventory (only when asked):** step 1, step 2b, whichever parts of step 3 the question needs, then step 4.

## Step 1: Identity

```bash
anyscale auth show
```

## Step 2a: Collect running workloads (default, one shell call)

Run each step-2 script as a single command; shell variables don't carry over between calls. Each failure is logged and the script keeps going. The scripts work in bash and zsh. They avoid positional shell variables (dollar sign plus a digit), because the skill loader replaces those with the skill's arguments.

```bash
anyscale auth show 2>&1 | grep -q "Not authenticated" && { echo "Not logged in: ask the user to run 'anyscale login'"; exit 1; }
OUT="${TMPDIR:-/tmp}/anyscale-org-inspect/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT" && cd "$OUT" || exit 1
echo "Writing to $OUT"; echo running > scope.txt
B=(--no-interactive --max-items 100000 --page-size 50 -o json)  # an array, so zsh splits it too
why() { m=$(grep -iE "error|fail|forbidden|denied|permission|not found" "$f.err" | tail -n 2 | tr '\n' ' '); echo "${m:-$(tail -c 200 "$f.err" | tr '\n' ' ')}"; }
run() {  # run <file> <command...>: save stdout to <file>, log failures, keep going
  for f; do break; done; shift  # f = first argument
  if "$@" > "$f" 2> "$f.err" && [ -s "$f" ]; then echo "ok    $f"; rm -f "$f.err"
  else echo "FAIL  $f: $(why)"; rm -f "$f"; fi
}
run clouds.json      anyscale cloud list "${B[@]}"
run projects.json    anyscale project list "${B[@]}"
run jobs.json        anyscale job list --v2 --include-all-users --include-archived -s STARTING -s RUNNING "${B[@]}"
run workspaces.json  anyscale workspace_v2 list -s STARTING -s RUNNING -s UPDATING "${B[@]}"
anyscale service list --include-archived -s STARTING -s RUNNING -s UPDATING -s ROLLING_OUT -s ROLLING_BACK -s UNHEALTHY "${B[@]}" 2> services.json.err \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); [s.pop("query_auth_token",None) for s in d]; json.dump(d,sys.stdout,indent=1)' 2>/dev/null \
  > services.json && { echo "ok    services.json"; rm -f services.json.err; } \
  || { f=services.json; echo "FAIL  services.json: $(why)"; rm -f services.json; }
[ -f jobs.json ] || ! grep -q "entrypoint' cannot be empty" jobs.json.err 2>/dev/null \
  || echo "NEXT  jobs.json hit the empty-entrypoint bug: run 'Job list fallback' from this folder"
python3 - <<'EOF'
import glob, json
for f in sorted(glob.glob("*.json")):
    d = json.load(open(f))
    print(f"{len(d) if isinstance(d, list) else 'doc':>7}  {f}")
EOF
```

## Step 2b: Collect everything (full inventory only, one shell call)

Allow up to 10 minutes on large orgs.

```bash
anyscale auth show 2>&1 | grep -q "Not authenticated" && { echo "Not logged in: ask the user to run 'anyscale login'"; exit 1; }
OUT="${TMPDIR:-/tmp}/anyscale-org-inspect/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT" && cd "$OUT" || exit 1
echo "Writing to $OUT"; echo all > scope.txt
B=(--no-interactive --max-items 100000 --page-size 50 -o json)  # an array, so zsh splits it too
why() { m=$(grep -iE "error|fail|forbidden|denied|permission|not found" "$f.err" | tail -n 2 | tr '\n' ' '); echo "${m:-$(tail -c 200 "$f.err" | tr '\n' ' ')}"; }
run() {  # run <file> <command...>: save stdout to <file>, log failures, keep going
  for f; do break; done; shift  # f = first argument
  if "$@" > "$f" 2> "$f.err" && [ -s "$f" ]; then echo "ok    $f"; rm -f "$f.err"
  else echo "FAIL  $f: $(why)"; rm -f "$f"; fi
}
# Org shape
run clouds.json             anyscale cloud list "${B[@]}"
run projects.json           anyscale project list "${B[@]}"
# Workloads
run jobs.json               anyscale job list --v2 --include-all-users --include-archived "${B[@]}"
run workspaces.json         anyscale workspace_v2 list "${B[@]}"
run schedules.json          anyscale schedule list --v2 --include-all-users "${B[@]}"
run job_queues.json         anyscale job-queue list --include-all-users "${B[@]}"
anyscale service list --include-archived "${B[@]}" 2> services.json.err \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); [s.pop("query_auth_token",None) for s in d]; json.dump(d,sys.stdout,indent=1)' 2>/dev/null \
  > services.json && { echo "ok    services.json"; rm -f services.json.err; } \
  || { f=services.json; echo "FAIL  services.json: $(why)"; rm -f services.json; }
[ -f jobs.json ] || ! grep -q "entrypoint' cannot be empty" jobs.json.err 2>/dev/null \
  || echo "NEXT  jobs.json hit the empty-entrypoint bug: run 'Job list fallback' from this folder"
# People and access (owner-level; collaborators may get permission errors)
run users.json              anyscale user list "${B[@]}"
run service_accounts.json   anyscale service-account list --max-items 100000 -o json
run user_groups.json        anyscale user-group list --max-items 50 -o json
run invitations.json        anyscale organization-invitation list -o json
run permissions.json        anyscale user list-permissions --output-format json
# Images, quotas and capacity
run images.json             anyscale image list --include-archived "${B[@]}"
run resource_quotas.json    anyscale resource-quota list --max-items 1000 -o json
run machine_pools.json      anyscale machine-pool list -o json
run scheduler_overview.json anyscale scheduler overview -o json
run top_consumers.json      anyscale scheduler top-consumers --max-items 100 -o json
python3 - <<'EOF'
import glob, json
for f in sorted(glob.glob("*.json")):
    d = json.load(open(f))
    print(f"{len(d) if isinstance(d, list) else 'doc':>7}  {f}")
EOF
```

### Job list fallback

Some orgs contain a job with an empty entrypoint, for example one created outside the CLI. The CLI and the SDK both reject it while building their job model, so `job list` and `anyscale.job.list()` fail for the whole org with `'entrypoint' cannot be empty.` Step 2 prints `NEXT` when this happens. Then run the script below from the output folder. It reads the same list API without that check, follows `scope.txt`, and writes `jobs.json` with the cloud and creator already filled in. It copies named fields only, because the raw records include a `token`. Mention the fallback, and the number of jobs with an empty entrypoint, under Gaps.

The same script is in this skill's repo as `scripts/jobs_fallback.py`.

```bash
python3 - <<'EOF'
import json, os
import anyscale
from anyscale._private.anyscale_client import AnyscaleClient
from anyscale.client.openapi_client.models import ArchiveStatus
from anyscale.job._private.job_sdk import HA_JOB_STATE_TO_JOB_STATE, _normalize_state_filter

running_only = not os.path.exists("scope.txt") or open("scope.txt").read().strip() == "running"
names = lambda f: {x["id"]: x["name"] for x in json.load(open(f))} if os.path.exists(f) else {}
clouds, projects = names("clouds.json"), names("projects.json")
try:
    emails = {u.user_id: u.email for u in anyscale.user.list()}
except Exception as e:  # collaborators may not be allowed to list users
    print(f"user emails unavailable: {e}"); emails = {}

client, jobs, token = AnyscaleClient(), [], None
states = _normalize_state_filter(["STARTING", "RUNNING"]) if running_only else None
while True:
    page = client.list_jobs(state_filter=states, archive_status=ArchiveStatus.ALL, count=50, paging_token=token)
    for job in page.results:
        d = job.to_dict()
        state = d.get("state") or {}
        ha_state = state.get("current_state")
        jobs.append({
            "id": d["id"], "name": d["name"],
            "state": str(getattr(HA_JOB_STATE_TO_JOB_STATE.get(ha_state), "value", "UNKNOWN")),
            "backend_state": ha_state,
            "project": projects.get(d.get("project_id")),
            "cloud": clouds.get(d.get("cloud_id"), d.get("cloud_id")),
            "creator": (d.get("creator") or {}).get("email") or emails.get(d.get("creator_id"), d.get("creator_id")),
            "created_at": str(d.get("created_at") or ""),
            "status_updated_at": str(state.get("state_transitioned_at") or d.get("status_updated_at") or ""),
            "archived": bool(d.get("archived_at")),
            "entrypoint_empty": not (d.get("config") or {}).get("entrypoint"),
        })
    token = page.metadata.next_paging_token
    if not token:
        break
json.dump(jobs, open("jobs.json", "w"), indent=1)
print(f"ok    jobs.json ({len(jobs)} jobs via API fallback, "
      f"{sum(j['entrypoint_empty'] for j in jobs)} with an empty entrypoint)")
EOF
```

`user-group list` returns at most 50 groups, because that is the API's limit. If you get exactly 50, say the list may be incomplete.

## Step 3: Enrich

Run these from the output folder (`cd` into it in the same call). They follow the scope that step 2 saved in `scope.txt`.

**Clouds for jobs and services.** The job and service list output has no cloud field. Listing once per cloud fills that in. In the running view this is cheap, so do it by default:

```bash
python3 - <<'EOF'
import json, os, subprocess
BATCH = ["--include-archived", "--no-interactive", "--max-items", "100000", "--page-size", "50", "-o", "json"]
running_only = not os.path.exists("scope.txt") or open("scope.txt").read().strip() == "running"
def states(*names):
    return [arg for name in names for arg in ("-s", name)] if running_only else []
LISTS = {
    "job": ["anyscale", "job", "list", "--v2", "--include-all-users", *states("STARTING", "RUNNING")],
    "service": ["anyscale", "service", "list",
                *states("STARTING", "RUNNING", "UPDATING", "ROLLING_OUT", "ROLLING_BACK", "UNHEALTHY")],
}
if os.path.exists("jobs.json") and any("cloud" in j for j in json.load(open("jobs.json"))):
    del LISTS["job"]  # the job list fallback already filled in clouds
cloud_of = {}
for cloud in json.load(open("clouds.json")):
    for kind, cmd in LISTS.items():
        run = subprocess.run(cmd + ["--cloud", cloud["name"], *BATCH], capture_output=True, text=True)
        if run.returncode != 0 or not run.stdout.strip():
            print(f"FAIL {kind}s in {cloud['name']}: {run.stderr.strip()[-300:]}")
            continue
        for item in json.loads(run.stdout):  # held in memory only; tokens never saved
            cloud_of[item["id"]] = cloud["name"]
json.dump(cloud_of, open("cloud_by_id.json", "w"), indent=1)
print(f"Mapped {len(cloud_of)} jobs and services to clouds")
EOF
```

**Compute configs.** These come in pages linked by `next_token`:

```bash
python3 - <<'EOF'
import json, subprocess
configs, token = [], None
while True:
    cmd = ["anyscale", "compute-config", "list", "--include-shared", "--max-items", "50", "-o", "json"]
    if token:
        cmd += ["--next-token", token]
    page = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    configs += page.get("results") or []
    token = (page.get("metadata") or {}).get("next_token")
    if not token:
        break
json.dump(configs, open("compute_configs.json", "w"), indent=1)
print(f"{len(configs)} compute configs")
EOF
```

**Job creators.** The job list output has no creator. For a few jobs, run `anyscale job status --id <id> -o json` and read `creator_id`, then match it against `users.json`. For many jobs, use the Python SDK that comes with the CLI. Skip this if the job list fallback ran, because its `jobs.json` already has creators; the SDK call fails the same way.

```bash
python3 - <<'EOF'
import json, os, anyscale
running_only = not os.path.exists("scope.txt") or open("scope.txt").read().strip() == "running"
try:
    emails = {u.user_id: u.email for u in anyscale.user.list()}
except Exception as e:  # collaborators may not be allowed to list users
    print(f"user emails unavailable: {e}"); emails = {}
rows = [{"id": j.id, "name": j.name, "state": str(j.state),
         "creator": emails.get(j.creator_id, j.creator_id),
         "cloud": getattr(j.config, "cloud", None), "project": getattr(j.config, "project", None)}
        for j in anyscale.job.list(include_all_users=True, include_archived=True, page_size=50,
                                   state_filter=["STARTING", "RUNNING"] if running_only else None)]
json.dump(rows, open("jobs_with_creator.json", "w"), indent=1)
print(f"{len(rows)} jobs with creators")
EOF
```

## Step 4: Summarize

Run this from the output folder. It reads whichever files exist.

```bash
python3 - <<'EOF'
import collections, datetime as dt, json, os

def load(name, empty=None):
    if not os.path.exists(name) or os.path.getsize(name) == 0:
        return [] if empty is None else empty
    return json.load(open(name))

now = dt.datetime.now(dt.timezone.utc)
def days_since(ts):
    if not ts:
        return None
    t = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return (now - (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc))).days

clouds = {c["id"]: c["name"] for c in load("clouds.json")}
projects = {p["id"]: p["name"] for p in load("projects.json")}
cloud_of = load("cloud_by_id.json", {})
creator_of = {j["id"]: j["creator"] for j in load("jobs_with_creator.json")}
jobs, services, workspaces = load("jobs.json"), load("services.json"), load("workspaces.json")
running_only = not os.path.exists("scope.txt") or open("scope.txt").read().strip() == "running"
LIVE = {"job": {"STARTING", "RUNNING"},
        "service": {"STARTING", "RUNNING", "UPDATING", "ROLLING_OUT", "ROLLING_BACK", "UNHEALTHY"},
        "workspace": {"STARTING", "RUNNING", "UPDATING"}}

print("Scope:", "running jobs, services and workspaces" if running_only else "full inventory")
print(f"{'kind':<11}{'listed':>7}{'running':>9}")
for kind, items in (("job", jobs), ("service", services), ("workspace", workspaces)):
    print(f"{kind:<11}{len(items):>7}{sum(i.get('state') in LIVE[kind] for i in items):>9}")
if os.path.exists("schedules.json"):
    schedules = load("schedules.json")
    print(f"{'schedule':<11}{len(schedules):>7}{sum(s.get('state') == 'ENABLED' for s in schedules):>9}  (enabled)")
if os.path.exists("job_queues.json"):
    print(f"{'job queue':<11}{len(load('job_queues.json')):>7}")

def breakdown(title, items, key, top=15):
    if not items:
        return
    print(f"\n{title}")
    for k, n in collections.Counter(key(i) or "(none)" for i in items).most_common(top):
        print(f"  {n:>6}  {k}")

breakdown("Jobs by state", jobs, lambda j: j.get("state"))
breakdown("Services by state", services, lambda s: s.get("state"))
breakdown("Workspaces by state", workspaces, lambda w: w.get("state"))
breakdown("Jobs by project", jobs, lambda j: j.get("project") or "default")
breakdown("Services by project", services, lambda s: s.get("project"))
breakdown("Workspaces by project", workspaces, lambda w: projects.get(w.get("project_id"), w.get("project_id")))
breakdown("Workspaces by cloud", workspaces, lambda w: clouds.get(w.get("cloud_id"), w.get("cloud_id")))
if cloud_of or any("cloud" in j for j in jobs):
    breakdown("Jobs by cloud", jobs, lambda j: cloud_of.get(j["id"]) or j.get("cloud"))
    breakdown("Services by cloud", services, lambda s: cloud_of.get(s["id"]))
breakdown("Services by owner", services, lambda s: s.get("creator"))
breakdown("Workspaces by owner", workspaces, lambda w: w.get("creator_email"))

rows = []  # one row per running workload
for j in jobs:
    if j.get("state") in LIVE["job"]:
        rows.append(("job", j, j.get("project") or "default", cloud_of.get(j["id"]) or j.get("cloud"),
                     creator_of.get(j["id"]) or j.get("creator"),
                     days_since(j.get("status_updated_at") or j.get("created_at"))))
for s in services:
    if s.get("state") in LIVE["service"]:
        rows.append(("service", s, s.get("project"), cloud_of.get(s["id"]), s.get("creator"),
                     days_since((s.get("primary_version") or {}).get("created_at"))))
for w in workspaces:
    if w.get("state") in LIVE["workspace"]:
        rows.append(("workspace", w, projects.get(w.get("project_id"), w.get("project_id")),
                     clouds.get(w.get("cloud_id"), w.get("cloud_id")), w.get("creator_email"),
                     days_since(w.get("last_started_at"))))
rows.sort(key=lambda r: -1 if r[5] is None else r[5], reverse=True)
print(f"\nRunning now: {len(rows)}" + (" (longest-running 50 shown)" if len(rows) > 50 else ""))
for kind, item, project, cloud, owner, days in rows[:50]:
    since = "?" if days is None else f"{days}d"
    print(f"  {kind:<9} {item['state']:<12} {since:>5}  {item['name']} ({item['id']})"
          f"  project={project or '?'} cloud={cloud or '?'} owner={owner or '?'}")

print("\nNeeds attention")
for w in workspaces:
    d = days_since(w.get("last_started_at"))
    if w.get("state") == "RUNNING" and d is not None and d >= 7:
        print(f"  workspace {w['name']} ({w['id']}) running {d} days, owner {w.get('creator_email')}")
for s in services:
    if s.get("state") in {"UNHEALTHY", "SYSTEM_FAILURE", "UNKNOWN"}:
        print(f"  service {s['name']} ({s['id']}) is {s['state']}, owner {s.get('creator')}")
if not running_only:
    failed = [j for j in jobs if j.get("state") == "FAILED"
              and (days_since(j.get("ended_at") or j.get("status_updated_at")) or 999) <= 7]
    print(f"  Jobs failed in the last 7 days: {len(failed)}")
    for j in failed[:10]:
        print(f"    {j['name']} ({j['id']}), project {j.get('project') or 'default'}")
EOF
```

In "Running now", the age is the time in the current state for jobs, the time since the live version was deployed for services, and the time since the last start for workspaces.

## Report format

```markdown
**Anyscale org: running workloads | full inventory** · <org name> · <UTC time> · as <email> (<role>)
Coverage: whole organization | only the clouds and projects this login can see

|            | Running now | Total (full inventory only) | Notes                                         |
|------------|-------------|-----------------------------|-----------------------------------------------|
| Jobs       |             |                             | failed in the last 7 days (full inventory): N |
| Services   |             |                             | unhealthy: N                                  |
| Workspaces |             |                             | running 7+ days: N                            |

**Running now:** one row per workload with name, ID, state, project, cloud, owner and age, longest-running first. Show at most 25 rows and say how many more there are.
**Needs attention:** each item named, with its ID and owner.
**By project, cloud and owner:** top rows only.
**Gaps:** commands that failed or were skipped, and why. Raw files are in <folder>.
```

Keep the report about what exists. In a full inventory, add rows for schedules and job queues. After a running-only report, offer the full inventory in one line. Offer to pass any item in "Needs attention" to `/anyscale-platform-inspect` for a root cause.

## Common questions

Add `--cloud <name>` and/or `--project <name>` to any of these to narrow them.

```bash
# What's running right now?
anyscale job list --v2 --include-all-users -s STARTING -s RUNNING --no-interactive --max-items 100000 --page-size 50 -o json
anyscale service list -s STARTING -s RUNNING -s UPDATING -s ROLLING_OUT -s ROLLING_BACK -s UNHEALTHY --no-interactive --max-items 100000 --page-size 50 -o json | python3 -c 'import json,sys; d=json.load(sys.stdin); [s.pop("query_auth_token",None) for s in d]; print(json.dumps(d,indent=1))'
anyscale workspace_v2 list -s STARTING -s RUNNING -s UPDATING --no-interactive --max-items 100000 --page-size 50 -o json
anyscale scheduler top-consumers --max-items 20 -o json      # clusters holding the most nodes
anyscale cluster list --include-all-projects --max-items 1000  # active clusters in every project (text only)

# What failed recently? (set the date)
anyscale job list --v2 --include-all-users --include-archived -s FAILED --status-updated-at-from 2026-01-01T00:00:00Z --no-interactive --max-items 100000 --page-size 50 -o json
anyscale service list -s UNHEALTHY -s SYSTEM_FAILURE --no-interactive --max-items 100000 --page-size 50 -o json | python3 -c 'import json,sys; d=json.load(sys.stdin); [s.pop("query_auth_token",None) for s in d]; print(json.dumps(d,indent=1))'
anyscale workspace_v2 list -s ERRORED --no-interactive --max-items 100000 --page-size 50 -o json

# Who has access?
anyscale user list --no-interactive --max-items 100000 --page-size 50 -o json
anyscale user list-permissions --output-format json          # per-user cloud and project roles, plus org owners

# Usage and spend (needs a date range; writes a zipped CSV)
anyscale aggregated-instance-usage download-csv --start-date 2026-01-01 --end-date 2026-01-31 --directory usage --hide-progress-bar true

# Quotas, scheduler and warm pools
anyscale resource-quota list --max-items 1000 -o json
anyscale scheduler overview -o json
anyscale scheduler queue list --max-items 200 -o json
anyscale warm-pool list --cloud <cloud name> -o json           # one cloud at a time
```

**One person's workloads:** filter `services.json` on `creator` and `workspaces.json` on `creator_email`. For jobs, use "Job creators" in step 3.

## What each list returns

| File | Fields | Missing |
|---|---|---|
| `jobs.json` | id, name, state (STARTING, RUNNING, SUCCEEDED, FAILED, TERMINATED), entrypoint, project (null = default project), created_at, updated_at, status_updated_at, ended_at | cloud, creator |
| `services.json` | id, name, state, creator (email), project, primary_version, canary_version, versions, ended_at | cloud (add `-v` to get each version's config, which is heavier) |
| `workspaces.json` | id, name, state, cloud_id, project_id, creator_id, creator_email, created_at, last_started_at, cluster_id | none |
| `schedules.json` | id, name, state (ENABLED, DISABLED), cron_expression, timezone, project | creator, cloud |
| `job_queues.json` | id, name, state, creator_email, project_id, created_at and more | none |
| `clouds.json` | id, name, provider, region, compute_stack, is_default, created_at | none |
| `projects.json` | id, name, description, created_at, creator_id, parent_cloud_id | none |
| `users.json` | email, name, user_id, created_at, permission_level | none |

Service states are STARTING, RUNNING, UPDATING, ROLLING_OUT, ROLLING_BACK, UNHEALTHY, TERMINATING, TERMINATED, UNKNOWN and SYSTEM_FAILURE. Workspace states are STARTING, UPDATING, RUNNING, TERMINATING, TERMINATED, ERRORED and UNKNOWN.

These notes match Anyscale CLI 0.26.x. If a flag is rejected, check `anyscale <group> <command> --help` and adjust.