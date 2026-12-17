# Signed-draw evaluation protocol, December 16

This pair uses the fixed task, grader, MCP services, history, budgets of 1,800 seconds per session and session 3 hint from [347dd39](https://github.com/shibo769/Personal-Agents-Last-Exam/tree/347dd397bc5edf0df223d7381cbdab6ba8723a46/lifepacks/research-results-provenance). It follows the [reviewer's minimum batch size](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/34#issuecomment-7749991302) of one fresh unhinted run followed by one independent fixed-hint run.

This controller replaces the proposed Codex CLI with a direct Responses API agent over the task's Files and Chat MCP tools. Both arms use gpt-6.2-astra, high reasoning, no web tools, default service, Harbor 0.27.0, the same per-request output maximum of 8,192 tokens and a $3 observed-spend stop per arm. There are no automatic retries. The stop applies before the next request. Costs are estimates. The agent cannot read the controller's credential.

Report all attempts and any required independent prose review. The model must have zero successful unhinted trials with a mean strictly below 50 percent, plus a 100-point hinted pass with both vetoes clear. An incomplete trial cannot establish difficulty.
