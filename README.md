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
- `OpenMinionConfig.from_dict(...)`: Configured an `openai` provider with workspace isolation and custom OpenAI-compatible/Cortensor endpoints.
- `APIRuntime.from_config(config=..., home_root=..., data_root=...)` + `runtime.run_turn(payload=...)`: Managed the agent turn lifecycle with explicit `runtime.close()`.
- `Agent(..., tools=[fetch_github_issue], output_type=TriageReport)`: Defined structured Pydantic output contracts.
- `@tool(min_scope="READ_ONLY", idempotent=True)`: Gated external GitHub API reads under `READ_ONLY` scope.

## What We Learned (Reproducible SDK Findings)
- **What worked well**: `OpenMinionConfig.from_dict`, `APIRuntime.from_config`, `@tool(min_scope="READ_ONLY", idempotent=True)`, SQLite session/memory migrations, and Pydantic `TriageReport` ran end-to-end against live OpenAI-compatible model endpoints (`HTTP 200 OK`).
- **Finding #1 — Silent Model Override Drop (`repro_sdk_finding.py`)**:
  - **Reproduce**: Run `python repro_sdk_finding.py`.
  - **Expected**: Setting `model` under `agents.default` in `OpenMinionConfig.from_dict(...)` overrides the active model.
  - **Observed**: It is silently ignored and falls back to `providers.openai.model = "gpt-4.1-mini"`.
  - **Workaround**: Place `model` directly under `providers.openai.model`.
  - **Suggested improvement**: Emit a `ConfigValidationError` or warning on unrecognized keys under `agents.<id>`.
- **Finding #2 — SDK Ergonomics & Onboarding Documentation Gap**:
  - **Observed**: `APIRuntime.from_config` requires keyword-only arguments (`config=`, `home_root=`, `data_root=`), does not implement `async with`, and exposes `run_turn(payload=...)` rather than `run(...)`, while minimal Python SDK examples are absent from the PyPI wheel metadata.
  - **Suggested improvement**: Add a 15-line Python SDK quickstart snippet in the PyPI README and optionally support `async with APIRuntime.from_config(...)`.
