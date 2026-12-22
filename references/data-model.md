# What each collected file contains

Read this when you filter or join the JSON in an output folder yourself, for example to answer a question `summarize.py` doesn't cover.

## Files

| File | Fields | Missing (and where to get it) |
|---|---|---|
| `jobs.json` (CLI) | id, name, state (STARTING, RUNNING, SUCCEEDED, FAILED, TERMINATED), entrypoint, project (null = default project), created_at, updated_at, status_updated_at, ended_at | cloud (`cloud_by_id.json`), creator (`jobs_with_creator.json`) |
| `jobs.json` (fallback) | id, name, state, backend_state, project, cloud, creator, created_at, status_updated_at, archived, entrypoint_empty | entrypoint, ended_at |
| `services.json` | id, name, state, creator (email), project, primary_version, canary_version, versions, ended_at | cloud (`cloud_by_id.json`); `query_auth_token` is stripped on purpose |
| `workspaces.json` | id, name, state, cloud_id, project_id, creator_id, creator_email, created_at, last_started_at, cluster_id | none |
| `schedules.json` | id, name, state (ENABLED, DISABLED), cron_expression, timezone, project | creator, cloud |
| `job_queues.json` | id, name, state, creator_email, project_id, created_at and more | none |
| `clouds.json` | id, name, provider, region, compute_stack, is_default, created_at | none |
| `projects.json` | id, name, description, created_at, creator_id, parent_cloud_id | none |
| `users.json` | email, name, user_id, created_at, permission_level | none |
| `cloud_by_id.json` | job or service id → cloud name | |
| `jobs_with_creator.json` | id, name, state, creator, cloud, project | |
| `scope.txt` | `running` or `all` | |

Tell the two `jobs.json` shapes apart by the `backend_state` key, which only the fallback writes.

## States

- **Jobs (CLI):** STARTING, RUNNING, SUCCEEDED, FAILED, TERMINATED, UNKNOWN.
- **Jobs (backend, fallback only):** PENDING and AWAITING_CLUSTER_START map to STARTING. UPDATING, RUNNING, RESTARTING, CLEANING_UP and ERRORED map to RUNNING. SUCCESS maps to SUCCEEDED. BROKEN and OUT_OF_RETRIES map to FAILED. TERMINATED maps to TERMINATED.
- **Services:** STARTING, RUNNING, UPDATING, ROLLING_OUT, ROLLING_BACK, UNHEALTHY, TERMINATING, TERMINATED, UNKNOWN, SYSTEM_FAILURE.
- **Workspaces:** STARTING, UPDATING, RUNNING, TERMINATING, TERMINATED, ERRORED, UNKNOWN.

## CLI list defaults that hide data

Both scripts already handle these. Apply them yourself when you write a one-off command.

- **10-item limit.** Without a terminal, or with `-o json`, list commands run in batch mode and return only 10 items. Pass `--no-interactive --max-items 100000 --page-size 50 -o json`.
- **"Mine only."** `job list`, `schedule list --v2` and `job-queue list` need `--include-all-users`. `compute-config list` needs `--include-shared`. Services, workspaces and images include everyone's unless you pass `--created-by-me`.
- **Archived items are hidden.** Add `--include-archived` for jobs, services and images.
- **Cloud and project.** Leave out `--cloud` and `--project` to cover the whole org. Some help text says they default to your default cloud or project, but list commands apply no filter when they're left out.
- **`user-group list`** returns at most 50 groups, because that is the API's limit. If you get exactly 50, say the list may be incomplete.

## Known CLI bugs

### Empty entrypoint

If any job in the org has an empty entrypoint, for example one created outside the CLI, `anyscale job list` and `anyscale.job.list()` fail for the whole org with `'entrypoint' cannot be empty.` `collect.sh` detects this and runs `jobs_fallback.py`, which reads the same list API without the SDK's model check. Report it under Gaps, with the count of jobs that have an empty entrypoint. Those jobs are often the stuck ones.

### One bad record breaks a whole list

The CLI builds a model for every item and gives up on the whole list at the first item it can't parse. Seen so far:

- `service list` fails with `Failed to list services: async parse failed on item N: Failed to get image URI for ID <image>.` when a service refers to an image that no longer resolves. Running-only lists can still work if that service isn't running.
- `schedule list --v2` fails with `sync parse error: Failed to get compute config for ID cpt_...` when a schedule refers to a deleted compute config.

There is no fallback for these yet. Report them under Gaps with the ID from the message, and narrow the list with `-s <state>` or `--cloud <name>` to get the items that do parse.
