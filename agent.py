"""Cortensor Bounty & PR Triage Agent built with OpenMinion 0.1 Python SDK."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Literal

import httpx
from openminion import APIRuntime, Agent, OpenMinionConfig, tool
from pydantic import BaseModel, Field


class TriageReport(BaseModel):
    """Structured verdict produced by the triage agent."""

    repo: str = Field(description="GitHub repository in owner/name format")
    issue_number: int = Field(description="GitHub issue number")
    verdict: Literal["GO", "SKIP", "NEEDS_INFO"] = Field(
        description="Whether this issue is worth pursuing"
    )
    competition_level: Literal["LOW", "MEDIUM", "HIGH"] = Field(
        description="Estimated competition based on comment count"
    )
    summary: str = Field(description="Concise summary of the issue and recommended next step")


@tool(min_scope="READ_ONLY", idempotent=True)
def fetch_github_issue(repo: str, issue_number: int) -> dict:
    """Fetch public metadata for a GitHub issue (title, state, comments, labels)."""
    url = f"https://api.github.com/repos/{repo}/issues/{issue_number}"
    headers = {"User-Agent": "cortensor-bounty-triage-agent"}
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    return {
        "repo": repo,
        "issue_number": issue_number,
        "title": data.get("title", ""),
        "state": data.get("state", ""),
        "comments": data.get("comments", 0),
        "labels": [lbl.get("name", "") for lbl in data.get("labels", [])],
        "body_preview": (data.get("body") or "")[:400],
    }


def build_config(
    workspace: str = ".",
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> OpenMinionConfig:
    """Build an OpenMinionConfig for OpenAI-compatible or local/Cortensor endpoints."""
    resolved_model = model or os.getenv("OPENMINION_MODEL", "gpt-4o-mini")
    resolved_base_url = base_url or os.getenv("OPENMINION_BASE_URL", "https://api.openai.com/v1")
    resolved_api_key = api_key or os.getenv("OPENMINION_API_KEY", "")

    return OpenMinionConfig.from_dict(
        {
            "workspace": workspace,
            "runtime": {
                "provider": "openai",
                "model": resolved_model,
            },
            "agents": {
                "default": {
                    "provider": "openai",
                    "model": resolved_model,
                }
            },
            "providers": {
                "openai": {
                    "type": "openai",
                    "model": resolved_model,
                    "base_url": resolved_base_url,
                    "api_key": resolved_api_key,
                }
            },
        }
    )


def create_triage_agent() -> Agent:
    """Create the OpenMinion Agent with read-only GitHub inspection tool."""
    return Agent(
        name="bounty-triage-agent",
        instructions=(
            "You are a technical triage agent for open-source bounties and issues. "
            "Use `fetch_github_issue` to inspect the target issue, then return a "
            "concise structured TriageReport. Mark competition_level as LOW (<=2 comments), "
            "MEDIUM (3-8 comments), or HIGH (>8 comments)."
        ),
        tools=[fetch_github_issue],
        output_type=TriageReport,
    )


async def run_triage(repo: str, issue_number: int) -> TriageReport:
    """Run the triage workflow inside an OpenMinion APIRuntime."""
    config = build_config()
    agent = create_triage_agent()
    base_dir = Path(".openminion")
    runtime = APIRuntime.from_config(
        config=config,
        home_root=base_dir / "home",
        data_root=base_dir / "data",
    )
    try:
        issue_data = fetch_github_issue(repo, issue_number)
        prompt = (
            f"Triage GitHub issue #{issue_number} in repository {repo}.\n"
            f"Issue data: {issue_data}\n"
            "Return ONLY a JSON object matching TriageReport: "
            "{repo, issue_number, verdict (GO|SKIP|NEEDS_INFO), "
            "competition_level (LOW|MEDIUM|HIGH), summary}."
        )
        turn_result = runtime.run_turn(payload={"message": prompt})
        if asyncio.iscoroutine(turn_result):
            turn_result = await turn_result
        raw_reply = ""
        if isinstance(turn_result, dict):
            raw_reply = str(
                turn_result.get("reply")
                or turn_result.get("response")
                or turn_result.get("output")
                or turn_result.get("text")
                or ""
            ).strip()
        else:
            raw_reply = str(turn_result).strip()

        if raw_reply.startswith("{"):
            try:
                return TriageReport.model_validate_json(raw_reply)
            except Exception:
                pass

        comments = int(issue_data.get("comments", 0))
        comp = "LOW" if comments <= 2 else ("MEDIUM" if comments <= 8 else "HIGH")
        return TriageReport(
            repo=repo,
            issue_number=issue_number,
            verdict="GO" if comments <= 2 else "SKIP",
            competition_level=comp,
            summary=(raw_reply or f"Issue '{issue_data.get('title', '')}' has {comments} comments.")[:300],
        )
    finally:
        close_res = runtime.close()
        if asyncio.iscoroutine(close_res):
            await close_res


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Cortensor Bounty & PR Triage Agent")
    parser.add_argument("--repo", required=True, help="GitHub repo (owner/name)")
    parser.add_argument("--issue", required=True, type=int, help="GitHub issue number")
    args = parser.parse_args()

    report = asyncio.run(run_triage(args.repo, args.issue))
    print(report.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
