# Example 3: targeted questions

For a single question the skill skips the full collection and runs the matching command from "Common questions". Each answer still starts with the identity and the coverage. The data below is made up.

## "Which workspaces are in an error state?"

```bash
anyscale workspace_v2 list -s ERRORED --no-interactive --max-items 100000 --page-size 50 -o json
```

> as alice@example.com (owner), whole org: **2 errored workspaces**. `gpu-notebook` (`expwrk_4t…`, research, carol@example.com) and `old-demo` (`expwrk_8z…`, default, eve@example.com).

## "What has bob@example.com got running?"

The skill runs `collect.sh running` and `enrich.py`, then filters `services.json` on `creator`, `workspaces.json` on `creator_email` and the jobs on their creator.

> bob@example.com has **1 job, 0 services and 2 workspaces** running, all on aws-us-west-2.

## "Which jobs failed since Monday?"

```bash
anyscale job list --v2 --include-all-users --include-archived -s FAILED \
  --status-updated-at-from 2026-12-21T00:00:00Z \
  --no-interactive --max-items 100000 --page-size 50 -o json
```

> 9 jobs failed since 2026-12-21. 6 of them are in data-eng.

If this hits the empty-entrypoint bug, the skill runs `collect.sh all`, whose job list fallback writes `jobs.json`, and filters its `jobs.json` on state `FAILED` and `status_updated_at`.

## "Who has access to the prod cloud?"

```bash
anyscale user list-permissions --output-format json
```

> 12 users have a role on `aws-prod`: 3 owners and 9 collaborators.

## "How much did we spend last month?"

```bash
anyscale aggregated-instance-usage download-csv --start-date 2026-11-01 --end-date 2026-11-30 \
  --directory usage --hide-progress-bar true
```

The skill unzips the CSV into the scratch folder and sums it by cloud and project in Python.

## "Which clusters hold the most nodes?"

```bash
anyscale scheduler top-consumers --max-items 20 -o json
```
