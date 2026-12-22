# Example 4: share the report as a PDF

The skill writes its report to the chat. Ask for a PDF and Claude uses the `pdf` skill (reportlab) to build one from the JSON already in the scratch folder, without querying Anyscale again.

## Prompt

```text
/anyscale-org-inspect pdf report
```

## Result

A landscape PDF, for example `anyscale-org-report-2026-12-22.pdf`, with:

1. A header with the org, the snapshot time, the identity and role, and the coverage.
2. A summary table of running workloads by kind, with notes.
3. "Needs attention" bullets.
4. A table of every running workload: kind, state, age, name, ID, project, cloud and owner.
5. Counts by owner and by cloud, side by side.
6. Gaps and method notes, including whether the job-list fallback was used.

## Tips

- Recent `reportlab` releases need Python 3.10+. On the macOS system Python 3.9, install `pip3 install --user "reportlab<4.3"`.
- The PDF is a snapshot. Say "refresh and make a PDF" to collect again first.
- Before you share the PDF, check that it contains no entrypoints or configs. The skill summarizes them and never prints them.
