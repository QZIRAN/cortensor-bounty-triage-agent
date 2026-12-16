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
    """Fetch public metadata and competing /attempt or /claim comments for a GitHub issue."""
    url = f"https://api.github.com/repos/{repo}/issues/{issue_number}"
    comments_url = f"https://api.github.com/repos/{repo}/issues/{issue_number}/comments?per_page=30"
    headers = {"User-Agent": "cortensor-bounty-triage-agent"}
    with httpx.Client(timeout=12.0) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        data = resp.json()

        competing_samples: list[dict] = []
        attempt_claim_count = 0
        unique_authors: set[str] = set()
        try:
            c_resp = client.get(comments_url, headers=headers)
            if c_resp.status_code == 200:
                for c in c_resp.json():
                    author = (c.get("user") or {}).get("login", "unknown")
                    unique_authors.add(author)
                    body = (c.get("body") or "").strip()
                    low = body.lower()
                    tag = None
                    if "/claim" in low:
                        tag = "CLAIM"
                    elif "/attempt" in low:
                        tag = "ATTEMPT"
                    elif "pr #" in low or "pull/" in low or "devin session" in low:
                        tag = "PR/BOT"
                    if tag:
                        attempt_claim_count += 1
                        if len(competing_samples) < 6:
                            competing_samples.append(
                                {
                                    "user": author,
                                    "tag": tag,
                                    "snippet": body.replace("\n", " ")[:110],
                                }
                            )
        except Exception:
            pass

    return {
        "repo": repo,
        "issue_number": issue_number,
        "title": data.get("title", ""),
        "state": data.get("state", ""),
        "comments": data.get("comments", 0),
        "unique_commenters": len(unique_authors),
        "attempt_claim_count": attempt_claim_count,
        "competing_samples": competing_samples,
        "labels": [lbl.get("name", "") for lbl in data.get("labels", [])],
        "body_preview": (data.get("body") or "")[:350],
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


def _extract_json_verdict(obj: object) -> tuple[TriageReport | None, str]:
    """Recursively search OpenMinion turn_result for a JSON TriageReport and return (report, raw_str)."""
    import json
    import re

    if isinstance(obj, str):
        for candidate in [obj.strip(), *re.findall(r"\{[^{}]*\"verdict\"[^{}]*\}", obj, re.DOTALL)]:
            if candidate.startswith("{"):
                try:
                    return TriageReport.model_validate_json(candidate), candidate
                except Exception:
                    try:
                        return TriageReport.model_validate(json.loads(candidate)), candidate
                    except Exception:
                        pass
    elif isinstance(obj, dict):
        for val in obj.values():
            found, raw = _extract_json_verdict(val)
            if found is not None:
                return found, raw
    elif isinstance(obj, list):
        for item in obj:
            found, raw = _extract_json_verdict(item)
            if found is not None:
                return found, raw
    return None, ""


def _extract_raw_reply_text(obj: object) -> str:
    """Extract the assistant text reply from OpenMinion turn_result."""
    if isinstance(obj, dict):
        for key in ("reply", "response", "assistant_text", "output", "text", "content"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        for val in obj.values():
            found = _extract_raw_reply_text(val)
            if found:
                return found
    elif isinstance(obj, list):
        for item in reversed(obj):
            found = _extract_raw_reply_text(item)
            if found:
                return found
    return ""


async def run_triage_with_details(
    repo: str,
    issue_number: int,
    on_log: callable | None = None,
) -> dict:
    """Run the triage workflow and return issue metadata, report, and runtime trace."""
    import logging
    import time

    def emit(msg: str) -> None:
        if on_log:
            on_log(msg)

    t0 = time.perf_counter()
    emit(f"[1/4] Fetching public GitHub issue: {repo} #{issue_number} via @tool(min_scope='READ_ONLY')...")
    issue_data = fetch_github_issue(repo, issue_number)
    emit(
        f"[1/4] GitHub API 200 OK — state={issue_data['state']}, "
        f"comments={issue_data['comments']}, competition_signals={issue_data['attempt_claim_count']}, "
        f"unique_commenters={issue_data['unique_commenters']}"
    )

    emit("[2/4] Booting OpenMinion 0.1.27 APIRuntime (SQLite memory + tool registry)...")
    config = build_config()
    base_dir = Path(".openminion")
    runtime = APIRuntime.from_config(
        config=config,
        home_root=base_dir / "home",
        data_root=base_dir / "data",
    )

    class _LogForwarder(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            msg = record.getMessage()
            if any(k in msg for k in ("HTTP Request:", "gateway turn", "ASPM-05", "tools_loaded")):
                emit(f"[openminion] {msg}")

    fwd = _LogForwarder()
    root_logger = logging.getLogger()
    root_logger.addHandler(fwd)

    try:
        prompt = (
            f"Analyze this GitHub issue and reply with ONLY a JSON object (no markdown fences).\n"
            f"Repository: {repo}\n"
            f"Issue Number: {issue_number}\n"
            f"Title: {issue_data['title']}\n"
            f"State: {issue_data['state']}\n"
            f"Total Comments: {issue_data['comments']}\n"
            f"Competition Signals (/attempt, /claim, PR bots): {issue_data['attempt_claim_count']}\n"
            "Output JSON keys: repo (str), issue_number (int), "
            'verdict ("GO" if open and low competition, "SKIP" if closed or high competition, else "NEEDS_INFO"), '
            'competition_level ("HIGH" if signals>=3 or comments>8, "MEDIUM" if comments>=3, else "LOW"), '
            "summary (concise 1-2 sentence explanation)."
        )
        emit(f"[3/4] Running APIRuntime.run_turn() with model={config.providers.openai.model}...")
        parsed = None
        matched_raw = ""
        turn_result: object = {}
        for attempt in range(2):
            turn_result = runtime.run_turn(payload={"message": prompt})
            if asyncio.iscoroutine(turn_result):
                turn_result = await turn_result
            parsed, matched_raw = _extract_json_verdict(turn_result)
            if parsed is not None:
                break
            if attempt == 0:
                emit("[3/4] Retrying OpenMinion turn for strict JSON output...")
        raw_llm_reply = matched_raw or _extract_raw_reply_text(turn_result)
        comments = int(issue_data.get("comments", 0))
        signals = int(issue_data.get("attempt_claim_count", 0))
        state = str(issue_data.get("state", "open")).lower()
        expected_comp = "HIGH" if (signals >= 3 or comments > 8) else ("MEDIUM" if comments >= 3 else "LOW")
        expected_verdict = "SKIP" if (state == "closed" or expected_comp == "HIGH") else ("GO" if expected_comp == "LOW" else "NEEDS_INFO")

        if parsed is not None:
            verdict_source = "LLM (Parsed JSON)"
        else:
            verdict_source = "RULE_FALLBACK (LLM JSON parse failed)"
            parsed = TriageReport(
                repo=repo,
                issue_number=issue_number,
                verdict=expected_verdict,
                competition_level=expected_comp,
                summary=(
                    f"Fallback summary: Issue '{issue_data.get('title', '')}' is {state} "
                    f"with {comments} comments and {signals} competition signals."
                ),
            )

        elapsed = round(time.perf_counter() - t0, 2)
        emit(
            f"[4/4] Completed in {elapsed}s — source={verdict_source}, "
            f"verdict={parsed.verdict}, competition={parsed.competition_level}"
        )

        return {
            "issue": issue_data,
            "report": parsed.model_dump(),
            "verdict_source": verdict_source,
            "raw_llm_reply": raw_llm_reply[:500] if raw_llm_reply else "(no raw text captured)",
            "verification": {
                "rule_state": state,
                "rule_comments": comments,
                "rule_competition_signals": signals,
                "expected_competition": expected_comp,
                "expected_verdict": expected_verdict,
                "rule_consistent": (
                    parsed.competition_level == expected_comp
                    and parsed.verdict == expected_verdict
                ),
            },
            "runtime": {
                "sdk": "openminion==0.1.27",
                "model": config.providers.openai.model,
                "tool_scope": "READ_ONLY",
                "elapsed_seconds": elapsed,
                "status": "completed",
            },
        }
    finally:
        root_logger.removeHandler(fwd)
        close_res = runtime.close()
        if asyncio.iscoroutine(close_res):
            await close_res


async def run_triage(repo: str, issue_number: int) -> TriageReport:
    """Run the triage workflow inside an OpenMinion APIRuntime."""
    details = await run_triage_with_details(repo, issue_number)
    return TriageReport.model_validate(details["report"])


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
