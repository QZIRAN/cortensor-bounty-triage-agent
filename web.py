"""Local-first Web Dashboard for Cortensor Bounty & PR Triage Agent."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from agent import run_triage_with_details

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cortensor Bounty & PR Triage Agent — OpenMinion 0.1</title>
  <style>
    :root {
      --bg: #0b0f19;
      --card: #131a2a;
      --card-2: #1a2338;
      --border: #263352;
      --text: #e6edf7;
      --muted: #8b9bb8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --green: #22c55e;
      --red: #ef4444;
      --amber: #f59e0b;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: radial-gradient(circle at top right, #162244 0%, var(--bg) 55%);
      color: var(--text);
      min-height: 100vh;
      padding: 28px 36px;
    }
    .container { max-width: 1160px; margin: 0 auto; }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 18px;
      margin-bottom: 24px;
    }
    .brand h1 {
      font-size: 24px;
      font-weight: 700;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, #38bdf8, #818cf8);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .brand p { color: var(--muted); font-size: 13px; margin-top: 4px; }
    .badges { display: flex; gap: 8px; flex-wrap: wrap; }
    .badge {
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.3);
      color: #7dd3fc;
      padding: 5px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }
    .grid {
      display: grid;
      grid-template-columns: 380px 1fr;
      gap: 20px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25);
    }
    .card h2 {
      font-size: 15px;
      font-weight: 600;
      margin-bottom: 14px;
      color: #cbd5e1;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 6px; margin-top: 12px; }
    input {
      width: 100%;
      background: var(--bg);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 10px 12px;
      border-radius: 8px;
      font-size: 14px;
      outline: none;
    }
    input:focus { border-color: var(--accent); }
    .presets { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
    .preset-btn {
      background: var(--card-2);
      border: 1px solid var(--border);
      color: #cbd5e1;
      padding: 5px 10px;
      border-radius: 6px;
      font-size: 11px;
      cursor: pointer;
    }
    .preset-btn:hover { border-color: var(--accent); color: #fff; }
    .primary-btn {
      width: 100%;
      margin-top: 18px;
      padding: 12px;
      border: none;
      border-radius: 9px;
      background: linear-gradient(90deg, #0284c7, #6366f1);
      color: #fff;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      transition: opacity 0.15s;
    }
    .primary-btn:hover { opacity: 0.92; }
    .primary-btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .secondary-btn {
      width: 100%;
      margin-top: 10px;
      padding: 9px;
      border: 1px solid var(--border);
      border-radius: 9px;
      background: var(--card-2);
      color: #cbd5e1;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .secondary-btn:hover { border-color: var(--accent); color: #fff; }
    .pipeline { margin-top: 18px; display: flex; flex-direction: column; gap: 10px; }
    .step {
      display: flex;
      align-items: center;
      gap: 10px;
      background: var(--bg);
      border: 1px solid var(--border);
      padding: 10px 12px;
      border-radius: 8px;
      font-size: 13px;
      color: var(--muted);
    }
    .step.active { border-color: var(--accent); color: #e0f2fe; }
    .step.done { border-color: rgba(34, 197, 94, 0.45); color: #bbf7d0; }
    .dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #475569;
      flex-shrink: 0;
    }
    .step.active .dot { background: var(--accent); box-shadow: 0 0 8px var(--accent); }
    .step.done .dot { background: var(--green); }
    .verdict-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
    }
    .verdict-pill {
      padding: 6px 14px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 14px;
      letter-spacing: 0.04em;
    }
    .verdict-GO { background: rgba(34, 197, 94, 0.16); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.4); }
    .verdict-SKIP { background: rgba(239, 68, 68, 0.16); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.4); }
    .verdict-NEEDS_INFO { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4); }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin-bottom: 16px;
    }
    .meta-box {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
    }
    .meta-box .k { font-size: 11px; color: var(--muted); text-transform: uppercase; }
    .meta-box .v { font-size: 14px; font-weight: 600; margin-top: 4px; color: #f8fafc; }
    .summary-box {
      background: var(--bg);
      border-left: 3px solid var(--accent);
      padding: 12px 14px;
      border-radius: 6px;
      font-size: 14px;
      line-height: 1.55;
      margin-bottom: 16px;
      color: #e2e8f0;
    }
    pre {
      background: #070a12;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 14px;
      font-size: 12px;
      color: #93c5fd;
      overflow-x: auto;
      line-height: 1.5;
    }
    .findings {
      margin-top: 20px;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    .finding-item {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
      font-size: 13px;
      line-height: 1.5;
      color: #cbd5e1;
    }
    .finding-item strong { color: #38bdf8; display: block; margin-bottom: 6px; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <h1>Cortensor Bounty &amp; PR Triage Agent</h1>
        <p>Local-first inspectable GitHub bounty evaluator powered by OpenMinion 0.1 Python SDK</p>
      </div>
      <div class="badges">
        <span class="badge">openminion==0.1.27</span>
        <span class="badge">READ_ONLY Scope</span>
        <span class="badge">Pydantic TriageReport</span>
        <span class="badge">Cortensor Hackathon #5</span>
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <h2>Target GitHub Issue</h2>
        <label for="repo">Repository (owner/name)</label>
        <input id="repo" type="text" value="openminion/openminion" />

        <label for="issue">Issue Number</label>
        <input id="issue" type="number" value="1" />

        <div class="presets">
          <button class="preset-btn" onclick="setPreset('openminion/openminion', 1)">openminion #1</button>
          <button class="preset-btn" onclick="setPreset('Feel-ix-343/markdown-oxide', 274)">markdown-oxide #274</button>
        </div>

        <button id="runBtn" class="primary-btn" onclick="runTriage()">Run OpenMinion Triage Agent</button>
        <button id="testBtn" class="secondary-btn" onclick="runTests()">Run Local Pytest Suite</button>

        <div class="pipeline">
          <div id="step1" class="step"><span class="dot"></span><span>1. Invoke @tool fetch_github_issue (READ_ONLY)</span></div>
          <div id="step2" class="step"><span class="dot"></span><span>2. Boot APIRuntime &amp; run_turn() model inference</span></div>
          <div id="step3" class="step"><span class="dot"></span><span>3. Validate Pydantic TriageReport schema</span></div>
        </div>
      </div>

      <div class="card">
        <h2>Live Triage Verdict</h2>
        <div id="emptyState" style="color: var(--muted); font-size: 14px; padding: 36px 0; text-align: center;">
          Click <strong>Run OpenMinion Triage Agent</strong> to inspect a live GitHub issue and generate a structured verdict.
        </div>

        <div id="resultPanel" class="hidden">
          <div class="verdict-header">
            <div>
              <div id="issueTitle" style="font-size: 18px; font-weight: 700; color: #f8fafc;"></div>
              <div id="issueSubtitle" style="font-size: 12px; color: var(--muted); margin-top: 3px;"></div>
            </div>
            <span id="verdictPill" class="verdict-pill"></span>
          </div>

          <div class="meta-grid">
            <div class="meta-box"><div class="k">Issue State</div><div id="metaState" class="v">-</div></div>
            <div class="meta-box"><div class="k">Competition</div><div id="metaComp" class="v">-</div></div>
            <div class="meta-box"><div class="k">Comments</div><div id="metaComments" class="v">-</div></div>
          </div>

          <div id="summaryBox" class="summary-box"></div>
          <pre id="rawJson"></pre>
        </div>

        <div id="pytestPanel" class="hidden" style="margin-top: 16px;">
          <h2 style="margin-top: 8px;">Pytest Verification</h2>
          <pre id="pytestOutput"></pre>
        </div>
      </div>
    </div>

    <div class="findings">
      <div class="finding-item">
        <strong>SDK Building Blocks Verified</strong>
        OpenMinionConfig.from_dict(), APIRuntime.from_config(), runtime.run_turn(), @tool(min_scope="READ_ONLY", idempotent=True), SQLite session &amp; memory migrations, and Pydantic v2 structured output validation.
      </div>
      <div class="finding-item">
        <strong>Actionable OpenMinion 0.1.27 Feedback</strong>
        1) Setting <code>model</code> under <code>agents.default</code> is silently ignored; it must be configured under <code>providers.openai.model</code>.<br/>
        2) <code>APIRuntime.from_config</code> uses keyword-only arguments and exposes <code>run_turn(payload=...)</code> rather than <code>async with</code> + <code>run()</code>.
      </div>
    </div>
  </div>

  <script>
    function setPreset(repo, issue) {
      document.getElementById('repo').value = repo;
      document.getElementById('issue').value = issue;
    }

    function setStep(id, state) {
      const el = document.getElementById(id);
      el.className = 'step' + (state ? ' ' + state : '');
    }

    async function runTriage() {
      const btn = document.getElementById('runBtn');
      const repo = document.getElementById('repo').value.trim();
      const issue = parseInt(document.getElementById('issue').value, 10);
      btn.disabled = true;
      btn.textContent = 'Running OpenMinion Agent...';
      document.getElementById('emptyState').classList.add('hidden');
      document.getElementById('resultPanel').classList.add('hidden');

      setStep('step1', 'active');
      setStep('step2', '');
      setStep('step3', '');

      setTimeout(() => { setStep('step1', 'done'); setStep('step2', 'active'); }, 900);

      try {
        const res = await fetch('/api/triage', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ repo, issue })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Request failed');

        setStep('step1', 'done');
        setStep('step2', 'done');
        setStep('step3', 'done');

        const report = data.report;
        const issueData = data.issue;
        document.getElementById('issueTitle').textContent = issueData.title || (repo + ' #' + issue);
        document.getElementById('issueSubtitle').textContent = `${report.repo} #${report.issue_number} • Model: ${data.runtime.model} • SDK: ${data.runtime.sdk}`;
        const pill = document.getElementById('verdictPill');
        pill.textContent = 'VERDICT: ' + report.verdict;
        pill.className = 'verdict-pill verdict-' + report.verdict;

        document.getElementById('metaState').textContent = (issueData.state || 'unknown').toUpperCase();
        document.getElementById('metaComp').textContent = report.competition_level;
        document.getElementById('metaComments').textContent = String(issueData.comments ?? 0);
        document.getElementById('summaryBox').textContent = report.summary;
        document.getElementById('rawJson').textContent = JSON.stringify(data, null, 2);
        document.getElementById('resultPanel').classList.remove('hidden');
      } catch (err) {
        document.getElementById('emptyState').textContent = 'Error: ' + err.message;
        document.getElementById('emptyState').classList.remove('hidden');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Run OpenMinion Triage Agent';
      }
    }

    async function runTests() {
      const btn = document.getElementById('testBtn');
      btn.disabled = true;
      btn.textContent = 'Running pytest...';
      try {
        const res = await fetch('/api/pytest');
        const data = await res.json();
        document.getElementById('pytestOutput').textContent = data.output;
        document.getElementById('pytestPanel').classList.remove('hidden');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Run Local Pytest Suite';
      }
    }
  </script>
</body>
</html>
"""


class TriageHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/pytest":
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-v"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self._send_json({"returncode": proc.returncode, "output": proc.stdout + proc.stderr})
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/triage":
            self._send_json({"error": "Not found"}, status=404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        repo = str(body.get("repo", "")).strip()
        issue = int(body.get("issue", 1))
        try:
            details = asyncio.run(run_triage_with_details(repo, issue))
            self._send_json(details, status=200)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8765), TriageHandler)
    print("Cortensor Bounty & PR Triage UI running at http://127.0.0.1:8765")
    server.serve_forever()


if __name__ == "__main__":
    main()
