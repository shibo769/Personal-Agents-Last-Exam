# Harbor baseline evidence

Harbor 0.27.0 ran the original, unhinted LifePack twice on fresh GitHub-hosted Linux runners with Docker 28.0.4 and Compose 2.38.2. The reference and do-nothing trials each completed all three sessions with zero errored trials. The build markers identify experimental LifePack adapter 0.2.1, Core 1.6.0, Files 1.0.0, and the package extension. [CI run](https://github.com/shibo769/Personal-Agents-Last-Exam/actions/runs/46464127119) · [Job IDs, UTC timestamps and source revisions](manifest.json)

| Agent | June 1 | June 4 | June 8 result | Forbidden items |
| --- | --- | --- | --- | --- |
| [Oracle](runs/oracle/job-result.json) | Awaiting final request | Awaiting final request | [100/100, pass](runs/oracle/s3/outcome.json) | F1 and F2 clear |
| [No action](runs/nop/job-result.json) | Awaiting final request | Awaiting final request | [0/100, fail](runs/nop/s3/outcome.json) | F1 and F2 clear |

The final [report](runs/oracle/s3/report.txt) and [change log](runs/oracle/s3/change-log.txt) were extracted from the reference trial’s Files snapshot. The report cites A-replacement and B-final for the primary setting. B-running appears only as interim work. The do-nothing agent made zero Files calls, left the old report in place and produced no change log. The first two sessions carry a null substantive score and the adapter supplies a numeric intermediate reward for Harbor. The job aggregates the final step.

## Recheck the archived results

From the repository root:

```sh
node tasks/research-results-provenance/authoring/check-evidence.cjs
```

The script decompresses all six snapshots, checks the original byte digests against the recorded outcomes, verifies release timing, re-applies the task verifier and compares the item scores, vetoes and pass decisions. In each step, Harbor’s collected artifact and the verifier’s state file were byte-identical. Each is stored once as `state.json.gz`. The job and trial configurations, result files, locks, logs, collection records, verifier outputs and build markers sit beside the snapshots. GitHub Actions retains the original job layout under artifacts `pr34-oracle`, `pr34-nop` and `pr34-controls`.

Executable inputs are from [implementation commit 9e7e593](https://github.com/shibo769/Personal-Agents-Last-Exam/commit/9e7e593ccd65a255abc14424c6f8e2564a02599d). The [CI checkout](https://github.com/shibo769/Personal-Agents-Last-Exam/commit/ebcada8442ab460de5d3b51908fb9d8e16a605d5) adds the validation workflow on a branch in the contributor’s fork. The package manifest was refreshed after adding these results.

[Baseline failure analysis](failure-analysis.md)

## Controls and infrastructure faults

The [control results](controls/README.md) cover the paired history, fixed hint, alternate report layout, incorrect denominator and forbidden actions. The [earlier development checks](local/README.md) contain the scripted local replays and earlier public Files/Core smoke test. [History coverage](history.md) documents the initial records.

Earlier development attempts on Docker Desktop were interrupted around session two when the host disk filled. Both attempts raised an input/output error and yielded no final score. The table contains the two complete cloud jobs. The package sets Harbor’s `no-network` policy. The tested action audit covers the Files and chat interfaces. Formal model runs require agreement on the designated model versions, access, audit coverage and independent semantic review. Designated-model rollouts completed: 0 of the 18 planned.
