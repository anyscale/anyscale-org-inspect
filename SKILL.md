---
name: "anyscale-org-inspect"
description: "Read-only, org-wide Anyscale inventory with the Anyscale CLI. Find, count and audit jobs, services, workspaces, schedules, clouds, projects, users and usage across every cloud and project. Use this whenever someone asks what's running, failing, stuck or idle across an Anyscale org, who owns which workloads, who has access, or for an Anyscale inventory, audit or usage report, even if they don't say 'org' or 'inventory'."
---

# Anyscale org inspect

This skill gives a read-only, organization-wide view of an Anyscale account through the `anyscale` CLI. It answers questions such as "what's running across our org?", "which jobs failed this week, by project?", "who owns the running workspaces?" and "give me a full inventory".

It works alongside `/anyscale-platform-inspect`, which diagnoses one workload at a time. Use this skill to find workloads across the org, then hand a specific job, service or workspace to `/anyscale-platform-inspect <id or console URL>` if that skill is installed.

The data collection is done by scripts in `scripts/`. Run them; you don't need to read them. Below, `SKILL_DIR` means this skill's base directory, which is shown when the skill loads. Every script takes the output folder as an argument, so no `cd` is needed.

| Script | What it does |
|---|---|
| `scripts/collect.sh [running\|all]` | Checks login, then writes the JSON snapshot to a new folder and prints `OUT=<folder>` last. Strips service tokens. Falls back to `jobs_fallback.py` on the empty-entrypoint bug. |
| `scripts/enrich.py <OUT> [clouds] [creators] [compute-configs]` | Fills in the clouds for jobs and services, job creators, and compute configs. Runs clouds and creators by default. |
| `scripts/summarize.py <OUT> [--top N]` | Counts, breakdowns, the running table (longest first) and "needs attention". |
| `scripts/jobs_fallback.py <OUT>` | Lists jobs from the API when `job list` fails. `collect.sh` calls it for you. |

## Choose the scope

Unless the user asks for more, report only the workloads that are running now, meaning up or coming up and holding compute: jobs STARTING or RUNNING; services STARTING, RUNNING, UPDATING, ROLLING_OUT, ROLLING_BACK or UNHEALTHY; workspaces STARTING, RUNNING or UPDATING. That default answers the common question quickly and cheaply.

Collect the full inventory (`all`) only when the user asks for it with words like "all", "everything", "full inventory", "audit", "history", "terminated" or "failed". It covers every state, archived items, schedules, people, images and quotas, and can take 10 to 20 minutes on a large org; run it in the background. If the user names one state, filter on exactly that state. Say which scope you used at the top of every answer.

## Rules

1. **Read-only.** Use only `list`, `get`, `status`, `show`, `get-default`, `list-permissions`, `overview`, `top-consumers` and `aggregated-instance-usage download-csv`, which only writes a local zip file. Never archive, delete, terminate, submit, deploy, roll back, create, update, apply, set, pause, resume, run, register, set up, change tags, enforce SCIM groups, manage tokens, or log in or out. People use this skill to look, not to act. If they want a change, report what you found and leave the change to them.
2. **Identity first.** Run `anyscale auth show`. An `owner` sees every resource in the org. A `collaborator` sees only the clouds and projects they've been granted, and service accounts are always collaborators. Start every answer with the identity and how much of the org it covers, so readers know whether the counts are complete.
3. **Don't trust CLI list defaults.** They silently return 10 items and only your own jobs. The scripts handle this. For one-off commands, use the flags under "Common questions". `references/data-model.md` has the details.
4. **Protect secrets.** `service list` output includes `query_auth_token`, a live bearer token. Remove it before you save or show anything (`collect.sh` does this). Raw job records include a `token`, and job entrypoints and workspace configs can hold credentials. Summarize them; don't paste them.
5. **Use files, not the conversation.** Keep raw JSON in the output folder and do the math with the scripts or a short Python snippet. Paging large JSON through the chat wastes context and invites mistakes.
6. **Handle failures.**
   - `Not authenticated`, "Credentials not found" or a 401: ask the user to run `anyscale login` themselves, or to set `ANYSCALE_CLI_TOKEN` in their shell. Never ask for a token in chat. A non-default control plane also needs `ANYSCALE_HOST`.
   - 403 or permission errors: record the gap in the report and keep going.
   - Errors from Beta commands (scheduler, machine pools, warm pools) usually mean the feature isn't enabled. Note it and move on.
   - Retry a failing call at most once.
7. **One org per login.** The CLI only sees the org the current credentials belong to.

If `anyscale` is missing, install it with `pip install -U anyscale`. If this machine can't reach Anyscale, tell the user. The skill needs a machine where they're logged in.

## Workflow

For a single question, use the matching command under "Common questions" instead of a full collection. Otherwise:

```bash
anyscale auth show
bash SKILL_DIR/scripts/collect.sh running          # or: all
python3 SKILL_DIR/scripts/enrich.py <OUT>           # clouds + creators; add compute-configs if the question needs them
python3 SKILL_DIR/scripts/summarize.py <OUT>
```

Replace `<OUT>` with the folder from the `OUT=` line. Each script logs `ok`, `FAIL` or `skip` per file and keeps going, so read its output for gaps before writing the report. In the full inventory, `enrich.py` clouds runs one list per cloud per kind; skip it when the question doesn't need clouds.

To answer something the summary doesn't cover, such as one person's workloads, filter the JSON in `<OUT>` with a short Python snippet. `references/data-model.md` lists the fields in each file and the two shapes of `jobs.json`.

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
**Gaps:** commands that failed or were skipped and why, including whether the job list fallback ran. Raw files are in <OUT>.
```

Keep the report about what exists. In a full inventory, add rows for schedules and job queues. After a running-only report, offer the full inventory in one line. Offer to pass any item under "Needs attention" to `/anyscale-platform-inspect` for a root cause. If the user wants a PDF or another file, build it from the JSON already in `<OUT>` instead of collecting again.

## Common questions

Add `--cloud <name>` and/or `--project <name>` to narrow any of these. Each command already carries the flags that stop the CLI from trimming results.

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

If a `job list` command fails with `'entrypoint' cannot be empty.`, run `collect.sh` instead. Its fallback reads jobs from the API; filter its `jobs.json` for the question.

These notes match Anyscale CLI 0.26.x. If a flag is rejected, check `anyscale <group> <command> --help` and adjust.
