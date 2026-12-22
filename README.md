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

**Claude Code (personal):** use either option. The repo is internal, so you need to be signed in to GitHub as a member of the anyscale org.

Option 1, the GitHub CLI over HTTPS. This works anywhere `gh auth status` shows you're logged in and needs no SSH setup:

```bash
gh repo clone anyscale/anyscale-org-inspect ~/.claude/skills/anyscale-org-inspect
```

Option 2, git over SSH. This needs an SSH key added to your GitHub account:

```bash
git clone git@github.com:anyscale/anyscale-org-inspect.git ~/.claude/skills/anyscale-org-inspect
```

If SSH fails with `Host key verification failed.`, your machine doesn't trust github.com yet. Run `ssh -T git@github.com` once, check the fingerprint against [GitHub's published keys](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) and accept it, or use option 1.

To update later, run `git -C ~/.claude/skills/anyscale-org-inspect pull`.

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

Under the hood the skill runs three bundled scripts, so the steps are the same every time:

```bash
bash scripts/collect.sh running        # or: all  -> prints OUT=<folder>
python3 scripts/enrich.py <OUT>          # clouds for jobs and services, job creators
python3 scripts/summarize.py <OUT>       # counts, running table, needs attention
```

You can run them yourself without Claude. They need only the `anyscale` CLI and a login.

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
| A job with an empty entrypoint anywhere in the org | `anyscale job list` and `anyscale.job.list()` fail for the whole org with `'entrypoint' cannot be empty.` | `collect.sh` detects it and runs [`scripts/jobs_fallback.py`](scripts/jobs_fallback.py), which reads the same list API without the SDK's model check, writes `jobs.json` with the cloud and creator filled in, and reports how many jobs have an empty entrypoint. |
| One service or schedule referring to a deleted image or compute config | `service list` or `schedule list` fails for every state with `Failed to get image URI for ID ...` or `Failed to get compute config for ID ...` | Not worked around yet. `collect.sh` shows the CLI's own error, so the report can name the broken ID under Gaps. Running-only lists often still work. |
| zsh doesn't split unquoted variables | `Error: No such option: --no-interactive --max-items ...` | The scripts run under `#!/usr/bin/env bash` whatever the user's shell is. |
| The skill loader replaces positional variables (dollar sign plus a digit) in `SKILL.md` with the skill's arguments | With `/anyscale-org-inspect pdf report`, every output file was named `report` | All shell code lives in `scripts/`, where the loader never substitutes anything. `SKILL.md` contains no positional variables. |

## Repository layout

```text
SKILL.md                    workflow, rules, report format, one-off commands (read when the skill triggers)
scripts/
  collect.sh                collect a running or full snapshot into a new folder; prints OUT=<folder>
  jobs_fallback.py          list jobs from the API when `job list` hits the empty-entrypoint bug
  enrich.py                 clouds for jobs and services, job creators, compute configs
  summarize.py              counts, breakdowns, running table, needs attention
references/
  data-model.md             fields in each JSON file, state mappings, CLI list defaults (read on demand)
examples/                   sample sessions with made-up data
```

This follows the usual skill layout. `SKILL.md` stays short and is loaded when the skill triggers. Scripts are run, not read, so they cost no context. `references/` is read only when a question needs it. Install the whole folder: a copy of `SKILL.md` alone won't find its scripts.

## Related skills

- `anyscale-platform-inspect`: inspects one job, service or workspace in depth. This skill offers to hand off anything under "Needs attention".
- `pdf`: turns a report into a PDF (see example 04).

## Contributing

Keep the skill read-only. Put new deterministic steps in `scripts/` rather than inline in `SKILL.md`. Before opening a PR, run `collect.sh running` and `collect.sh all`, then `enrich.py` and `summarize.py`, against an org you can read. Then check that no tokens were saved and that `SKILL.md` has no positional variables:

```bash
grep -n '\$[0-9]' SKILL.md                          # must print nothing
grep -rl 'query_auth_token\|"token"' <OUT>            # must print nothing
```
