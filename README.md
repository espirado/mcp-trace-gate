# mcp-trace-gate

A small, runnable reference implementation of the pattern described in
*["Your MCP Trace Says the Agent Is Healthy. It Isn't."](./blog-post.md)*

Standard distributed tracing tells you whether a tool call succeeded, how
long it took, and whether it errored. It doesn't tell you whether the agent's
downstream reasoning over the result should be trusted. This repo shows a
minimal version of that second layer: cheap calibration scores attached to
each MCP tool-call span, gated through real CEL policies (the same rule
language used by `agentgateway`), with a hard block enforced at the
tool-authorization boundary rather than just logged after the fact.

No API keys, no network calls, no LLM required — every tool result is a
mock, so the whole thing runs offline in under a second. The point is the
architecture, not the model.

## What's here

```
mcp-trace-gate/
├── src/
│   ├── span.py         # ToolCallSpan + CalibrationScores data model
│   ├── calibration.py  # heuristic scoring: completeness, currency, contradiction
│   ├── gate.py          # CEL policy evaluation -> auto_proceed / review / block
│   ├── mock_tools.py    # fake MCP tools (search_claims, check_eligibility)
│   └── agent.py         # agent loop: call tool -> score -> gate -> stop or continue
├── policies/
│   ├── block.cel        # real CEL, evaluated by agentgateway-compatible cel-python
│   └── review.cel
├── tests/                # 24 unit tests, no fixtures beyond stdlib
├── examples/
│   └── trace_output.json # sample output from a full run (generated, see below)
├── .github/workflows/   # CI: lint + tests on Python 3.10-3.13
├── pyproject.toml        # packaging, pytest, and ruff config
└── run_demo.py           # CLI entry point
```

## Run it

Requires **Python 3.10+** (`cel-python>=0.5.0` does not support 3.9). If your
system `python` is older, create a virtualenv with a newer interpreter first,
e.g. `python3.13 -m venv .venv && source .venv/bin/activate`.

```bash
pip install -r requirements.txt   # or: pip install -e ".[dev]"
python run_demo.py            # human-readable summary of 3 scenarios
python run_demo.py --json      # also writes examples/trace_output.json
python -m pytest               # 24 tests covering scoring + gating + agent loop
ruff check .                   # lint (matches CI)
```

## The two views

Every scenario is printed twice, on purpose:

```
=== scenario: contradiction  (trace_id=trace-contradiction) ===
  distributed trace view (what your APM shows):
    search_claims      status=ok  duration= 42.0ms  error=none
    check_eligibility  status=ok  duration= 58.0ms  error=none
  calibration view (what this layer adds):
    [PASS ] search_claims      completeness=1.0   currency=0.933 contradiction=False (+0.15ms)
    [BLOCK] check_eligibility  completeness=1.0   currency=0.929 contradiction=True  (+0.07ms)
    -> trace halted at tool-authorization boundary: check_eligibility
  verdict: trace says HEALTHY  |  calibration says BLOCKED
```

The **distributed trace view** is what you'd see in any APM: `status=ok`,
normal latency, zero errors — and it reads `HEALTHY` for *all three*
scenarios, including the one that's actually broken. The **calibration view**
is the layer this repo adds, and it's the only thing that catches the stale
and contradicting results. The `(+Xms)` figure is the real measured cost of
scoring + gating that span — kept next to the tool's own latency to show the
signal is cheap relative to the call it's watching.

## The three scenarios

| scenario       | trace view | calibration verdict | what happens |
|----------------|------------|---------------------|--------------|
| `clean`        | HEALTHY | CLEAR | both tool calls return complete, fresh, non-conflicting data; `auto_proceed` on both spans |
| `stale`        | HEALTHY | NEEDS REVIEW | first call is missing a requested field and its data has aged past the freshness horizon; `review` flagged, trace still completes |
| `contradiction`| HEALTHY | BLOCKED | second call disagrees with the first on a shared identity field (`claim_status`); `block` halts the trace at the tool-authorization boundary |

The `contradiction` scenario is the one the pattern exists for: nothing here
raised an exception, no latency was abnormal, both tool calls returned
well-formed data. The trace view looks completely healthy. The block only
happens because the calibration layer is explicitly checking whether the two
results agree with each other.

## Policies are real CEL

`policies/block.cel` and `policies/review.cel` are evaluated with
[`cel-python`](https://pypi.org/project/cel-python/), the same rule language
`agentgateway`'s CEL playground uses. That's deliberate — the goal is for the
rule that scores a span and the rule that would gate the underlying tool call
in a real gateway deployment to be the same artifact, so they can't drift out
of sync with each other. Edit the `.cel` files directly to change thresholds;
no code changes needed.

```
# policies/block.cel
contradiction == true || completeness < 0.4

# policies/review.cel
completeness < 0.75 || currency < 0.6
```

## What this is not

This is a pattern demo, not a production system. The scoring functions in
`calibration.py` are intentionally simple (field-presence checks, linear
decay, raw equality) so the repo has zero dependencies beyond `cel-python`
and runs without a model in the loop. A real deployment needs domain-aware
scoring — e.g. entailment-based contradiction detection instead of raw
equality — and that part is genuinely domain-specific work, not something
this repo tries to solve generically.

Similarly: "block enforced at the tool-authorization boundary" describes
where enforcement *can be* physically real in an MCP deployment (the call
either fires or it doesn't). Whether a given production system actually
wires the gate in at that boundary is a deployment decision, not something
this demo claims on anyone's behalf.

## License

MIT. Use it, fork it, adapt the scoring functions to your own domain.
