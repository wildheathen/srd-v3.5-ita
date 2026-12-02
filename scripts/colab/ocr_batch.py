"""OCR a lotti di manuali interi con Chandra OCR 2 (server vLLM), molte pagine in parallelo.

Per ogni manuale: rende ogni pagina (lato lungo 2400 px), la manda al modello e scrive
<out>/<book_id>/pNNN.json e .md. Le pagine già fatte si saltano (ripresa).
Una pagina è `problema` se l'uscita è troncata (finish_reason=length) o ha righe ripetute.

Uso: python ocr_batch.py <out> <book_id>=<pdf> [<book_id>=<pdf> ...] [--lang it] [--workers 24]
"""
import argparse
import base64
import io
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pymupdf
from openai import OpenAI
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vllm_server  # noqa: E402

MODEL = "datalab-to/chandra-ocr-2"


def render(pdf, i, long_edge=2400):
    doc = pymupdf.open(pdf)
    page = doc[i]
    zoom = long_edge / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def repeated(md):
    """Ripetizione anomala (il modello in loop). Le tabelle si escludono: celle uguali ('+2', '—') sono normali."""
    text = re.sub(r"<table.*?</table>", " ", md, flags=re.S | re.I)
    text = re.sub(r"(?m)^\|.*\|\s*$", " ", text)  # tabelle markdown
    lines = Counter(l.strip() for l in text.splitlines() if len(l.strip()) > 12)
    parts = Counter(p.strip() for p in re.split(r"[,;]", text) if len(p.strip()) > 15)
    long_rep = max((c for l, c in lines.items() if len(l) > 25), default=0)
    short_rep = max(lines.values(), default=0)
    return long_rep >= 4 or short_rep >= 6 or max(parts.values(), default=0) >= 8


def guess_printed(md):
    lines = [l.strip(" #*_") for l in md.strip().splitlines() if l.strip()]
    for l in lines[-3:] + lines[:2]:
        if re.fullmatch(r"\d{1,3}", l):
            return int(l)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("books", nargs="+")
    ap.add_argument("--lang", default="it")
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    from chandra.model.util import scale_to_fit
    from chandra.output import parse_markdown
    from chandra.prompts import PROMPT_MAPPING
    prompt = PROMPT_MAPPING["ocr_layout"]

    proc = vllm_server.start(MODEL, ["--max-model-len", "32768", "--max-num-seqs", str(a.workers)])
    client = OpenAI(base_url=vllm_server.BASE_URL, api_key="x", timeout=1200)

    def one(job):
        book, pdf, i, outdir = job
        t0 = time.time()
        err, md, raw, tok, fin = None, "", "", None, None
        try:
            img = scale_to_fit(render(pdf, i))
            buf = io.BytesIO(); img.save(buf, format="PNG")
            url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            r = client.chat.completions.create(
                model="m", max_tokens=12000, temperature=0.0, top_p=0.1,
                messages=[{"role": "user", "content": [{"type": "image_url", "image_url": {"url": url}},
                                                         {"type": "text", "text": prompt}]}])
            raw = r.choices[0].message.content or ""
            tok, fin = r.usage.completion_tokens, r.choices[0].finish_reason
            md = parse_markdown(raw)
        except Exception as e:
            err = repr(e)
        flags = [f for f, c in [("troncata", fin == "length"), ("ripetizioni", repeated(md)),
                                ("vuota", not md.strip()), ("errore", err)] if c]
        rec = {"book_id": book, "page_pdf": i, "page_printed": guess_printed(md), "language": a.lang,
               "model": MODEL, "engine": "vllm", "date": date.today().isoformat(),
               "stato": "problema" if flags else "letta", "flags": flags,
               "seconds": round(time.time() - t0, 1), "output_tokens": tok, "finish_reason": fin, "error": err,
               "text_raw": md, "raw_output": raw}
        (outdir / f"p{i:03d}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        (outdir / f"p{i:03d}.md").write_text(md, encoding="utf-8")
        return flags

    try:
        for spec in a.books:
            book, pdf = spec.split("=", 1)
            outdir = Path(a.out) / book
            outdir.mkdir(parents=True, exist_ok=True)
            n = pymupdf.open(pdf).page_count
            todo = [(book, pdf, i, outdir) for i in range(n) if not (outdir / f"p{i:03d}.json").exists()]
            t0, done, prob = time.time(), 0, 0
            print(f"[{book}] {n} pagine, da fare {len(todo)}", flush=True)
            with ThreadPoolExecutor(a.workers) as ex:
                for flags in ex.map(one, todo):
                    done += 1
                    prob += bool(flags)
                    if done % 25 == 0 or done == len(todo):
                        el = time.time() - t0
                        print(f"[{book}] {done}/{len(todo)} in {el:.0f}s ({done / el:.2f} pag/s), problemi {prob}", flush=True)
            print(f"[{book}] FINE", flush=True)
    finally:
        vllm_server.stop(proc)


if __name__ == "__main__":
    main()
