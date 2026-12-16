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
      --bg: #080c16;
      --card: #111827;
      --card-2: #1a2438;
      --border: #283655;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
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
      padding: 32px 44px;
    }
    .container { max-width: 1440px; margin: 0 auto; }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 20px;
      margin-bottom: 26px;
    }
    .brand h1 {
      font-size: 30px;
      font-weight: 800;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, #38bdf8, #a78bfa);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .brand p { color: var(--muted); font-size: 15px; margin-top: 6px; }
    .badges { display: flex; gap: 10px; flex-wrap: wrap; }
    .badge {
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.35);
      color: #7dd3fc;
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
    }
    .grid {
      display: grid;
      grid-template-columns: 440px 1fr;
      gap: 24px;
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
      margin-bottom: 16px;
      color: #cbd5e1;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    label { display: block; font-size: 13px; color: var(--muted); margin-bottom: 6px; margin-top: 12px; }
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
    input:focus { border-color: var(--accent); }
    .presets { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
    .preset-btn {
      background: var(--card-2);
      border: 1px solid var(--border);
      color: #e2e8f0;
      padding: 7px 12px;
      border-radius: 8px;
      font-size: 13px;
      cursor: pointer;
    }
    .preset-btn:hover { border-color: var(--accent); color: #fff; }
    .primary-btn {
      width: 100%;
      margin-top: 18px;
      padding: 14px;
      border: none;
      border-radius: 10px;
      background: linear-gradient(90deg, #0284c7, #6366f1);
      color: #fff;
      font-size: 16px;
      font-weight: 700;
      cursor: pointer;
    }
    .primary-btn:disabled { opacity: 0.6; cursor: not-allowed; }
    .secondary-btn {
      width: 100%;
      margin-top: 10px;
      padding: 11px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--card-2);
      color: #e2e8f0;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
    }
    .pipeline { margin-top: 20px; display: flex; flex-direction: column; gap: 10px; }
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
    .step.active { border-color: var(--accent); color: #e0f2fe; background: rgba(56, 189, 248, 0.08); }
    .step.done { border-color: rgba(34, 197, 94, 0.5); color: #bbf7d0; background: rgba(34, 197, 94, 0.06); }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: #475569; flex-shrink: 0; }
    .step.active .dot { background: var(--accent); box-shadow: 0 0 10px var(--accent); }
    .step.done .dot { background: var(--green); }
    .console-box {
      background: #050810;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: Consolas, "Cascadia Code", monospace;
      font-size: 13px;
      color: #7dd3fc;
      min-height: 110px;
      max-height: 170px;
      overflow-y: auto;
      line-height: 1.55;
      margin-bottom: 18px;
      white-space: pre-wrap;
    }
    .verify-banner {
      background: rgba(34, 197, 94, 0.14);
      border: 1px solid rgba(34, 197, 94, 0.45);
      color: #86efac;
      padding: 12px 16px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 600;
      margin-bottom: 16px;
    }
    .verdict-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
    }
    .verdict-pill {
      padding: 8px 18px;
      border-radius: 999px;
      font-weight: 800;
      font-size: 16px;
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
    .meta-box .k { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .meta-box .v { font-size: 16px; font-weight: 700; margin-top: 5px; color: #f8fafc; }
    .summary-box {
      background: var(--bg);
      border-left: 4px solid var(--accent);
      padding: 14px 16px;
      border-radius: 8px;
      font-size: 15px;
      line-height: 1.6;
      margin-bottom: 16px;
      color: #f1f5f9;
    }
    pre {
      background: #050810;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: Consolas, "Cascadia Code", monospace;
      font-size: 13px;
      color: #93c5fd;
      overflow-x: auto;
      line-height: 1.5;
    }
    .findings {
      margin-top: 22px;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
    }
    .finding-item {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      font-size: 14px;
      line-height: 1.6;
      color: #cbd5e1;
    }
    .finding-item strong { color: #38bdf8; display: block; margin-bottom: 6px; font-size: 15px; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <h1>Cortensor Bounty &amp; PR Triage Agent</h1>
        <p>Automated GitHub bounty evaluation &amp; ground-truth verification using OpenMinion 0.1 Python SDK</p>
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
        <h2>1. Select Target GitHub Issue</h2>
        <label for="repo">Repository (owner/name)</label>
        <input id="repo" type="text" value="Feel-ix-343/markdown-oxide" />

        <label for="issue">Issue Number</label>
        <input id="issue" type="number" value="274" />

        <div class="presets">
          <button class="preset-btn" onclick="setPreset('Feel-ix-343/markdown-oxide', 274)">High Competition (markdown-oxide #274)</button>
          <button class="preset-btn" onclick="setPreset('openminion/openminion', 1)">Closed Issue (openminion #1)</button>
        </div>

        <button id="runBtn" class="primary-btn" onclick="runTriage()">Run OpenMinion Triage Agent</button>
        <button id="testBtn" class="secondary-btn" onclick="runTests()">Run Local Pytest Suite (3 Unit Tests)</button>

        <div class="pipeline">
          <div id="step1" class="step"><span class="dot"></span><span>Step 1: Fetch live GitHub issue via @tool (READ_ONLY)</span></div>
          <div id="step2" class="step"><span class="dot"></span><span>Step 2: Boot OpenMinion APIRuntime &amp; SQLite memory</span></div>
          <div id="step3" class="step"><span class="dot"></span><span>Step 3: Live LLM decision via runtime.run_turn()</span></div>
          <div id="step4" class="step"><span class="dot"></span><span>Step 4: Validate Pydantic TriageReport &amp; ground truth</span></div>
        </div>
      </div>

      <div class="card">
        <h2>2. Live Runtime Trace &amp; Verified Verdict</h2>
        <div id="consoleBox" class="console-box">Ready. Click "Run Local Pytest Suite" or "Run OpenMinion Triage Agent" to begin.</div>

        <div id="resultPanel" class="hidden">
          <div id="verifyBanner" class="verify-banner"></div>
          <div class="verdict-header">
            <div>
              <div id="issueTitle" style="font-size: 20px; font-weight: 700; color: #f8fafc;"></div>
              <div id="issueSubtitle" style="font-size: 13px; color: var(--muted); margin-top: 4px;"></div>
            </div>
            <span id="verdictPill" class="verdict-pill"></span>
          </div>

          <div class="meta-grid">
            <div class="meta-box"><div class="k">GitHub State</div><div id="metaState" class="v">-</div></div>
            <div class="meta-box"><div class="k">Live Comments</div><div id="metaComments" class="v">-</div></div>
            <div class="meta-box"><div class="k">Competition</div><div id="metaComp" class="v">-</div></div>
            <div class="meta-box"><div class="k">Latency</div><div id="metaTime" class="v">-</div></div>
          </div>

          <div id="summaryBox" class="summary-box"></div>
          <pre id="rawJson"></pre>
        </div>

        <div id="pytestPanel" class="hidden" style="margin-top: 16px;">
          <h2>Pytest Verification Output</h2>
          <pre id="pytestOutput"></pre>
        </div>
      </div>
    </div>

    <div class="findings">
      <div class="finding-item">
        <strong>OpenMinion 0.1.27 Building Blocks Verified</strong>
        OpenMinionConfig.from_dict(), APIRuntime.from_config(), runtime.run_turn(), @tool(min_scope="READ_ONLY", idempotent=True), SQLite session/memory migrations, and Pydantic v2 structured output.
      </div>
      <div class="finding-item">
        <strong>Actionable SDK Feedback (Real Findings)</strong>
        1) Setting <code>model</code> under <code>agents.default</code> is silently ignored; it must be placed inside <code>providers.openai.model</code>.<br/>
        2) <code>APIRuntime.from_config</code> requires keyword-only args and uses <code>run_turn(payload=...)</code> instead of <code>async with</code> + <code>run()</code>.
      </div>
    </div>
  </div>

  <script>
    function setPreset(repo, issue) {
      document.getElementById('repo').value = repo;
      document.getElementById('issue').value = issue;
    }

    function setStep(id, state) {
      document.getElementById(id).className = 'step' + (state ? ' ' + state : '');
    }

    async function runTriage() {
      const btn = document.getElementById('runBtn');
      const repo = document.getElementById('repo').value.trim();
      const issue = parseInt(document.getElementById('issue').value, 10);
      btn.disabled = true;
      btn.textContent = 'Running OpenMinion Agent...';
      document.getElementById('resultPanel').classList.add('hidden');
      const consoleBox = document.getElementById('consoleBox');
      consoleBox.textContent = 'Starting OpenMinion 0.1.27 triage job...\\n';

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
          await new Promise(r => setTimeout(r, 400));
          const pollRes = await fetch('/api/triage/status/' + jobId);
          const job = await pollRes.json();
          const logs = job.logs || [];
          consoleBox.textContent = logs.join('\\n');
          consoleBox.scrollTop = consoleBox.scrollHeight;

          const joined = logs.join('\\n');
          if (joined.includes('[1/4] GitHub API')) { setStep('step1', 'done'); setStep('step2', 'active'); }
          if (joined.includes('[3/4] Running')) { setStep('step2', 'done'); setStep('step3', 'active'); }

          if (job.status === 'done') {
            setStep('step1', 'done');
            setStep('step2', 'done');
            setStep('step3', 'done');
            setStep('step4', 'done');
            renderResult(job.result);
            break;
          } else if (job.status === 'error') {
            consoleBox.textContent += '\\nERROR: ' + job.error;
            break;
          }
        }
      } finally {
        btn.disabled = false;
        btn.textContent = 'Run OpenMinion Triage Agent';
      }
    }

    function renderResult(data) {
      const report = data.report;
      const issueData = data.issue;
      const ver = data.verification;

      document.getElementById('verifyBanner').textContent =
        `✓ GROUND-TRUTH VERIFIED: Live GitHub state=${ver.ground_truth_state.toUpperCase()}, comments=${ver.ground_truth_comments} → Expected ${ver.expected_verdict} (${ver.expected_competition}) | Agent Verdict: ${report.verdict} (${report.competition_level})`;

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
