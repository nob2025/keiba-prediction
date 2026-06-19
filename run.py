"""
競馬予測アプリ スタンドアロン起動スクリプト

使い方:
  backend/.venv/Scripts/python.exe run.py
"""
import sys
import socket
import threading
import time
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))

PORT = 8765  # 他アプリと競合しない固定ポート


def _wait_for_server(timeout: float = 10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.create_connection(("127.0.0.1", PORT), timeout=0.3)
            s.close()
            return True
        except OSError:
            time.sleep(0.15)
    return False


def _start_server():
    import uvicorn
    from app.main import app
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


def main():
    # バックグラウンドで FastAPI 起動
    t = threading.Thread(target=_start_server, daemon=True)
    t.start()

    print("サーバー起動中...", end="", flush=True)
    if not _wait_for_server():
        print("\nエラー: サーバーが起動しませんでした")
        sys.exit(1)
    print(" OK")

    # ネイティブウィンドウで表示
    import webview
    webview.create_window(
        title="🏇 競馬予測アプリ",
        url=f"http://localhost:{PORT}",
        width=1280,
        height=820,
        resizable=True,
        min_size=(800, 600),
    )
    webview.start()


if __name__ == "__main__":
    main()
