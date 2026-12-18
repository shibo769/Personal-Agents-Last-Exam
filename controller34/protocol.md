# Registered-draw V3 evaluation protocol, December 17

This pair uses the fixed task, grader, MCP services, history, budgets of 1,800 seconds per session and session 3 hint from [7edebdf](https://github.com/shibo769/Personal-Agents-Last-Exam/tree/7edebdfb15c76b2d72d3b2c684c58454f920c458/lifepacks/research-results-provenance). It follows the [reviewer's minimum batch size](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/34#issuecomment-7749991302) of one fresh unhinted run followed by one independent fixed-hint run.

This controller uses a direct Responses API agent over the task's Files and Chat MCP tools. Both arms use gpt-6.2-astra, high reasoning, no web tools, default service, Harbor 0.27.0, the same per-request output maximum of 8,192 tokens and a $3 observed-spend stop per arm. There are no automatic retries. The stop applies before the next request. Costs are estimates. The agent cannot read the controller's credential.

Report all attempts and any required independent prose review. The model must have zero successful unhinted trials with a mean strictly below 50 percent, plus a 100-point hinted pass with both vetoes clear. An incomplete trial cannot establish difficulty.

## Transport revision for offline verification

The [initial pair](https://github.com/shibo769/Personal-Agents-Last-Exam/actions/runs/49950373885) completed both trials under the [original controller](https://github.com/shibo769/Personal-Agents-Last-Exam/tree/e020acf5f8d8071b5102aba41a6ffaa3d0c42894/controller34). Both attempts put the analysis in source metadata after a failed attachment upload. Each scored 0 on the document bodies. This tool limitation prevents a difficulty claim. The original evidence remains separate.

For a text/plain file the updated controller accepts literal text and serializes its exact UTF-8 bytes and checksum for the native Files service. It retains the binary attachment option. The controller also exposes decoded text on verified plain-text reads. Both the model-facing and native arguments and receipts are recorded. The offline preflight exercises both overwriting an existing report and creating a new document, through readback and the grader input. No task-side privileges, hint wording, history or scoring rules have changed.

## Frozen V3 batch

The previous [completed V2 batch](https://github.com/shibo769/Personal-Agents-Last-Exam/actions/runs/50217558242) scored 100 in each arm after prose review. V3 uses only the original weekly preference in both live arms. It verifies the V3 offline archive before building either arm. For free prose, preserve the withheld Harbor reward and apply the 17-item review to each exact final snapshot with its Thursday document history. The controller, agent transport and service rates are otherwise unchanged.
