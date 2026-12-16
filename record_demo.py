"""Automated 1080p H.264 MP4 Demo Recorder (100% English, crisp text, zero dead air)."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from web import TriageHandler


def snap(page, frames_dir: Path, idx: int, hold_seconds: float, fps: int = 10) -> int:
    """Capture a lossless 1920x1080 PNG frame and duplicate it for hold_seconds."""
    base = frames_dir / f"raw_{idx:04d}.png"
    page.screenshot(path=str(base))
    count = max(1, int(round(hold_seconds * fps)))
    for _ in range(count):
        dst = frames_dir / f"frame_{idx:05d}.png"
        shutil.copyfile(base, dst)
        idx += 1
    base.unlink()
    return idx


def main() -> None:
    out_dir = Path("demo_video")
    frames_dir = out_dir / "_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    server = ThreadingHTTPServer(("127.0.0.1", 0), TriageHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.5)

    fps = 10
    idx = 0
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-proxy-server"])
            context = browser.new_context(viewport={"width": 1920, "height": 1080})
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_selector("#testBtn", timeout=15000)

            # Scene 1: Clean dashboard overview (3s)
            idx = snap(page, frames_dir, idx, hold_seconds=3.0, fps=fps)

            # Scene 2: Run local pytest suite (4s)
            page.click("#testBtn")
            page.wait_for_selector("#pytestPanel:not(.hidden)", timeout=30000)
            idx = snap(page, frames_dir, idx, hold_seconds=4.0, fps=fps)

            # Scene 3: Click Run OpenMinion Triage Agent on Feel-ix-343/markdown-oxide #274
            page.click("#runBtn")
            page.wait_for_timeout(1500)
            idx = snap(page, frames_dir, idx, hold_seconds=2.0, fps=fps)

            # Capture live progress update as GitHub API & OpenMinion boot
            page.wait_for_timeout(3000)
            idx = snap(page, frames_dir, idx, hold_seconds=2.5, fps=fps)

            # Wait for real OpenMinion LLM inference to complete (no dead air recorded!)
            page.wait_for_selector("#resultPanel:not(.hidden)", timeout=180000)
            page.wait_for_timeout(500)

            # Scene 4: Show Ground-Truth Verified Verdict Card + Live Logs (8s)
            idx = snap(page, frames_dir, idx, hold_seconds=8.0, fps=fps)

            # Scene 5: Smooth scroll down to show Raw JSON + Pytest + SDK Findings (7s)
            for y in (120, 240, 360, 480):
                page.evaluate(f"window.scrollTo(0, {y})")
                idx = snap(page, frames_dir, idx, hold_seconds=0.3, fps=fps)
            idx = snap(page, frames_dir, idx, hold_seconds=7.0, fps=fps)

            context.close()
            browser.close()
    finally:
        server.shutdown()

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_mp4 = out_dir / "cortensor-bounty-triage-demo-1080p.mp4"
    if out_mp4.exists():
        out_mp4.unlink()

    cmd = [
        ffmpeg,
        "-y",
        "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%05d.png"),
        "-c:v", "libx264",
        "-preset", "slow",
        "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    shutil.rmtree(frames_dir, ignore_errors=True)
    print(f"DEMO_MP4_SAVED: {out_mp4.resolve()} ({out_mp4.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
