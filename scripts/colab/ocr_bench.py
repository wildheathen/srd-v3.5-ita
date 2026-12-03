"""Prova OCR sulla VM: ogni modello visivo legge le pagine campione tramite un server vLLM compatibile OpenAI.

Per ogni modello e pagina scrive /content/out/ocr/<modello>/<book>_p<NNN>.json e .md.
Le pagine già fatte si saltano (ripresa dopo un'interruzione).

Uso sulla VM: python /content/cb/ocr_bench.py [--models chandra,lighton,mineru] [--pages /content/pages]
"""
import argparse
import base64
import io
import json
import re
import sys
import time
import traceback
from datetime import date
from pathlib import Path

from openai import OpenAI
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vllm_server  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path("/content/out/ocr")


def b64png(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def chat(client, img, prompt, max_tokens, temperature, top_p, extra=None):
    content = [{"type": "image_url", "image_url": {"url": b64png(img)}}]
    if prompt:
        content.append({"type": "text", "text": prompt})
    r = client.chat.completions.create(model="m", messages=[{"role": "user", "content": content}],
                                       max_tokens=max_tokens, temperature=temperature, top_p=top_p,
                                       extra_body=extra or {})
    return r.choices[0].message.content or "", r.usage.completion_tokens, r.choices[0].finish_reason


# --- un adattatore per modello: (immagine) -> (markdown, uscita grezza, token, finish_reason)

def run_chandra(client, img):
    from chandra.model.util import scale_to_fit
    from chandra.output import parse_markdown
    from chandra.prompts import PROMPT_MAPPING
    raw, tok, fin = chat(client, scale_to_fit(img), PROMPT_MAPPING["ocr_layout"], 12000, 0.0, 0.1)
    return parse_markdown(raw), raw, tok, fin


def run_lighton(client, img):
    img = img.copy()
    img.thumbnail((2048, 2048))
    raw, tok, fin = chat(client, img, "", 8000, 0.2, 0.9)
    return raw, raw, tok, fin


def run_mineru(client, img):
    from mineru_vl_utils import MinerUClient
    mc = MinerUClient(backend="http-client", server_url=f"http://127.0.0.1:{vllm_server.PORT}",
                      isolate_block_errors=True)
    blocks = mc.two_step_extract(img)
    parts = []
    for b in blocks:
        b = b if isinstance(b, dict) else getattr(b, "__dict__", {"content": str(b)})
        if b.get("content"):
            parts.append(b["content"])
    return "\n\n".join(parts), json.dumps(blocks, ensure_ascii=False, default=str), None, None


MODELS = {
    "chandra": {"hf": "datalab-to/chandra-ocr-2", "run": run_chandra,
                "args": ["--max-model-len", "32768", "--max-num-seqs", "8"]},
    "lighton": {"hf": "lightonai/LightOnOCR-3-4B", "run": run_lighton,
                "args": ["--trust-remote-code", "--max-model-len", "16384",
                         "--default-chat-template-kwargs", '{"enable_thinking": false}']},
    "mineru": {"hf": "opendatalab/MinerU2.5-Pro-2605-1.2B", "run": run_mineru,
               # senza MinerULogitsProcessor (anti-ripetizione): richiede vLLM < 0.31
               "args": ["--max-model-len", "8192"]},  # 8192 = limite del modello
}


def find_tables(md):
    html = re.findall(r"<table.*?</table>", md, re.S | re.I)
    mdt = re.findall(r"(?:^\|.*\|\s*\n){2,}", md, re.M)
    return html + mdt


def guess_printed_page(md):
    """Numero stampato: una riga finale o iniziale fatta solo di cifre (da verificare a mano)."""
    lines = [l.strip(" #*_") for l in md.strip().splitlines() if l.strip()]
    for l in lines[-3:] + lines[:2]:
        if re.fullmatch(r"\d{1,3}", l):
            return int(l)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="chandra,lighton,mineru")
    ap.add_argument("--pages", default="/content/pages")
    a = ap.parse_args()
    pages = json.loads((HERE / "pages.json").read_text(encoding="utf-8"))
    client = OpenAI(base_url=vllm_server.BASE_URL, api_key="x", timeout=900)
    for key in a.models.split(","):
        cfg = MODELS[key]
        outdir = OUT / key
        outdir.mkdir(parents=True, exist_ok=True)
        todo = [p for p in pages if not (outdir / f"{p['book_id']}_p{p['page_pdf']:03d}.json").exists()]
        if not todo:
            print(f"[{key}] già fatto, salto", flush=True)
            continue
        t_load = time.time()
        try:
            proc = vllm_server.start(cfg["hf"], cfg["args"])
        except Exception as e:
            print(f"[{key}] AVVIO FALLITO: {e}", flush=True)
            continue
        load_s = time.time() - t_load
        try:
            for p in todo:
                name = f"{p['book_id']}_p{p['page_pdf']:03d}"
                img = Image.open(Path(a.pages) / f"{name}.png").convert("RGB")
                t0 = time.time()
                try:
                    md, raw, tok, fin = cfg["run"](client, img)
                    err = None
                except Exception:
                    md, raw, tok, fin, err = "", "", None, None, traceback.format_exc()
                rec = {
                    "book_id": p["book_id"], "book_it": p["book_it"], "page_pdf": p["page_pdf"],
                    "page_printed": guess_printed_page(md), "language": "it",
                    "model": cfg["hf"], "engine": "vllm", "date": date.today().isoformat(),
                    "seconds": round(time.time() - t0, 1), "model_load_seconds": round(load_s, 1),
                    "output_tokens": tok, "finish_reason": fin, "error": err,
                    "text_raw": md, "tables": find_tables(md), "raw_output": raw,
                }
                (outdir / f"{name}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
                (outdir / f"{name}.md").write_text(md, encoding="utf-8")
                print(f"[{key}] {name}: {rec['seconds']}s, {len(md)} caratteri, {len(rec['tables'])} tabelle"
                      + (f", ERRORE {err.splitlines()[-1]}" if err else ""), flush=True)
        finally:
            vllm_server.stop(proc)


if __name__ == "__main__":
    main()
