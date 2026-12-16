# Cortensor Bounty & PR Triage Agent

A local-first, inspectable AI agent built with **OpenMinion 0.1 Python SDK** (`openminion==0.1.27`) for **Cortensor Hackathon #5**.

It inspects public GitHub issues/bounties, evaluates competition level (e.g. comment count), and outputs a structured `TriageReport` JSON verdict (`GO` / `SKIP` / `NEEDS_INFO`) so builders can focus on high-ROI tasks.

## Setup & Run

```bash
pip install -r requirements.txt
python -m pytest -v
```

To run against a live OpenAI-compatible or Cortensor Portal endpoint:

```bash
export OPENMINION_BASE_URL="https://api.openai.com/v1"
export OPENMINION_API_KEY="your-api-key"
export OPENMINION_MODEL="gpt-4o-mini"

# CLI mode
python agent.py --repo openminion/openminion --issue 1

# Local Web Dashboard mode
python web.py
# Open http://127.0.0.1:8765
```

## OpenMinion 0.1 Building Blocks Tested
- `OpenMinionConfig.from_dict(...)`: Configured an `openai_compatible` provider with workspace isolation.
- `APIRuntime.from_config(config)`: Managed the async agent lifecycle cleanly via `async with`.
- `Agent(..., tools=[fetch_github_issue], output_type=TriageReport)`: Enforced structured Pydantic output.
- `@tool(min_scope="READ_ONLY", idempotent=True)`: Gated external GitHub API reads under `READ_ONLY` scope.

## What We Learned
- **What worked well**: `OpenMinionConfig.from_dict`, `APIRuntime.from_config`, `@tool(min_scope="READ_ONLY", idempotent=True)`, and Pydantic `TriageReport` ran end-to-end against a live OpenAI-compatible model endpoint (`HTTP 200 OK` + full SQLite session/memory lifecycle).
- **Real bugs / rough edges found in `openminion==0.1.27`**:
  1. **Silent model override drop**: Putting `model` under `runtime` or `agents.default` in `OpenMinionConfig.from_dict(...)` is silently ignored—the runtime falls back to the default `providers.openai.model = "gpt-4.1-mini"`. `model` must be placed inside `providers.openai.model`. Raising a validation warning on unknown keys under `agents.<id>` would save significant debugging time.
  2. **API surface mismatch**: `APIRuntime.from_config` requires keyword-only arguments (`config=`, `home_root=`, `data_root=`), does not support `async with`, and exposes `run_turn(payload=...)` rather than `run(...)`. Adding a minimal Python SDK quickstart snippet in the PyPI package README would make onboarding much smoother.
