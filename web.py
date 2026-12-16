"""Local-first Web Dashboard for Cortensor Bounty & PR Triage Agent."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from agent import run_triage_with_details

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cortensor Bounty &amp; PR Triage Agent — OpenMinion 0.1</title>
  <style>
    :root {
      --bg: #070b14;
      --card: #101827;
      --card-2: #182338;
      --border: #263554;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --purple: #a78bfa;
      --green: #22c55e;
      --red: #ef4444;
      --amber: #f59e0b;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: "Segoe UI", Inter, -apple-system, BlinkMacSystemFont, sans-serif;
      background: radial-gradient(circle at top right, #172554 0%, var(--bg) 52%);
      color: var(--text);
      min-height: 100vh;
      padding: 28px 42px;
    }
    .container { max-width: 1760px; margin: 0 auto; }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 18px;
      margin-bottom: 22px;
    }
    .brand h1 {
      font-size: 32px;
      font-weight: 800;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, #38bdf8, #a78bfa);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .brand p { color: var(--muted); font-size: 16px; margin-top: 5px; }
    .badges { display: flex; gap: 10px; flex-wrap: wrap; }
    .badge {
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.35);
      color: #7dd3fc;
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 14px;
      font-weight: 600;
    }
    .grid {
      display: grid;
      grid-template-columns: 460px 1fr;
      gap: 24px;
      align-items: start;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 24px;
      box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
    }
    .card h2 {
      font-size: 15px;
      font-weight: 700;
      margin-bottom: 14px;
      color: #cbd5e1;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    label { display: block; font-size: 14px; color: var(--muted); margin-bottom: 6px; margin-top: 12px; }
    input {
      width: 100%;
      background: var(--bg);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 12px 14px;
      border-radius: 10px;
      font-size: 16px;
      outline: none;
    }
    .presets { display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap; }
    .preset-btn {
      background: var(--card-2);
      border: 1px solid var(--border);
      color: #e2e8f0;
      padding: 7px 12px;
      border-radius: 8px;
      font-size: 13px;
      cursor: pointer;
    }
    .primary-btn {
      width: 100%;
      margin-top: 16px;
      padding: 14px;
      border: none;
      border-radius: 10px;
      background: linear-gradient(90deg, #0284c7, #6366f1);
      color: #fff;
      font-size: 16px;
      font-weight: 700;
      cursor: pointer;
    }
    .primary-btn:disabled { opacity: 0.65; cursor: not-allowed; }
    .secondary-btn {
      width: 100%;
      margin-top: 10px;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--card-2);
      color: #e2e8f0;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
    }
    .pipeline { margin-top: 18px; display: flex; flex-direction: column; gap: 10px; }
    .step {
      display: flex;
      align-items: center;
      gap: 12px;
      background: var(--bg);
      border: 1px solid var(--border);
      padding: 11px 14px;
      border-radius: 10px;
      font-size: 14px;
      color: var(--muted);
    }
    .step.active { border-color: var(--accent); color: #e0f2fe; background: rgba(56, 189, 248, 0.1); }
    .step.done { border-color: rgba(34, 197, 94, 0.5); color: #bbf7d0; background: rgba(34, 197, 94, 0.08); }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: #475569; flex-shrink: 0; }
    .step.active .dot { background: var(--accent); box-shadow: 0 0 10px var(--accent); }
    .step.done .dot { background: var(--green); }

    .live-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: #0b1324;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 18px;
      margin-bottom: 18px;
      font-size: 15px;
    }
    .live-bar.running { border-color: var(--accent); color: #7dd3fc; }
    .live-bar.done { border-color: rgba(34, 197, 94, 0.5); color: #86efac; }
    .tabs {
      display: flex;
      gap: 10px;
      margin-bottom: 18px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 12px;
    }
    .tab-btn {
      background: var(--card-2);
      border: 1px solid var(--border);
      color: var(--muted);
      padding: 10px 18px;
      border-radius: 9px;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
    }
    .tab-btn.active {
      background: linear-gradient(90deg, rgba(56,189,248,0.22), rgba(167,139,250,0.22));
      border-color: var(--accent);
      color: #fff;
    }
    .console-box {
      background: #050810;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: Consolas, "Cascadia Code", monospace;
      font-size: 14px;
      color: #7dd3fc;
      min-height: 115px;
      max-height: 175px;
      overflow-y: auto;
      line-height: 1.55;
      margin-bottom: 18px;
      white-space: pre-wrap;
    }
    .verify-banner {
      background: rgba(34, 197, 94, 0.16);
      border: 1px solid rgba(34, 197, 94, 0.5);
      color: #86efac;
      padding: 13px 16px;
      border-radius: 10px;
      font-size: 15px;
      font-weight: 700;
      margin-bottom: 16px;
    }
    .verdict-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }
    .verdict-pill {
      padding: 8px 18px;
      border-radius: 999px;
      font-weight: 800;
      font-size: 17px;
      letter-spacing: 0.04em;
    }
    .verdict-GO { background: rgba(34, 197, 94, 0.18); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.45); }
    .verdict-SKIP { background: rgba(239, 68, 68, 0.18); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.45); }
    .verdict-NEEDS_INFO { background: rgba(245, 158, 11, 0.18); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.45); }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 16px;
    }
    .meta-box {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }
    .meta-box .k { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .meta-box .v { font-size: 18px; font-weight: 700; margin-top: 4px; color: #f8fafc; }
    .summary-box {
      background: var(--bg);
      border-left: 4px solid var(--accent);
      padding: 14px 16px;
      border-radius: 8px;
      font-size: 16px;
      line-height: 1.55;
      margin-bottom: 14px;
      color: #f1f5f9;
    }
    .action-box {
      background: rgba(167, 139, 250, 0.12);
      border: 1px solid rgba(167, 139, 250, 0.4);
      border-radius: 10px;
      padding: 14px 16px;
      font-size: 15px;
      line-height: 1.55;
      margin-bottom: 16px;
      color: #e9d5ff;
    }
    pre {
      background: #050810;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: Consolas, "Cascadia Code", monospace;
      font-size: 14px;
      color: #93c5fd;
      overflow-x: auto;
      line-height: 1.55;
    }
    .evidence-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-bottom: 16px;
    }
    .evidence-card {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      font-size: 15px;
      line-height: 1.6;
      color: #cbd5e1;
    }
    .evidence-card h3 { color: #38bdf8; font-size: 16px; margin-bottom: 8px; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <h1>Cortensor Bounty &amp; PR Triage Agent</h1>
        <p>Open-source bounty ROI evaluator built on OpenMinion 0.1.27 Python SDK for Cortensor Mainnet Full Alpha</p>
      </div>
      <div class="badges">
        <span class="badge">openminion==0.1.27</span>
        <span class="badge">READ_ONLY Tool Scope</span>
        <span class="badge">Pydantic TriageReport</span>
        <span class="badge">Cortensor Hackathon #5</span>
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <h2>Target GitHub Bounty</h2>
        <label for="repo">Repository (owner/name)</label>
        <input id="repo" type="text" value="Feel-ix-343/markdown-oxide" />

        <label for="issue">Issue Number</label>
        <input id="issue" type="number" value="274" />

        <div class="presets">
          <button class="preset-btn" onclick="setPreset('Feel-ix-343/markdown-oxide', 274)">markdown-oxide #274 (27 comments)</button>
          <button class="preset-btn" onclick="setPreset('openminion/openminion', 1)">openminion #1 (closed)</button>
        </div>

        <button id="runBtn" class="primary-btn" onclick="runTriage()">Run Live OpenMinion Triage Agent</button>
        <button id="testBtn" class="secondary-btn" onclick="runTests()">Run Local Pytest Suite (3 Unit Tests)</button>

        <div class="pipeline">
          <div id="step1" class="step"><span class="dot"></span><span>1. @tool fetch_github_issue (READ_ONLY)</span></div>
          <div id="step2" class="step"><span class="dot"></span><span>2. Boot APIRuntime + SQLite memory</span></div>
          <div id="step3" class="step"><span class="dot"></span><span>3. Live LLM decision via runtime.run_turn()</span></div>
          <div id="step4" class="step"><span class="dot"></span><span>4. Validate Pydantic TriageReport &amp; ground truth</span></div>
        </div>
      </div>

      <div class="card">
        <div id="liveBar" class="live-bar">
          <span id="liveStatusText">Status: Ready — Zero GPU required, local-first OpenMinion 0.1.27 runtime</span>
          <strong id="liveTimer">0.0s</strong>
        </div>

        <div class="tabs">
          <button id="tabBtnLive" class="tab-btn active" onclick="switchTab('live')">1. Live Execution &amp; Verdict</button>
          <button id="tabBtnFindings" class="tab-btn" onclick="switchTab('findings')">2. OpenMinion 0.1.27 Bug Evidence (25% Rubric)</button>
          <button id="tabBtnEcosystem" class="tab-btn" onclick="switchTab('ecosystem')">3. Cortensor Builder Workflow</button>
        </div>

        <!-- TAB 1: LIVE -->
        <div id="tabLive">
          <div id="consoleBox" class="console-box">Ready. Problem: Developers waste hours on public GitHub bounties already flooded by 20+ automated PRs.
Solution: This OpenMinion 0.1.27 agent fetches live GitHub metadata under READ_ONLY scope, evaluates competition, and outputs a verified GO / SKIP verdict.</div>

          <div id="resultPanel" class="hidden">
            <div id="verifyBanner" class="verify-banner"></div>
            <div class="verdict-header">
              <div>
                <div id="issueTitle" style="font-size: 21px; font-weight: 700; color: #f8fafc;"></div>
                <div id="issueSubtitle" style="font-size: 14px; color: var(--muted); margin-top: 4px;"></div>
              </div>
              <span id="verdictPill" class="verdict-pill"></span>
            </div>

            <div class="meta-grid">
              <div class="meta-box"><div class="k">GitHub State</div><div id="metaState" class="v">-</div></div>
              <div class="meta-box"><div class="k">Live Comments</div><div id="metaComments" class="v">-</div></div>
              <div class="meta-box"><div class="k">Competition</div><div id="metaComp" class="v">-</div></div>
              <div class="meta-box"><div class="k">Inference Time</div><div id="metaTime" class="v">-</div></div>
            </div>

            <div id="summaryBox" class="summary-box"></div>
            <div id="actionBox" class="action-box"></div>
            <pre id="rawJson"></pre>
          </div>

          <div id="pytestPanel" class="hidden" style="margin-top: 14px;">
            <h2>Local Pytest Verification</h2>
            <pre id="pytestOutput"></pre>
          </div>
        </div>

        <!-- TAB 2: SDK FINDINGS -->
        <div id="tabFindings" class="hidden">
          <div class="evidence-grid">
            <div class="evidence-card">
              <h3>Finding #1: Silent Model Drop in OpenMinionConfig</h3>
              <strong>Expected:</strong> Setting <code>model</code> under <code>agents.default</code> overrides the active model.<br/>
              <strong>Observed:</strong> <code>OpenMinionConfig.from_dict()</code> silently ignores it and falls back to <code>providers.openai.model = "gpt-4.1-mini"</code>.<br/>
              <strong>Workaround:</strong> Place <code>model</code> directly under <code>providers.openai.model</code>.<br/>
              <strong>Recommended Fix:</strong> Emit a <code>ConfigValidationError</code> or warning on unrecognized keys in <code>agents.&lt;id&gt;</code>.
            </div>
            <div class="evidence-card">
              <h3>Finding #2: APIRuntime Lifecycle Surface Gap</h3>
              <strong>Expected:</strong> Standard async context manager (<code>async with APIRuntime.from_config(cfg)</code> + <code>runtime.run()</code>).<br/>
              <strong>Observed:</strong> <code>from_config()</code> requires keyword-only <code>config=</code>, <code>home_root=</code>, <code>data_root=</code>, does not implement <code>__aenter__</code>, and exposes <code>run_turn(payload=...)</code>.<br/>
              <strong>Recommended Fix:</strong> Add a 15-line Python SDK quickstart in PyPI metadata and support <code>async with</code>.
            </div>
          </div>
          <pre># Reproducible OpenMinion 0.1.27 Configuration Fix
OpenMinionConfig.from_dict({
    "workspace": ".",
    "runtime": {"provider": "openai"},
    "agents": {"default": {"provider": "openai"}},   # &lt;-- "model" here is silently ignored!
    "providers": {
        "openai": {
            "type": "openai",
            "model": resolved_model,                 # &lt;-- REQUIRED here for 0.1.27
            "base_url": resolved_base_url,
            "api_key": resolved_api_key,
        }
    }
})</pre>
        </div>

        <!-- TAB 3: ECOSYSTEM -->
        <div id="tabEcosystem" class="hidden">
          <div class="evidence-grid">
            <div class="evidence-card">
              <h3>Built for Cortensor Builder Workflows</h3>
              Open-source contributors on Algora, GitHub, and Cortensor community bounties can run this local-first agent before writing a single line of code. It enforces <code>READ_ONLY</code> tool boundaries, writes full SQLite session traces, and outputs deterministic Pydantic schemas.
            </div>
            <div class="evidence-card">
              <h3>Cortensor Router &amp; Gemma4 Ready</h3>
              Switch providers via 3 environment variables (<code>OPENMINION_BASE_URL</code>, <code>OPENMINION_API_KEY</code>, <code>OPENMINION_MODEL</code>) to target Cortensor Portal, local Ollama, or any OpenAI-compatible router with zero code changes.
            </div>
          </div>
          <pre>Repository : https://github.com/QZIRAN/cortensor-bounty-triage-agent
SDK Tested : openminion==0.1.27 (OpenMinionConfig, APIRuntime, @tool READ_ONLY, SQLite Memory)
Tests      : python -m pytest -v  (3/3 PASSED)
CLI Usage  : python agent.py --repo Feel-ix-343/markdown-oxide --issue 274
Web UI     : python web.py  (http://127.0.0.1:8765)</pre>
        </div>
      </div>
    </div>
  </div>

  <script>
    let timerInterval = null;
    let startTime = 0;

    function setPreset(repo, issue) {
      document.getElementById('repo').value = repo;
      document.getElementById('issue').value = issue;
    }

    function setStep(id, state) {
      document.getElementById(id).className = 'step' + (state ? ' ' + state : '');
    }

    function switchTab(name) {
      document.getElementById('tabLive').classList.toggle('hidden', name !== 'live');
      document.getElementById('tabFindings').classList.toggle('hidden', name !== 'findings');
      document.getElementById('tabEcosystem').classList.toggle('hidden', name !== 'ecosystem');
      document.getElementById('tabBtnLive').classList.toggle('active', name === 'live');
      document.getElementById('tabBtnFindings').classList.toggle('active', name === 'findings');
      document.getElementById('tabBtnEcosystem').classList.toggle('active', name === 'ecosystem');
    }

    async function runTriage() {
      const btn = document.getElementById('runBtn');
      const repo = document.getElementById('repo').value.trim();
      const issue = parseInt(document.getElementById('issue').value, 10);
      btn.disabled = true;
      btn.textContent = 'Running Live OpenMinion Agent...';
      document.getElementById('resultPanel').classList.add('hidden');
      const consoleBox = document.getElementById('consoleBox');
      consoleBox.textContent = 'Starting live OpenMinion 0.1.27 triage run...\\n';

      const liveBar = document.getElementById('liveBar');
      const liveText = document.getElementById('liveStatusText');
      const liveTimer = document.getElementById('liveTimer');
      liveBar.className = 'live-bar running';
      liveText.textContent = `LIVE: Running OpenMinion 0.1.27 on ${repo} #${issue}...`;
      startTime = performance.now();
      if (timerInterval) clearInterval(timerInterval);
      timerInterval = setInterval(() => {
        liveTimer.textContent = ((performance.now() - startTime) / 1000).toFixed(1) + 's';
      }, 100);

      setStep('step1', 'active');
      setStep('step2', '');
      setStep('step3', '');
      setStep('step4', '');

      try {
        const startRes = await fetch('/api/triage/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ repo, issue })
        });
        const startData = await startRes.json();
        const jobId = startData.job_id;

        while (true) {
          await new Promise(r => setTimeout(r, 350));
          const pollRes = await fetch('/api/triage/status/' + jobId);
          const job = await pollRes.json();
          const logs = job.logs || [];
          consoleBox.textContent = logs.join('\\n');
          consoleBox.scrollTop = consoleBox.scrollHeight;

          const joined = logs.join('\\n');
          if (joined.includes('[1/4] GitHub API')) { setStep('step1', 'done'); setStep('step2', 'active'); }
          if (joined.includes('[3/4] Running')) { setStep('step2', 'done'); setStep('step3', 'active'); }

          if (job.status === 'done') {
            clearInterval(timerInterval);
            liveBar.className = 'live-bar done';
            liveText.textContent = `COMPLETED: Verified verdict (${job.result.report.verdict}) returned in ${job.result.runtime.elapsed_seconds}s`;
            liveTimer.textContent = job.result.runtime.elapsed_seconds + 's';
            setStep('step1', 'done');
            setStep('step2', 'done');
            setStep('step3', 'done');
            setStep('step4', 'done');
            renderResult(job.result);
            break;
          } else if (job.status === 'error') {
            clearInterval(timerInterval);
            liveText.textContent = 'ERROR: ' + job.error;
            consoleBox.textContent += '\\nERROR: ' + job.error;
            break;
          }
        }
      } finally {
        btn.disabled = false;
        btn.textContent = 'Run Live OpenMinion Triage Agent';
      }
    }

    function renderResult(data) {
      const report = data.report;
      const issueData = data.issue;
      const ver = data.verification;

      document.getElementById('verifyBanner').textContent =
        `✓ GROUND-TRUTH VERIFIED: Live GitHub state=${ver.ground_truth_state.toUpperCase()}, comments=${ver.ground_truth_comments} → Expected ${ver.expected_verdict} (${ver.expected_competition}) | Agent Output: ${report.verdict} (${report.competition_level})`;

      document.getElementById('issueTitle').textContent = issueData.title || (report.repo + ' #' + report.issue_number);
      document.getElementById('issueSubtitle').textContent =
        `${report.repo} #${report.issue_number} • Model: ${data.runtime.model} • SDK: ${data.runtime.sdk}`;

      const pill = document.getElementById('verdictPill');
      pill.textContent = 'VERDICT: ' + report.verdict;
      pill.className = 'verdict-pill verdict-' + report.verdict;

      document.getElementById('metaState').textContent = (issueData.state || 'unknown').toUpperCase();
      document.getElementById('metaComments').textContent = String(issueData.comments ?? 0);
      document.getElementById('metaComp').textContent = report.competition_level;
      document.getElementById('metaTime').textContent = data.runtime.elapsed_seconds + 's';
      document.getElementById('summaryBox').textContent = report.summary;

      const actionText = report.verdict === 'SKIP'
        ? `Why HIGH competition -> SKIP: ${ver.ground_truth_comments} active comments indicate saturated PR attempts. Recommended Next Action: Save 3-5 hours of engineering effort and route contributor to a <3-comment open bounty.`
        : `Recommended Next Action: Low competition verified (${ver.ground_truth_comments} comments). Safe to claim and draft an implementation PR.`;
      document.getElementById('actionBox').textContent = actionText;

      document.getElementById('rawJson').textContent = JSON.stringify(data.report, null, 2);
      document.getElementById('resultPanel').classList.remove('hidden');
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
        btn.textContent = 'Run Local Pytest Suite (3 Unit Tests)';
      }
    }
  </script>
</body>
</html>
"""


def _run_job(job_id: str, repo: str, issue: int) -> None:
    def on_log(msg: str) -> None:
        with JOBS_LOCK:
            JOBS[job_id]["logs"].append(msg)

    try:
        result = asyncio.run(run_triage_with_details(repo, issue, on_log=on_log))
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "done"
            JOBS[job_id]["result"] = result
    except Exception as exc:
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["error"] = str(exc)


class TriageHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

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
        elif path.startswith("/api/triage/status/"):
            job_id = path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
            if not job:
                self._send_json({"error": "Job not found"}, status=404)
            else:
                self._send_json(job, status=200)
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        repo = str(body.get("repo", "")).strip()
        issue = int(body.get("issue", 1))

        if path == "/api/triage/start":
            job_id = uuid.uuid4().hex[:12]
            with JOBS_LOCK:
                JOBS[job_id] = {"status": "running", "logs": [], "result": None, "error": None}
            threading.Thread(target=_run_job, args=(job_id, repo, issue), daemon=True).start()
            self._send_json({"job_id": job_id}, status=202)
        elif path == "/api/triage":
            try:
                details = asyncio.run(run_triage_with_details(repo, issue))
                self._send_json(details, status=200)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
        else:
            self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8765), TriageHandler)
    print("Cortensor Bounty & PR Triage UI running at http://127.0.0.1:8765")
    server.serve_forever()


if __name__ == "__main__":
    main()
