"""Inicializa a aplicação ao vivo, valida o servidor HTTP e captura screenshots reais das telas para o relatório."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parent.parent
EVID_DIR = ROOT / "docs" / "evidencias"
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def find_browser() -> Path:
    if EDGE_PATH.exists():
        return EDGE_PATH
    if CHROME_PATH.exists():
        return CHROME_PATH
    raise FileNotFoundError("Nenhum navegador Chromium (Edge/Chrome) encontrado para captura headless.")


def wait_for_server(url: str, timeout_s: float = 20.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=1.5)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.4)
    raise RuntimeError(f"Servidor não respondeu em {url} dentro de {timeout_s}s.")


def capture_screenshots() -> None:
    EVID_DIR.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    port = 8765
    base_url = f"http://127.0.0.1:{port}"

    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        wait_for_server(f"{base_url}/api/v1/health")
        print("Servidor FastAPI ativo em", base_url)

        targets = [
            ("screen_chat.png", f"{base_url}/?tab=chat&preload=1&focus=1", "1440,980"),
            ("screen_kb.png", f"{base_url}/?tab=kb", "1440,920"),
            ("screen_automation.png", f"{base_url}/?tab=automation", "1440,960"),
            ("screen_observability.png", f"{base_url}/?tab=observability", "1440,960"),
            ("screen_swagger.png", f"{base_url}/docs", "1440,900"),
        ]

        for filename, url, win_size in targets:
            out_file = EVID_DIR / filename
            cmd = [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-sandbox",
                f"--window-size={win_size}",
                "--virtual-time-budget=4000",
                f"--screenshot={out_file}",
                url,
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"Screenshot capturado: {out_file.name} ({out_file.stat().st_size} bytes)")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        print("Servidor encerrado com segurança.")


if __name__ == "__main__":
    capture_screenshots()
