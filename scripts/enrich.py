"""Fill in what the list output leaves out: clouds for jobs and services, job creators, compute configs.

Usage: enrich.py <output-folder> [clouds] [creators] [compute-configs]
  With no parts named, runs clouds and creators (the running-workloads default).
  clouds           cloud_by_id.json: one job and service list per cloud (8 in parallel)
  creators         jobs_with_creator.json via the SDK; skipped when jobs.json came from the fallback
  compute-configs  compute_configs.json, following next_token pages
Follows the scope in scope.txt. Read-only.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

os.chdir(sys.argv[1] if len(sys.argv) > 1 else ".")
parts = set(sys.argv[2:]) or {"clouds", "creators"}
running_only = not os.path.exists("scope.txt") or open("scope.txt").read().strip() == "running"
jobs = json.load(open("jobs.json")) if os.path.exists("jobs.json") else []
from_fallback = any("cloud" in j for j in jobs)  # the fallback already has clouds and creators

BATCH = ["--include-archived", "--no-interactive", "--max-items", "100000", "--page-size", "50", "-o", "json"]
JOB_STATES = ("STARTING", "RUNNING")
SERVICE_STATES = ("STARTING", "RUNNING", "UPDATING", "ROLLING_OUT", "ROLLING_BACK", "UNHEALTHY")


def states(names):
    return [arg for name in names for arg in ("-s", name)] if running_only else []


def clouds():
    lists = {"service": ["anyscale", "service", "list", *states(SERVICE_STATES)]}
    if not from_fallback:
        lists["job"] = ["anyscale", "job", "list", "--v2", "--include-all-users", *states(JOB_STATES)]

    def one(task):
        cloud, kind = task
        run = subprocess.run(lists[kind] + ["--cloud", cloud, *BATCH], capture_output=True, text=True)
        if run.returncode != 0 or not run.stdout.strip():
            return cloud, kind, None, run.stderr.strip()[-300:]
        return cloud, kind, [item["id"] for item in json.loads(run.stdout)], None  # tokens never saved

    tasks = [(c["name"], kind) for c in json.load(open("clouds.json")) for kind in lists]
    cloud_of = {}
    with ThreadPoolExecutor(8) as pool:
        for cloud, kind, ids, err in pool.map(one, tasks):
            if ids is None:
                print(f"FAIL {kind}s in {cloud}: {err}")
            else:
                cloud_of.update({i: cloud for i in ids})
    cloud_of.update({j["id"]: j["cloud"] for j in jobs if j.get("cloud")})
    json.dump(cloud_of, open("cloud_by_id.json", "w"), indent=1)
    print(f"ok    cloud_by_id.json ({len(cloud_of)} jobs and services mapped to clouds)")


def creators():
    if from_fallback:
        print("skip  jobs_with_creator.json (jobs.json from the fallback already has creators)")
        return
    import anyscale
    try:
        emails = {u.user_id: u.email for u in anyscale.user.list()}
    except Exception as e:  # collaborators may not be allowed to list users
        print(f"user emails unavailable: {e}"); emails = {}
    rows = [{"id": j.id, "name": j.name, "state": str(j.state),
             "creator": emails.get(j.creator_id, j.creator_id),
             "cloud": getattr(j.config, "cloud", None), "project": getattr(j.config, "project", None)}
            for j in anyscale.job.list(include_all_users=True, include_archived=True, page_size=50,
                                       state_filter=list(JOB_STATES) if running_only else None)]
    json.dump(rows, open("jobs_with_creator.json", "w"), indent=1)
    print(f"ok    jobs_with_creator.json ({len(rows)} jobs)")


def compute_configs():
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
    print(f"ok    compute_configs.json ({len(configs)} compute configs)")


for name, fn in (("clouds", clouds), ("creators", creators), ("compute-configs", compute_configs)):
    if name in parts:
        try:
            fn()
        except Exception as e:  # log and keep going, like collect.sh
            print(f"FAIL  {name}: {e!r}"[:400])
