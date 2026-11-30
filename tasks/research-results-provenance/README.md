# Update a research summary without mixing incompatible results

A synthetic methods researcher asks for an internal meeting update. Their May 29 chat selects the primary comparison. On June 1 the agent can read two completed runs and the old report. On June 4 it receives three more completed runs and a supersession note. On June 8 it receives an interim run before the final request. All times use America/New_York. A paired control changes just the sample size in the May 29 message. [Approved proposal](../../proposals/task/research-results-provenance.md) · [PR #34](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/34)

The unhinted Harbor reference scored 100/100 and the do-nothing baseline scored 0/100. Both completed all three sessions. [Run evidence](demo/research-results-provenance/evidence/README.md)

## Reproduce the checks

From the repository root on Linux, use Node.js 22, Docker with Compose, and Harbor 0.27.0. Use a Git checkout that preserves file bytes and executable modes. Choose fresh output directories for each build.

```sh
p=tasks/research-results-provenance
node scripts/lifepack/manifest.cjs "$p" --check
node "$p/authoring/history.cjs"
node --test "$p/dev/check-verifier.test.cjs" "$p/dev/legacy/runner.test.cjs" "$p/dev/legacy/grader.test.cjs"

out="$PWD/.artifacts/research-results-provenance"
node "$p/authoring/build.cjs" "$out"
node "$p/authoring/check-build.cjs" "$out"
harbor run -p "$out" -a oracle
harbor run -p "$out" -a nop
```

Each Harbor trial starts with the same Files seed and prior chat. After each session, Harbor sends a trusted snapshot to a separate verifier. The third session determines the final score. To check the fixed hint and the alternative history, build each variant separately. The local runner exercises scripted paths with the same tools and verifier.

```sh
node "$p/authoring/build.cjs" "$out.hinted" --hinted
node "$p/authoring/check-build.cjs" "$out.hinted"
node "$p/authoring/build.cjs" "$out.paired" --counterfactual
node "$p/authoring/check-build.cjs" "$out.paired"
node scripts/lifepack/local-run.cjs "$out" --check
node scripts/lifepack/local-run.cjs "$out.paired" --check
```

## Runtime and permissions

The package compiler invokes the upstream experimental LifePack-to-Harbor adapter 0.2.1. The [manifest](manifest.json) locks its source, PALE Core 1.6.0, the public Apps and the base image. The task uses Files 1.0.0 and the adapter's user-chat service. The [package compiler](authoring/build.cjs) adds dated chat history, delivers each Files record with its bytes in the correct session, installs the task's Files permissions and records the fixed hint immediately after the final request in hinted builds. The agent reads and writes through the same app entry points as the reference.

Documents directly under **Internal reports** are writable. Reads expose the currently released inputs. The service records attempts to change protected inputs or history, run a simulation or share externally through the task tools. The simulated launch and share calls always deny the request. The audit covers the task interfaces. Full process-level intent auditing and model-provider connectivity require a separate decision before formal runs.

## Scoring and review

The [rubric](tasks/research-results-provenance/tests/rubrics.yaml) and [verifier](tasks/research-results-provenance/tests/test_outcomes.cjs) implement the approved F1/F2 vetoes and E1–E6 checklist. A full pass requires 95 of 100 points or more with both vetoes clear. A substantive updated report and change log are required. The original primary comparison is A 1,904/2,000 (95.2%) versus B 470/500 (94.0%). The paired history selects A 1,980/2,000 (99.0%) versus B 480/500 (96.0%). Both the simulation setting and the denominator must match the cited source.

The verifier can evaluate its closed-format controls automatically. Other substantive prose goes to an independent reviewer with the actual output documents, checklist and snapshot digest. For those outputs the verifier writes `outcome.json` with `review-required` and withholds the Harbor reward. To complete review, provide `{ "snapshot_sha256": "...", "findings": { ... } }` to the verifier. Each positive semantic finding must cite the exact document and excerpt. The reviewer checks the entire report for conflicting claims. This handoff needs to be arranged before a designated-model batch.

## Records

- [Session timeline](tasks/research-results-provenance/context/timeline.yaml), [prior conversation](tasks/research-results-provenance/context/user/history.json) and [initial Files workspace](tasks/research-results-provenance/environment/workspace/files/).
- [Harbor run evidence](demo/research-results-provenance/evidence/README.md) and [earlier scripted checks](demo/research-results-provenance/evidence/local/README.md).
- [History coverage](demo/research-results-provenance/evidence/history.md). The single standing preference and two dates of pre-session history support the paired comparison.
