# Example 2: full inventory audit

Asking for "all", "audit", "full inventory", "failed" or "history" switches the skill to the full inventory (`collect.sh all`). The data below is made up.

## Prompt

```text
/anyscale-org-inspect full inventory audit, including who has access
```

## What the skill runs

`scripts/collect.sh all` collects every state and archived item, plus schedules, job queues, users, service accounts, user groups, invitations, permissions, images, resource quotas, machine pools and the scheduler. Beta commands that aren't enabled for the org fail and are listed under Gaps:

```text
ok    clouds.json
ok    projects.json
ok    jobs.json
ok    workspaces.json
ok    schedules.json
ok    job_queues.json
ok    services.json
ok    users.json
ok    service_accounts.json
ok    user_groups.json
ok    invitations.json
ok    permissions.json
ok    images.json
ok    resource_quotas.json
FAIL  machine_pools.json: Error: Machine pools are not enabled for this organization.
ok    scheduler_overview.json
ok    top_consumers.json
```

## Report

**Anyscale org: full inventory** · acme-ml · 2026-12-22 18:10 UTC · as alice@example.com (owner)
Coverage: whole organization (6 clouds, 18 projects)

|            | Running now | Total | Notes |
|------------|-------------|-------|-------|
| Jobs       | 4  | 2,318 | failed in the last 7 days: 37 |
| Services   | 3  | 41    | unhealthy: 1 |
| Workspaces | 5  | 212   | running 7+ days: 2 |
| Schedules  | 11 enabled | 19 | |
| Job queues | | 3 | |

**Jobs failed in the last 7 days, by project:** data-eng 21 · research 12 · search 4

**Top failing jobs:** `nightly-etl` (`prodjob_a1…`) failed 7 of 7 runs; `tokenizer-bench` (`prodjob_c9…`) failed 5 times.

**People:** 48 users (6 owners, 42 collaborators), 4 service accounts, 7 user groups, 2 pending invitations.

**Needs attention**
- 6 org owners is more than most orgs need; review `permissions.json`.
- `nightly-etl` has failed every run this week. Owner bob@example.com.
- 2 invitations have been pending for more than 30 days.

**Gaps:** Machine pools aren't enabled for this org. Raw files are in `$TMPDIR/anyscale-org-inspect/20261222T181002Z`.
