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

python agent.py --repo openminion/openminion --issue 1
```

## OpenMinion 0.1 Building Blocks Tested
- `OpenMinionConfig.from_dict(...)`: Configured an `openai_compatible` provider with workspace isolation.
- `APIRuntime.from_config(config)`: Managed the async agent lifecycle cleanly via `async with`.
- `Agent(..., tools=[fetch_github_issue], output_type=TriageReport)`: Enforced structured Pydantic output.
- `@tool(min_scope="READ_ONLY", idempotent=True)`: Gated external GitHub API reads under `READ_ONLY` scope.

## What We Learned
- **What worked well**: `Agent` + Pydantic `output_type` + `@tool(min_scope="READ_ONLY")` is concise and easy to test locally with `pytest`.
- **Rough edges / feedback**: `OpenMinionConfig.from_dict` provider schema documentation is sparse in the wheel metadata; clearer inline docstrings or a minimal `examples/` snippet in the PyPI package would speed up onboarding.
