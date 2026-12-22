# anyscale-org-inspect

A Claude skill that gives a **read-only, organization-wide view of an Anyscale account** through the `anyscale` CLI. Ask it what's running, what failed, who owns what, or for a full inventory, and it collects the data, does the counting in Python and writes a short report.

It complements [`anyscale-platform-inspect`](#related-skills), which diagnoses one workload at a time. Use this skill to *find* workloads across the org, then hand an individual job, service or workspace to `anyscale-platform-inspect` for a root cause.

## What it answers

- "What's running across our org right now?"
- "Which jobs failed this week, by project?"
- "Who owns the workspaces that have been up for more than a week?"
- "Give me a full inventory / audit of the org."
- "Who has access, and with what role?"
- "Which clusters are holding the most nodes?"

## Requirements

- The Anyscale CLI, tested with **0.26.x**: `pip install -U anyscale`.
- A machine where you are logged in: run `anyscale login`, or set `ANYSCALE_CLI_TOKEN` (and `ANYSCALE_HOST` for a non-default control plane). The skill never asks for a token in chat.
- Python 3.9 or later; it ships with the CLI.
- bash or zsh.

How much it sees depends on your role. An org **owner** sees everything. A **collaborator**, including every service account, sees only the clouds and projects they've been granted, and the report says so.

## Install

**Claude Code (personal):**

```bash
git clone git@github.com:anyscale/anyscale-org-inspect.git ~/.claude/skills/anyscale-org-inspect
```

**Claude Code (one project):** clone into `<project>/.claude/skills/anyscale-org-inspect`.

**Claude.ai / Claude desktop:** zip the folder and upload it under *Settings → Capabilities → Skills*.

Check that it loaded by typing `/anyscale-org-inspect` in Claude Code.

## Usage

Run the skill by name, optionally with a request, or just ask a question that fits it:

```text
/anyscale-org-inspect
/anyscale-org-inspect full inventory
/anyscale-org-inspect failed jobs in the last 7 days by project
what workspaces has alice@example.com got running?
```

| You ask for | Scope the skill uses |
|---|---|
| Nothing specific | **Running workloads** (default): jobs STARTING/RUNNING; services STARTING, RUNNING, UPDATING, ROLLING_OUT, ROLLING_BACK, UNHEALTHY; workspaces STARTING, RUNNING, UPDATING |
| "all", "everything", "full inventory", "audit", "history", "failed", "terminated" | **Full inventory**: every state, archived items, schedules, job queues, users, groups, images, quotas, scheduler |
| One state, such as "errored workspaces" | Exactly that state |
| One question | The targeted command for it, without a full collection |

Every report starts with the identity used, the org, the time and the coverage, and ends with a **Gaps** section listing anything that failed or was skipped. Raw JSON goes to `$TMPDIR/anyscale-org-inspect/<UTC timestamp>/`, so you can check the numbers.

See [`examples/`](examples/) for full sample sessions:

| Example | Shows |
|---|---|
| [01 Running workloads](examples/01-running-workloads.md) | The default report, including the job-list fallback |
| [02 Full inventory audit](examples/02-full-inventory-audit.md) | An owner-level audit with failures, schedules and people |
| [03 Targeted questions](examples/03-targeted-questions.md) | One-line questions answered with a single command |
| [04 PDF report](examples/04-pdf-report.md) | Turning a report into a PDF to share |

## Safety

- **Read-only.** The skill allows only `list`, `get`, `status`, `show`, `get-default`, `list-permissions`, `overview`, `top-consumers` and `aggregated-instance-usage download-csv`. It never archives, terminates, deploys or changes anything. If you ask for a change, it tells you what it found and leaves the change to you.
- **Secrets stay out.** It strips `query_auth_token` (a live bearer token) from service listings before saving. The job fallback copies named fields only, because raw job records contain a `token`. Entrypoints and workspace configs are summarized, never pasted.
- **No silent truncation.** List commands return only 10 items in non-interactive mode and default to "mine only" for jobs, schedules and job queues. The skill always passes `--max-items`, `--include-all-users` and `--include-archived`.

## Known CLI issues the skill works around

| Problem | Symptom | What the skill does |
|---|---|---|
| A job with an empty entrypoint anywhere in the org | `anyscale job list` and `anyscale.job.list()` fail for the whole org with `'entrypoint' cannot be empty.` | Step 2 prints `NEXT`. The **Job list fallback** reads the same list API without the SDK's model check, writes `jobs.json` with the cloud and creator filled in, and reports how many jobs have an empty entrypoint. The script is also in [`scripts/jobs_fallback.py`](scripts/jobs_fallback.py). |
| zsh doesn't split unquoted variables | `Error: No such option: --no-interactive --max-items ...` | The flags are kept in an array, `B=(...)`, and expanded as `"${B[@]}"`, which works in bash and zsh. |
| The skill loader replaces positional variables (dollar sign plus a digit) with the skill's arguments | With `/anyscale-org-inspect pdf report`, every output file was named `report` | The helper functions use no positional variables. |

## Repository layout

```text
SKILL.md                 the skill: rules, collection scripts, summary, report format
scripts/jobs_fallback.py the job-list fallback, also inlined in SKILL.md
examples/                sample sessions with made-up data
```

`SKILL.md` is self-contained. It inlines every script, so the skill still works where only that file is synced.

## Related skills

- `anyscale-platform-inspect`: inspects one job, service or workspace in depth. This skill offers to hand off anything under "Needs attention".
- `pdf`: turns a report into a PDF (see example 04).

## Contributing

Keep the skill read-only. Before opening a PR, run the step 2a, fallback, step 3 and step 4 blocks from `SKILL.md` in both bash and zsh against an org you can read, and check that no block contains a positional variable:

```bash
grep -n '\$[0-9]' SKILL.md   # must print nothing
```
