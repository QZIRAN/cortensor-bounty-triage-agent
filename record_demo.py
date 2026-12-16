"""Real-time, unedited 1920x1080 continuous demo recorder for Cortensor Hackathon #5."""

from __future__ import annotations

import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from web import TriageHandler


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

            # 0:00 - 0:06: Dashboard overview & problem statement
            page.wait_for_timeout(6000)

            # 0:06 - 0:13: Run live pytest suite (3/3 PASSED)
            page.click("#testBtn")
            page.wait_for_selector("#pytestPanel:not(.hidden)", timeout=30000)
            page.wait_for_timeout(5000)

            # 0:13 - 0:20: Trigger live OpenMinion 0.1.27 triage on Feel-ix-343/markdown-oxide #274
            page.click("#runBtn")
            page.wait_for_timeout(6500)

            # 0:20 - 0:34: While live inference runs (sticky timer visible), showcase Tab 2 (25% SDK Bug Evidence)
            page.click("#tabBtnFindings")
            page.wait_for_timeout(13500)

            # 0:34 - 0:46: Showcase Tab 3 (Cortensor Ecosystem & Builder Workflow)
            page.click("#tabBtnEcosystem")
            page.wait_for_timeout(12000)

            # 0:46 - end: Return to Tab 1 for real-time completion & verified verdict
            page.click("#tabBtnLive")
            page.wait_for_selector("#resultPanel:not(.hidden)", timeout=180000)

            # Ensure total video is at least 65 seconds and judges have time to read verdict + JSON
            elapsed = time.perf_counter() - t_start
            remaining = max(12.0, 68.0 - elapsed)
            page.wait_for_timeout(int(remaining * 1000))

            raw_webm = Path(page.video.path())
            context.close()
            browser.close()
    finally:
        server.shutdown()

    if not raw_webm or not raw_webm.exists():
        raise RuntimeError("Playwright failed to save raw video.")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_mp4 = out_dir / "cortensor-bounty-triage-live-1080p.mp4"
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
    print(f"LIVE_1080P_MP4_SAVED: {out_mp4.resolve()} ({out_mp4.stat().st_size} bytes, ~{total_dur}s)")


if __name__ == "__main__":
    main()
