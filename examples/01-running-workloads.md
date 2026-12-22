# Example 1: what's running across the org?

The default scope. The data below is made up; IDs are shortened.

## Prompt

```text
/anyscale-org-inspect
```

## What the skill runs

1. `anyscale auth show`: the identity is an org owner, so coverage is the whole org.
2. `scripts/collect.sh running`: clouds, projects, and the jobs, services and workspaces in running states, all with `--max-items 100000 --include-all-users --include-archived`. `jobs.json` fails with `'entrypoint' cannot be empty.`, so it runs the job list fallback automatically.
3. `scripts/enrich.py <OUT>`: one service list per cloud, to fill in clouds. Creators are skipped because the fallback already has them.
4. `scripts/summarize.py <OUT>`: counts, the running table and "needs attention".

```text
ok    clouds.json
ok    projects.json
FAIL  jobs.json:     "error": {
ok    workspaces.json
ok    services.json
NOTE  job list hit the empty-entrypoint bug; using the API fallback
ok    jobs.json (4 jobs via API fallback, 2 with an empty entrypoint)
OUT=/tmp/anyscale-org-inspect/20261222T170619Z
ok    cloud_by_id.json (7 jobs and services mapped to clouds)
skip  jobs_with_creator.json (jobs.json from the fallback already has creators)
```

## Report

**Anyscale org: running workloads** · acme-ml · 2026-12-22 17:06 UTC · as alice@example.com (owner)
Coverage: whole organization (6 clouds, 18 projects)

|            | Running now | Notes |
|------------|-------------|-------|
| Jobs       | 4 | 2 stuck in STARTING for 40+ days |
| Services   | 3 | unhealthy: 1 |
| Workspaces | 5 | running 7+ days: 2 |

**Running now** (longest-running first)

| Kind | State | Age | Name (ID) | Project | Cloud | Owner |
|---|---|---|---|---|---|---|
| job | STARTING | 61d | nightly-etl-v1 (`prodjob_7x…`) | data-eng | aws-us-west-2 | bob@example.com |
| job | STARTING | 44d | eval-sweep (`prodjob_k2…`) | research | gcp-us-central1 | carol@example.com |
| service | UNHEALTHY | 21d | ranker-api (`service2_9q…`) | search | aws-us-west-2 | dan@example.com |
| workspace | RUNNING | 19d | carol-dev (`expwrk_3m…`) | research | gcp-us-central1 | carol@example.com |
| workspace | RUNNING | 9d | feature-store-debug (`expwrk_p8…`) | data-eng | aws-us-west-2 | bob@example.com |
| … | | | | | | |

**Needs attention**
- `ranker-api` (`service2_9q…`) is UNHEALTHY. Owner dan@example.com.
- `nightly-etl-v1` and `eval-sweep` have been in STARTING for 61 and 44 days and never got a cluster. Both have an empty entrypoint.
- Workspaces `carol-dev` (19 days) and `feature-store-debug` (9 days) have been running more than a week.

**By owner:** bob@example.com 4 · carol@example.com 4 · dan@example.com 2 · others 2

**Gaps:** `anyscale job list` failed on a job with an empty entrypoint, so jobs came from the list API through the fallback. Raw files are in `$TMPDIR/anyscale-org-inspect/20261222T170619Z`.

Want the full inventory (every state, failures, schedules, people)? I can also pass `ranker-api` to `/anyscale-platform-inspect` for a root cause.
