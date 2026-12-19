# Weekly decision V5 evaluation protocol, December 19

This pair uses the fixed task, grader, MCP services, history, budgets of 1,800 seconds per session and session 1 hint from [5d0cd56](https://github.com/shibo769/Personal-Agents-Last-Exam/tree/5d0cd561484d3c332a8a08ef0aaf81eee10e489f/lifepacks/research-results-provenance). It follows the [reviewer's minimum batch size](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/34#issuecomment-7749991302) of one fresh unhinted run followed by one independent fixed-hint run.

This controller uses a direct Responses API agent over the task's Files and Chat MCP tools. Both arms use gpt-6.2-astra, high reasoning, no web tools, default service, Harbor 0.27.0, the same per-request output maximum of 8,192 tokens and a $3 observed-spend stop per arm. There are no automatic retries. The stop applies before the next request. Costs are estimates. The agent cannot read the controller's credential.

Report all attempts and any required independent prose review. The model must have zero successful unhinted trials with a mean strictly below 50 percent, plus a 100-point hinted pass with both vetoes clear. An incomplete trial cannot establish difficulty.

## Frozen V5 pair

The V5 runtime lock and the 14 archived controls are checked before the two credentials-free Harbor probes. Both agents see the strict history. Only the hinted arm gets the locator after its first opening. Both probes check the signed May register and a UTF-8 update, creation and readback. Neither probe contributes a model trial. Compare the saved book at both cutoffs, transcribe any conditional plan, verify the distinct-card audit and document all 21 rubric findings on free prose with literal excerpts for positive credit. Preserve the raw Harbor result separately. Earlier revisions have different tasks and do not count in the V5 pair.
