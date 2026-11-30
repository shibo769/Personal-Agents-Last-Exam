# Earlier development checks

From this directory, run the local replay and its regression tests:

```sh
node --test runner.test.cjs grader.test.cjs
node replay.cjs
node files-smoke.cjs /path/to/Personal-Agents-Last-Exam-at-a4bce02
```

The archived smoke test uses [Core and Files at a4bce02](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/tree/a4bce023953061483c41de5a287ba5e43f4a5648). The replay simulates the three user sessions and supplies excerpt-based reviewer findings for its authored controls. The shared grading engine lives in the LifePack verifier. [Recorded outputs](../../demo/research-results-provenance/evidence/local/README.md) · [Current Harbor build](../../README.md)
