"""Desktop launcher for Football Intelligence & Probability Engine (PC).

Starts the local Streamlit server on a free port, waits until it answers,
then opens the app in a native window via pywebview when available
(falls back to the default browser). Works from source:

    pip install pywebview        # optional, for the native window
    python desktop/launcher.py
    python desktop/launcher.py --browser    # force browser window
    python desktop/launcher.py --smoke      # start, verify HTTP 200, exit

When packaged with PyInstaller (see football_intelligence.spec) the same
file becomes the FootballIntelligence executable.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller bundle
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _streamlit_entry() -> int | None:
    """Frozen-exe re-invocation: a PyInstaller exe cannot run
    `python -m streamlit` (it would restart the launcher instead), so the
    launcher spawns itself with a hidden token and this branch hands the
    remaining argv to Streamlit's own CLI entry point."""
    if getattr(sys, "frozen", False) and len(sys.argv) > 1 and sys.argv[1] == "__streamlit__":
        from streamlit.web.cli import main as streamlit_main
        sys.argv = [sys.argv[0]] + sys.argv[2:]
        streamlit_main()
        return 0
    return None


def start_server(root: Path, port: int, premium: bool = False) -> subprocess.Popen:
    if premium and not getattr(sys, "frozen", False):
        # Premium web app (FastAPI + custom frontend) instead of Streamlit.
        import os
        api_app = root / "api_server.py"
        if not api_app.exists():
            raise FileNotFoundError(f"api_server.py not found under {root}")
        env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1"}
        return subprocess.Popen([sys.executable, str(api_app)], cwd=str(root), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    app = root / "app.py"
    if not app.exists():
        raise FileNotFoundError(f"app.py not found under {root}")
    if getattr(sys, "frozen", False):
        # Inside a PyInstaller bundle Streamlit mis-detects development mode,
        # which rejects --server.port; force it off for the desktop build.
        cmd = [sys.executable, "__streamlit__", "run", str(app),
               "--server.port", str(port), "--server.headless", "true",
               "--server.address", "127.0.0.1", "--browser.gatherUsageStats", "false",
               "--global.developmentMode", "false"]
    else:
        cmd = [sys.executable, "-m", "streamlit", "run", str(app),
               "--server.port", str(port), "--server.headless", "true",
               "--server.address", "127.0.0.1", "--browser.gatherUsageStats", "false"]
    return subprocess.Popen(cmd, cwd=str(root),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_ready(port: int, timeout: float = 90.0) -> bool:
    urls = [f"http://127.0.0.1:{port}/_stcore/health", f"http://127.0.0.1:{port}/api/health"]
    deadline = time.time() + timeout
    while time.time() < deadline:
        for url in urls:
            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                pass
        time.sleep(1.0)
    return False


def main() -> int:
    entry = _streamlit_entry()
    if entry is not None:
        return entry
    parser = argparse.ArgumentParser(description="Football Intelligence desktop launcher")
    parser.add_argument("--browser", action="store_true", help="open in browser instead of native window")
    parser.add_argument("--premium", action="store_true",
                        help="serve the premium web app (api_server.py) instead of Streamlit (source mode only)")
    parser.add_argument("--smoke", action="store_true", help="start server, verify, shut down")
    parser.add_argument("--port", type=int, default=0, help="fixed port (0 = free port)")
    args = parser.parse_args()

    root = project_root()
    port = args.port or free_port()
    url = f"http://127.0.0.1:{port}"
    print(f"Starting Football Intelligence on {url} ...")
    proc = start_server(root, port, premium=args.premium)
    try:
        if not wait_ready(port):
            print("ERROR: server did not become ready in time.", file=sys.stderr)
            return 1
        print(f"Server ready: {url}")
        if args.smoke:
            print("SMOKE TEST PASSED")
            return 0
        if not args.browser:
            try:
                import webview  # pywebview, optional
                webview.create_window("Football Intelligence & Probability Engine",
                                      url, width=1280, height=850)
                webview.start()
                return 0
            except ImportError:
                print("pywebview not installed — opening in your default browser. "
                      "Install it with: pip install pywebview")
        import webbrowser
        webbrowser.open(url)
        print("Browser opened. Close this window (Ctrl+C) to stop the app.")
        try:
            proc.wait()
        except KeyboardInterrupt:
            pass
        return 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
