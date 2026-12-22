"""Print counts, breakdowns, the running-workload table and "needs attention" from a collected folder.

Usage: summarize.py <output-folder> [--top N]
Reads whichever files exist. Ages: time in the current state for jobs, time since the live
version was deployed for services, time since the last start for workspaces.
"""
import argparse, collections, datetime as dt, json, os

ap = argparse.ArgumentParser()
ap.add_argument("folder", nargs="?", default=".")
ap.add_argument("--top", type=int, default=50, help="rows of the running table to print")
args = ap.parse_args()
os.chdir(args.folder)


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
job_cloud = lambda j: cloud_of.get(j["id"]) or j.get("cloud")
job_creator = lambda j: creator_of.get(j["id"]) or j.get("creator")
LIVE = {"job": {"STARTING", "RUNNING"},
        "service": {"STARTING", "RUNNING", "UPDATING", "ROLLING_OUT", "ROLLING_BACK", "UNHEALTHY"},
        "workspace": {"STARTING", "RUNNING", "UPDATING"}}

print("Scope:", "running jobs, services and workspaces" if running_only else "full inventory")
if any("backend_state" in j for j in jobs):
    print("Jobs came from the API fallback (job list hit the empty-entrypoint bug);",
          sum(bool(j.get("entrypoint_empty")) for j in jobs), "have an empty entrypoint")
print(f"{'kind':<11}{'listed':>7}{'running':>9}")
for kind, items in (("job", jobs), ("service", services), ("workspace", workspaces)):
    if not os.path.exists(f"{kind}s.json"):  # a failed list is a gap, not a zero
        print(f"{kind:<11}  not collected (see collect.sh output)")
        continue
    print(f"{kind:<11}{len(items):>7}{sum(i.get('state') in LIVE[kind] for i in items):>9}")
if os.path.exists("schedules.json"):
    schedules = load("schedules.json")
    print(f"{'schedule':<11}{len(schedules):>7}{sum(s.get('state') == 'ENABLED' for s in schedules):>9}  (enabled)")
if os.path.exists("job_queues.json"):
    print(f"{'job queue':<11}{len(load('job_queues.json')):>7}")
if len(load("user_groups.json")) == 50:
    print("user_groups.json has exactly 50 groups, the API's limit: the list may be incomplete")


def breakdown(title, items, key, top=15):
    if not items:
        return
    print(f"\n{title}")
    for k, n in collections.Counter(key(i) or "(none)" for i in items).most_common(top):
        print(f"  {n:>6}  {k}")


breakdown("Jobs by state", jobs, lambda j: j.get("state"))
breakdown("Jobs by backend state", [j for j in jobs if "backend_state" in j], lambda j: j.get("backend_state"))
breakdown("Services by state", services, lambda s: s.get("state"))
breakdown("Workspaces by state", workspaces, lambda w: w.get("state"))
breakdown("Jobs by project", jobs, lambda j: j.get("project") or "default")
breakdown("Services by project", services, lambda s: s.get("project"))
breakdown("Workspaces by project", workspaces, lambda w: projects.get(w.get("project_id"), w.get("project_id")))
breakdown("Workspaces by cloud", workspaces, lambda w: clouds.get(w.get("cloud_id"), w.get("cloud_id")))
if cloud_of or any("cloud" in j for j in jobs):
    breakdown("Jobs by cloud", jobs, job_cloud)
    breakdown("Services by cloud", services, lambda s: cloud_of.get(s["id"]))
breakdown("Jobs by owner", jobs, job_creator)
breakdown("Services by owner", services, lambda s: s.get("creator"))
breakdown("Workspaces by owner", workspaces, lambda w: w.get("creator_email"))

rows = []  # one row per running workload
for j in jobs:
    if j.get("state") in LIVE["job"]:
        rows.append(("job", j, j.get("project") or "default", job_cloud(j), job_creator(j),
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
print(f"\nRunning now: {len(rows)}" + (f" (longest-running {args.top} shown)" if len(rows) > args.top else ""))
for kind, item, project, cloud, owner, days in rows[:args.top]:
    since = "?" if days is None else f"{days}d"
    state = item.get("backend_state") or item["state"]
    print(f"  {kind:<9} {state:<22} {since:>5}  {item['name']} ({item['id']})"
          f"  project={project or '?'} cloud={cloud or '?'} owner={owner or '?'}")

print("\nNeeds attention")
for j in jobs:
    d = days_since(j.get("status_updated_at"))
    if j.get("state") == "STARTING" and d is not None and d >= 1:
        print(f"  job {j['name']} ({j['id']}) starting for {d} days, owner {job_creator(j)}")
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
