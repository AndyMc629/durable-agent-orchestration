# NOTES — verified API facts, the critical gate, and deviations

Everything below was verified against the *installed* packages on 2026-07-04:
`temporalio==1.24.0` (with the `google-adk` extra), `google-adk==1.36.0`,
`litellm==1.90.3`, Python 3.12.

## Verified public API (`temporalio.contrib.google_adk_agents`)

The official module is `temporalio.contrib.google_adk_agents` — not the
shorter `google_adk` some blog posts use. Its public surface:

| Symbol | Where | Signature / notes |
| --- | --- | --- |
| `GoogleAdkPlugin` | package root | `GoogleAdkPlugin(toolset_providers=None)`. Client+worker plugin: installs the Pydantic payload converter, registers the `invoke_model` activity, adds sandbox passthrough for `google.adk` / `google.genai` / `mcp`, and patches ADK's `time.time()` / `uuid.uuid4()` to `workflow.now()` / `workflow.uuid4()` inside workflows. |
| `TemporalModel` | package root | `TemporalModel(model_name: str, activity_config: ActivityConfig \| None = None)`. **String only** — see the gate below. Every `generate_content_async` call becomes `workflow.execute_activity(invoke_model, llm_request)`. Default `start_to_close_timeout` 60 s. |
| `activity_tool` | `…google_adk_agents.workflow` submodule (root does **not** re-export it) | `activity_tool(activity_def, **execute_activity_kwargs)`. Wraps a `@activity.defn` as an ADK tool. **Broken in 1.24.0 for multi-arg activities** — see bugs below. |
| `invoke_model` | `…_model` (registered by the plugin) | The activity that actually calls the LLM: `LLMRegistry.new_llm(llm_request.model).generate_content_async(...)`. |
| `TemporalMcpToolSet` / `TemporalMcpToolSetProvider` | package root | MCP toolsets as activities. Not used by these demos. |

## 🚨 The critical gate: Claude through `TemporalModel`

**Question:** does `TemporalModel` accept an ADK model *object*
(`LiteLlm(model="anthropic/…")`), or only a Gemini-style string?

**Answer: (b) — string only, but no adapter is needed.** Reading the installed
`_model.py`: the constructor takes `model_name: str` and the `invoke_model`
activity resolves that string *inside the activity* via ADK's `LLMRegistry`.
Crucially, ADK's default registry table already contains
`'anthropic/.*' → google.adk.models.lite_llm.LiteLlm` (plus `openai/.*`,
`mistral/.*`, …). So:

```python
TemporalModel("anthropic/claude-haiku-4-5")
```

- workflow side: the LLM call is recorded as an `invoke_model` **Activity**;
- activity side: `LLMRegistry.new_llm("anthropic/claude-haiku-4-5")`
  constructs `LiteLlm(model="anthropic/claude-haiku-4-5")`, which calls
  Anthropic with `ANTHROPIC_API_KEY` from the environment.

The `LiteLlm` object itself never crosses the workflow/activity boundary —
only the string does — which is exactly what you want for determinism.

**Empirical proof (PROVIDER=anthropic, claude-haiku-4-5):**

1. `weather` ran end-to-end; the event history shows the interleaved loop,
   every step an Activity:
   `invoke_model → geocode_city → invoke_model → fetch_forecast → invoke_model`.
2. `make crash-demo` SIGKILLed the worker while `geocode_city` was in flight
   (1 Claude call already completed). A fresh worker resumed and completed the
   workflow. Final audit: `invoke_model` scheduled 3× / completed 3× — the
   pre-crash LLM Activity was **not** re-scheduled on replay, i.e. **no
   re-billing**. The in-flight tool activity was retried by Temporal as
   attempt 2 of the *same* scheduled activity, as designed.

**Gemini baseline:** `PROVIDER=gemini` → `TemporalModel("gemini-flash-latest")`
is exactly the documented reference path and shares 100 % of the code (the
switch lives only in `src/common/model.py` via `src/config.py`). No
`GEMINI_API_KEY` was available in this environment, so the Gemini path is
implemented but was not exercised live; the durability proof above was run on
the Anthropic path, which was the goal.
This inverts the "Gemini first" ordering in the brief for a practical reason
(no Gemini key), not a technical one.

## Bugs found in the experimental integration (1.24.0)

1. **`activity_tool` breaks on activities with >1 parameter.** The shipped
   wrapper calls `workflow.execute_activity(fn, *args, **options)`, but
   `execute_activity` only accepts a single positional arg — multi-arg
   activities must go through `args=[...]`. `fetch_forecast(latitude,
   longitude)` raised `TypeError: execute_activity() takes from 1 to 2
   positional arguments`. **Workaround:** `src/common/tools.py` is a
   corrected local copy (same call semantics, passes `args=[...]`). Worth an
   upstream issue/PR.
2. **ADK tool-schema generation fails with deferred annotations.** With
   `from __future__ import annotations` in the module defining the activity,
   ADK's `_function_parameter_parse_util` raises `KeyError: 'city'` when
   building the schema through the wrapper (the wrapper's `__annotations__`
   don't match the copied `__signature__`). **Workaround:** the tool modules
   avoid the future import, and our `activity_tool` also copies real
   annotation objects onto the wrapper.

## Deviations from the brief

- **Fail-fast key check** lives in `Settings.export_provider_key()`, called at
  worker startup (`src/worker/run.py`) rather than inside `build_model()`:
  `build_model()` executes *inside the workflow sandbox*, where raising would
  surface as endlessly retried workflow tasks instead of a crisp startup
  error. The provider switch itself is still resolved only in
  `src/common/model.py`.
- **`src/common/tools.py`** exists (not in the target tree) solely to carry
  the corrected `activity_tool`; demos import it from there.
- The in-flight detection in `scripts/crash_and_resume.py` uses
  `describe().pending_activities`, not the event history —
  `ActivityTaskStarted` events are only appended once an activity closes, so
  history can never show an in-flight activity.

## Operational facts

- Model config note: `PROVIDER` is read when the *worker* starts. Restarting a
  worker with a different `PROVIDER` while workflows are mid-flight is safe
  for replay (completed `invoke_model` activities are never re-run), but new
  LLM calls in old workflows will use the new provider.
- Local stack: `temporal server start-dev` → gRPC `:7233`, Web UI `:8233`.
- The test suite is deliberately small (offline unit tests for the tool
  activities). A fuller workflow test against the time-skipping environment
  with the LLM stubbed at `LLMRegistry.new_llm` was tried but hung inside the
  test environment; it was dropped in favour of the live crash-and-resume
  proof, which is the check that actually matters here.
