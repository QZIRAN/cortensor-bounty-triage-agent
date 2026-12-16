"""Tests for Cortensor Bounty & PR Triage Agent."""

from agent import TriageReport, create_triage_agent, fetch_github_issue


def test_agent_creation():
    agent = create_triage_agent()
    assert agent.name == "bounty-triage-agent"
    assert agent.output_type is TriageReport
    assert len(agent.tools) == 1


def test_triage_report_schema():
    report = TriageReport(
        repo="openminion/openminion",
        issue_number=1,
        verdict="GO",
        competition_level="LOW",
        summary="Clean issue with low competition.",
    )
    assert report.verdict == "GO"
    assert report.competition_level == "LOW"


def test_fetch_github_issue_tool_metadata():
    assert callable(fetch_github_issue)
