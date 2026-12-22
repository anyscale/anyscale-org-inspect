"""Write jobs.json when `anyscale job list` fails with "'entrypoint' cannot be empty."

Usage: jobs_fallback.py <output-folder>

Reads the same list API the SDK uses but skips the SDK's per-job model check, so one
malformed job no longer breaks the whole listing. Follows the scope in scope.txt and
fills in each job's cloud and creator. collect.sh runs it automatically when needed.
Only named fields are copied: the raw records carry a `token` that must not be saved.
"""
import json, os, sys
import anyscale
from anyscale._private.anyscale_client import AnyscaleClient
from anyscale.client.openapi_client.models import ArchiveStatus
from anyscale.job._private.job_sdk import HA_JOB_STATE_TO_JOB_STATE, _normalize_state_filter

os.chdir(sys.argv[1] if len(sys.argv) > 1 else ".")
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
