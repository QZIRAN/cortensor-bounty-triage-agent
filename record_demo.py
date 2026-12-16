"""Smooth, continuous, real-time unedited 1920x1080 demo recorder."""

from __future__ import annotations

import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from web import TriageHandler


def smooth_scroll(page, target_y: int, steps: int = 20, step_ms: int = 35) -> None:
    """Smoothly animate vertical scroll like a real human presenter."""
    current_y = page.evaluate("window.scrollY")
    for i in range(1, steps + 1):
        y = int(current_y + (target_y - current_y) * (i / steps))
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(step_ms)


def main() -> None:
    out_dir = Path("demo_video")
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("*.webm"):
        old.unlink()

    server = ThreadingHTTPServer(("127.0.0.1", 0), TriageHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.5)

    raw_webm: Path | None = None
    t_start = time.perf_counter()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-proxy-server"])
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                record_video_dir=str(out_dir),
                record_video_size={"width": 1920, "height": 1080},
            )
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_selector("#testBtn", timeout=15000)

            # 0:00 - 0:04: Clean hero intro
            page.wait_for_timeout(4000)

            # 0:04 - 0:11: Run live pytest suite
            page.click("#testBtn")
            page.wait_for_selector("#pytestPanel:not(.hidden)", timeout=30000)
            page.wait_for_timeout(4000)

            # 0:11 - 0:15: Visually type target repo & issue like a real user
            page.fill("#repo", "")
            page.type("#repo", "Feel-ix-343/markdown-oxide", delay=35)
            page.fill("#issue", "")
            page.type("#issue", "274", delay=60)
            page.wait_for_timeout(800)

            # 0:15 - 0:23: Click Run Live OpenMinion Triage Agent & watch live console logs
            page.click("#runBtn")
            page.wait_for_timeout(7500)

            # 0:23 - 0:43: Smoothly scroll down to show real Python SDK code, 2 real Bug Findings & GitHub CLI usage
            smooth_scroll(page, 620, steps=24, step_ms=35)
            page.wait_for_timeout(16000)

            # 0:43 - 0:46: Smoothly scroll back up to watch live completion
            smooth_scroll(page, 0, steps=24, step_ms=35)

            # Wait for real OpenMinion run_turn() to complete
            page.wait_for_selector("#resultPanel:not(.hidden)", timeout=180000)
            page.wait_for_timeout(6000)

            # Smoothly scroll to highlight Competing Submissions Evidence Table + Pydantic JSON
            smooth_scroll(page, 380, steps=20, step_ms=35)

            # Ensure total video is comfortably >= 65 seconds
            elapsed = time.perf_counter() - t_start
            remaining = max(10.0, 68.0 - elapsed)
            page.wait_for_timeout(int(remaining * 1000))

            raw_webm = Path(page.video.path())
            context.close()
            browser.close()
    finally:
        server.shutdown()

    if not raw_webm or not raw_webm.exists():
        raise RuntimeError("Playwright failed to save raw video.")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_mp4 = out_dir / "cortensor-bounty-triage-final-1080p.mp4"
    if out_mp4.exists():
        out_mp4.unlink()

    cmd = [
        ffmpeg,
        "-y",
        "-i", str(raw_webm),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    raw_webm.unlink(missing_ok=True)
    total_dur = round(time.perf_counter() - t_start, 1)
    print(f"FINAL_1080P_MP4_SAVED: {out_mp4.resolve()} ({out_mp4.stat().st_size} bytes, ~{total_dur}s)")


if __name__ == "__main__":
    main()
