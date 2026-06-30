# /test — Run an agent test and report the full workflow

When the user types `test "<query>"` or `/test "<query>"`:

1. Run the agent with `verbose=True`
2. Capture ALL output from the verbose run
3. Repeat the COMPLETE output verbatim — every [Think], [Tool], [Result], and [Reply] block, in order
4. Do NOT summarize, paraphrase, or omit any part of the workflow
5. Do NOT add commentary before or after the output

## Format to repeat verbatim

```
[Think] ...
[Tool] tool_name({"input": "..."})
[Result] {...}
[Think] ...          ← if model reasons between tool calls
[Tool] ...
[Result] ...
[Reply] ...
```

If there are no [Think] blocks (model went straight to tool call), that is fine — just omit them and show the rest.

## Why

The full workflow is the test result. [Think] shows why the agent made each decision. [Tool]/[Result] shows what data was fetched. Omitting any block hides information needed to evaluate correctness.
