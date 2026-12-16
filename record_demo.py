"""Automated 100% English-only demo video recorder using Playwright."""

from __future__ import annotations

import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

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

    video_path: Path | None = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-proxy-server"])
            context = browser.new_context(
                viewport={"width": 1280, "height": 720},
                record_video_dir=str(out_dir),
                record_video_size={"width": 1280, "height": 720},
            )
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_selector("#testBtn", timeout=15000)
            page.wait_for_timeout(2500)

            # 1. Run local pytest suite
            page.click("#testBtn")
            page.wait_for_selector("#pytestPanel:not(.hidden)", timeout=30000)
            page.wait_for_timeout(3000)

            # 2. Run live OpenMinion triage on openminion/openminion #1
            page.click("#runBtn")
            page.wait_for_selector("#resultPanel:not(.hidden)", timeout=180000)
            page.wait_for_timeout(4000)

            # 3. Scroll smoothly to highlight JSON output and SDK findings
            page.evaluate("window.scrollTo({ top: 320, behavior: 'smooth' })")
            page.wait_for_timeout(5000)

            raw_video = page.video.path()
            context.close()
            browser.close()
            video_path = Path(raw_video)
    finally:
        server.shutdown()

    if video_path and video_path.exists():
        final_path = out_dir / "cortensor-bounty-triage-demo.webm"
        if final_path.exists():
            final_path.unlink()
        video_path.rename(final_path)
        print(f"DEMO_VIDEO_SAVED: {final_path.resolve()} ({final_path.stat().st_size} bytes)")
    else:
        raise RuntimeError("Failed to record demo video.")


if __name__ == "__main__":
    main()
