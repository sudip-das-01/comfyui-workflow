from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any


def _tail_log_file(path: Path | None, *, max_chars: int = 4000) -> str:
    if path is None or not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        return ""
    if len(text) > max_chars:
        return "…" + text[-max_chars:]
    return text


def pick_free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def write_extra_model_paths_yaml(path: Path, comfy_models_parent: Path) -> None:
    """Point ComfyUI at a tree that contains models/checkpoints (see ComfyUI utils/extra_config)."""
    path.write_text(
        f"""workflow_runner:\n"""
        f"""  base_path: {comfy_models_parent.resolve()}\n"""
        f"""  is_default: true\n"""
        f"""  checkpoints: models/checkpoints\n""",
        encoding="utf-8",
    )


class ComfySubprocessServer:
    def __init__(
        self,
        comfy_root: Path,
        input_dir: Path,
        output_dir: Path,
        extra_model_paths_yaml: Path,
        port: int,
        *,
        use_cpu: bool = False,
        log_file: Path | None = None,
    ) -> None:
        self.port = port
        self._log_fp = None
        self._log_file_path = log_file
        cmd: list[str] = [
            sys.executable,
            "main.py",
            "--listen",
            "127.0.0.1",
            "--port",
            str(port),
            "--input-directory",
            str(input_dir.resolve()),
            "--output-directory",
            str(output_dir.resolve()),
            "--disable-auto-launch",
            "--dont-print-server",
            "--database-url",
            "sqlite:///:memory:",
            "--extra-model-paths-config",
            str(extra_model_paths_yaml.resolve()),
        ]
        if use_cpu:
            cmd.insert(2, "--cpu")
        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            self._log_fp = open(log_file, "a", encoding="utf-8", buffering=1)
            stdout = self._log_fp
            stderr = subprocess.STDOUT
        else:
            stdout = subprocess.DEVNULL
            stderr = subprocess.DEVNULL
        try:
            self._proc = subprocess.Popen(
                cmd,
                cwd=str(comfy_root.resolve()),
                stdout=stdout,
                stderr=stderr,
            )
        except Exception:
            if self._log_fp is not None:
                self._log_fp.close()
                self._log_fp = None
            raise

    def wait_ready(self, timeout: float = 240.0) -> None:
        deadline = time.time() + timeout
        url = f"http://127.0.0.1:{self.port}/system_stats"
        while time.time() < deadline:
            if self._proc.poll() is not None:
                if self._log_fp is not None:
                    self._log_fp.flush()
                tail = _tail_log_file(self._log_file_path)
                msg = "ComfyUI process exited during startup"
                if tail:
                    msg = f"{msg} — last log output:\n{tail}"
                raise RuntimeError(msg)
            try:
                with urllib.request.urlopen(url, timeout=2) as r:
                    if r.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError, ConnectionResetError):
                time.sleep(0.75)
        raise TimeoutError(f"ComfyUI did not become ready on port {self.port}")

    def stop(self) -> None:
        if self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._log_fp is not None:
            self._log_fp.close()
            self._log_fp = None


def queue_prompt_and_wait(
    port: int,
    prompt: dict[str, Any],
    timeout: float = 600.0,
) -> str:
    import websocket

    client_id = str(uuid.uuid4())
    ws = websocket.WebSocket()
    ws.connect(f"ws://127.0.0.1:{port}/ws?clientId={client_id}")
    payload = json.dumps({"prompt": prompt, "client_id": client_id}).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            err_obj = json.loads(err_body) if err_body.strip() else {}
            detail = json.dumps(err_obj, indent=2, default=str) if err_obj else err_body
        except json.JSONDecodeError:
            detail = err_body
        raise RuntimeError(
            f"ComfyUI /prompt HTTP {e.code} ({e.reason}): {detail}"
        ) from e
    prompt_id = body["prompt_id"]

    deadline = time.time() + timeout
    while time.time() < deadline:
        out = ws.recv()
        if not isinstance(out, str):
            continue
        message = json.loads(out)
        if message.get("type") == "execution_error":
            data = message.get("data")
            if isinstance(data, (dict, list)):
                detail = json.dumps(data, indent=2, default=str)
            else:
                detail = str(data)
            raise RuntimeError(f"ComfyUI execution_error: {detail}")
        if message.get("type") != "executing":
            continue
        data = message.get("data") or {}
        if data.get("prompt_id") != prompt_id:
            continue
        if data.get("node") is None:
            break
    else:
        raise TimeoutError("Timed out waiting for workflow completion")

    ws.close()
    return prompt_id


def history_outputs(port: int, prompt_id: str) -> dict[str, Any]:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/history/{prompt_id}") as r:
        h = json.loads(r.read().decode("utf-8"))
    return h[prompt_id]
