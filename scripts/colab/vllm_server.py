"""Avvia e ferma un server vLLM compatibile OpenAI sulla VM (stessa interfaccia che userà il codice C#)."""
import os
import signal
import subprocess
import time
import urllib.request

PORT = 8000
BASE_URL = f"http://127.0.0.1:{PORT}/v1"


def start(model, extra_args=(), log_path="/content/out/vllm.log", timeout=1800):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    cmd = ["vllm", "serve", model, "--port", str(PORT), "--served-model-name", "m",
           "--gpu-memory-utilization", "0.90", *extra_args]
    log = open(log_path, "a")
    log.write(f"\n===== {time.strftime('%H:%M:%S')} {' '.join(cmd)}\n")
    log.flush()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"vLLM terminato con codice {proc.returncode}: vedi {log_path}")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)
            print(f"vLLM pronto per {model} in {time.time() - t0:.0f}s", flush=True)
            return proc
        except Exception:
            time.sleep(5)
    stop(proc)
    raise TimeoutError(f"vLLM non pronto dopo {timeout}s per {model}")


def stop(proc):
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(60)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
    time.sleep(5)  # lascia liberare la memoria della GPU
