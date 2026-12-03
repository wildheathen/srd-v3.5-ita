"""Confronto di modelli OCR (chandra-ocr-2 contro OXR-1.0) su pagine con testo di riferimento.

Inglese: pagine di PDF digitali, rese come immagine; il riferimento è il testo estratto dal PDF.
Italiano: pagine scansionate del Manuale del Giocatore; senza riferimento, si misura l'accordo tra i modelli.

  python ocr_compare.py prepare --out /content/ocrcmp           # immagini + riferimenti
  python ocr_compare.py run --engine chandra --out /content/ocrcmp   # avvia vLLM da solo
  python ocr_compare.py run --engine oxr --url http://127.0.0.1:8080/v1 --out /content/ocrcmp      # solo modello, pagina intera
  python ocr_compare.py run --engine oxrfull --url http://127.0.0.1:8000 --out /content/ocrcmp      # catena completa (impaginazione + modello), come la demo
  python ocr_compare.py score --out /content/ocrcmp
Tabelle: prepare-tables sceglie pagine con tabelle nei PDF digitali (riferimento: celle da PyMuPDF find_tables),
poi run come sopra e score-tables: quanto testo delle celle finisce in una tabella, e quante celle sono separate giuste.
Le parti senza rete e senza GPU (normalizzazione, punteggi, scelta delle pagine) sono provate in tests/.
"""
import argparse
import base64
import io
import json
import random
import re
import sys
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVE = "/content/drive/MyDrive/Progetto MCP D&D"
EN_BOOKS = {  # PDF digitali (testo estraibile): riferimento esatto
    "CAr": f"{DRIVE}/pdf-en/archive-org/originali/D&D 3.5 - Complete Arcane.pdf",
    "MIC": f"{DRIVE}/pdf-en/archive-org/originali/D&D - 3.5 - Magic Item Compendium.pdf",
    "PH": f"{DRIVE}/pdf-en/archive-org/originali/D&D 3.5 - Player's Handbook (Premium Edition).pdf",
}
IT_BOOK = ("PHit", f"{DRIVE}/pdf/D&D.3.5e.-.ITA].-.Manuale.Base.I.v3.5.-.Manuale.del.Giocatore.(ocr).pdf")
PROMPT_OXR = "Recognize the whole page content of the image."


# ── Parti pure (provate nei test) ────────────────────────────────────────

def normalize(text):
    """Testo confrontabile: niente markup, immagini, sillabazione a fine riga; minuscolo; solo parole."""
    text = unicodedata.normalize("NFKC", text or "")              # legature dei PDF: "ﬁ" -> "fi"
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)          # immagini markdown
    t = re.sub(r"<[^>]+>", " ", t)                           # tag HTML (tabelle comprese)
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)             # judg-\nment -> judgment
    t = re.sub(r"[*_#|`>]+", " ", t)                         # markdown
    return re.findall(r"\w+", t.lower())


def word_f1(ref, hyp):
    a, b = Counter(ref), Counter(hyp)
    common = sum((a & b).values())
    if not common:
        return 0.0
    p, r = common / sum(b.values()), common / sum(a.values())
    return 2 * p * r / (p + r)


def order_ratio(ref, hyp):
    """Somiglianza che tiene conto dell'ordine delle parole (colonne lette male la abbassano)."""
    return SequenceMatcher(None, ref, hyp, autojunk=False).ratio()


def pick_pages(n_pages, k, seed, text_len, min_chars=800):
    """k pagine a caso (seme fisso) tra quelle con abbastanza testo, escluse le prime e le ultime 4."""
    cands = [i for i in range(4, n_pages - 4) if text_len(i) >= min_chars]
    rnd = random.Random(seed)
    return sorted(rnd.sample(cands, min(k, len(cands))))


def find_markdown(obj):
    """Il primo testo markdown in una risposta JSON di forma non nota (chiavi con 'markdown' o 'md')."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and k.lower() in ("markdown", "md", "content_markdown"):
                return v
        for v in obj.values():
            found = find_markdown(v)
            if found is not None:
                return found
    elif isinstance(obj, list):
        parts = [find_markdown(v) for v in obj]
        parts = [p for p in parts if p is not None]
        return "\n\n".join(parts) if parts else None
    return None


class _TableParser:
    """Tabelle HTML -> elenco di tabelle, ognuna elenco di righe di celle (testo)."""
    def __init__(self):
        from html.parser import HTMLParser
        outer = self
        self.tables, self._row, self._cell = [], None, None

        class P(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "table":
                    outer.tables.append([])
                elif tag == "tr" and outer.tables:
                    outer._row = []
                elif tag in ("td", "th") and outer._row is not None:
                    outer._cell = []

            def handle_endtag(self, tag):
                if tag in ("td", "th") and outer._cell is not None:
                    outer._row.append(" ".join(outer._cell).strip()); outer._cell = None
                elif tag == "tr" and outer._row is not None and outer.tables:
                    outer.tables[-1].append(outer._row); outer._row = None

            def handle_data(self, data):
                if outer._cell is not None:
                    outer._cell.append(data)
        self.parser = P()


def parse_tables(text):
    """Tabelle in un testo OCR: HTML (<table>) e markdown a barre (| a | b |)."""
    tp = _TableParser()
    tp.parser.feed(text or "")
    tables = [t for t in tp.tables if t]
    block = []
    for line in (text or "").splitlines() + [""]:
        if re.match(r"^\s*\|.*\|\s*$", line):
            if not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):  # riga separatrice |---|
                block.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif block:
            tables.append(block); block = []
    return tables


def table_scores(ref_tables, hyp_tables):
    """contenuto: parole delle celle di riferimento ritrovate nelle celle delle tabelle lette (richiamo);
    celle: unità di riferimento (una cella, o una riga dentro una cella fusa) uguali a una cella letta."""
    ref_words = Counter(w for t in ref_tables for r in t for c in r for w in normalize(c or ""))
    hyp_words = Counter(w for t in hyp_tables for r in t for c in r for w in normalize(c or ""))
    contenuto = sum((ref_words & hyp_words).values()) / sum(ref_words.values()) if ref_words else None
    units = [" ".join(normalize(u)) for t in ref_tables for r in t for c in r for u in (c or "").split("\n")]
    units = [u for u in units if u]
    hyp_cells = {" ".join(normalize(c)) for t in hyp_tables for r in t for c in r}
    celle = sum(u in hyp_cells for u in units) / len(units) if units else None
    return {"contenuto": None if contenuto is None else round(contenuto, 3),
            "celle": None if celle is None else round(celle, 3), "tabelle_lette": len(hyp_tables)}


def summarize(rows):
    def mean(xs):
        xs = [x for x in xs if x is not None]
        return round(sum(xs) / len(xs), 3) if xs else None
    return {"pagine": len(rows), "f1_parole": mean(r.get("f1") for r in rows),
            "ordine": mean(r.get("ordine") for r in rows),
            "secondi_medi": mean(r.get("secondi") for r in rows),
            "errori": sum(bool(r.get("errore")) for r in rows)}


# ── Fasi sulla VM ────────────────────────────────────────────────────────

def render(doc, i, long_edge=2400):
    import pymupdf
    page = doc[i]
    zoom = long_edge / max(page.rect.width, page.rect.height)
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")


def prepare(out, k_en, k_it, seed):
    import pymupdf
    (out / "img").mkdir(parents=True, exist_ok=True)
    pages = []
    for book, pdf in EN_BOOKS.items():
        doc = pymupdf.open(pdf)
        chosen = pick_pages(doc.page_count, k_en, seed, lambda i: len(doc[i].get_text()))
        for i in chosen:
            pid = f"{book}_p{i:03d}"
            (out / "img" / f"{pid}.png").write_bytes(render(doc, i))
            pages.append({"id": pid, "lingua": "en", "riferimento": doc[i].get_text()})
    book, pdf = IT_BOOK
    doc = pymupdf.open(pdf)
    rnd = random.Random(seed)
    for i in sorted(rnd.sample(range(8, doc.page_count - 4), k_it)):
        pid = f"{book}_p{i:03d}"
        (out / "img" / f"{pid}.png").write_bytes(render(doc, i))
        pages.append({"id": pid, "lingua": "it", "riferimento": None})
    (out / "pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"preparate {len(pages)} pagine", flush=True)


def run(out, engine, url, workers):
    from openai import OpenAI
    pages = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    proc = None
    if engine == "chandra":
        sys.path.insert(0, str(HERE))
        import vllm_server
        from chandra.model.util import scale_to_fit
        from chandra.output import parse_markdown
        from chandra.prompts import PROMPT_MAPPING
        from PIL import Image
        proc = vllm_server.start("datalab-to/chandra-ocr-2", ["--max-model-len", "32768", "--max-num-seqs", str(workers)])
        url, model, prompt = vllm_server.BASE_URL, "m", PROMPT_MAPPING["ocr_layout"]
    else:
        model, prompt = "oxr", PROMPT_OXR
    client = OpenAI(base_url=url, api_key="x", timeout=1200) if engine != "oxrfull" else None
    dest = out / engine
    dest.mkdir(exist_ok=True)

    def one(p):
        t0 = time.time()
        png = (out / "img" / f"{p['id']}.png").read_bytes()
        if engine == "chandra":
            img = scale_to_fit(Image.open(io.BytesIO(png)).convert("RGB"))
            buf = io.BytesIO(); img.save(buf, format="PNG"); png = buf.getvalue()
        rec = {"id": p["id"], "engine": engine}
        if engine == "oxrfull":
            import requests
            try:
                r = requests.post(f"{url}/v1/parse/sync", timeout=600,
                                  files={"file": (f"{p['id']}.png", png, "image/png")},
                                  data=[("api_key", "dummy"), ("output_formats", "markdown"), ("output_formats", "json")])
                body = r.json()
                rec.update(http=r.status_code, testo=find_markdown(body) or "", risposta=body)
            except Exception as e:
                rec["errore"] = repr(e)
            rec["secondi"] = round(time.time() - t0, 1)
            (dest / f"{p['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            return rec
        try:
            r = client.chat.completions.create(
                model=model, max_tokens=8192 if engine == "oxr" else 12000, temperature=0.0,
                messages=[{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}},
                    {"type": "text", "text": prompt}]}])
            raw = r.choices[0].message.content or ""
            rec.update(testo=parse_markdown(raw) if engine == "chandra" else raw,
                       token=r.usage.completion_tokens, fine=r.choices[0].finish_reason)
        except Exception as e:
            rec["errore"] = repr(e)
        rec["secondi"] = round(time.time() - t0, 1)
        (dest / f"{p['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        return rec

    try:
        t0 = time.time()
        with ThreadPoolExecutor(workers) as ex:
            recs = list(ex.map(one, pages))
        print(f"[{engine}] {len(recs)} pagine in {time.time() - t0:.0f}s, errori {sum('errore' in r for r in recs)}", flush=True)
    finally:
        if proc:
            vllm_server.stop(proc)


def prepare_tables(out, k, seed):
    import pymupdf
    (out / "img").mkdir(parents=True, exist_ok=True)
    pages = []
    for book, pdf in EN_BOOKS.items():
        doc = pymupdf.open(pdf)
        found = []
        for i in range(8, doc.page_count - 4):
            for strat in ("lines", "text"):
                try:
                    tabs = [t for t in doc[i].find_tables(strategy=strat).tables if t.row_count >= 4 and t.col_count >= 3]
                except Exception:
                    tabs = []
                if tabs:
                    found.append((i, [t.extract() for t in tabs]))
                    break
        for i, tables in sorted(random.Random(seed).sample(found, min(k, len(found)))):
            pid = f"{book}_p{i:03d}"
            (out / "img" / f"{pid}.png").write_bytes(render(doc, i))
            pages.append({"id": pid, "lingua": "en", "riferimento": doc[i].get_text(), "tabelle": tables})
    (out / "pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"preparate {len(pages)} pagine con tabelle", flush=True)


def score_tables(out):
    pages = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    engines = [d.name for d in out.iterdir() if d.is_dir() and d.name != "img"]
    result = {}
    for e in engines:
        rows = []
        for p in pages:
            f = out / e / f"{p['id']}.json"
            rec = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"errore": "mancante"}
            raw = rec.get("testo") or ""
            if e == "oxrfull" and isinstance(rec.get("risposta"), (dict, list)):
                raw += "\n" + json.dumps(rec["risposta"], ensure_ascii=False)  # le tabelle possono stare solo nel JSON
            rows.append({"id": p["id"], **table_scores(p["tabelle"], parse_tables(raw)), "errore": rec.get("errore")})
        def mean(k):
            xs = [r[k] for r in rows if r.get(k) is not None]
            return round(sum(xs) / len(xs), 3) if xs else None
        result[e] = {"media": {"pagine": len(rows), "contenuto_in_tabella": mean("contenuto"), "celle_giuste": mean("celle"),
                               "pagine_senza_tabella": sum(r["tabelle_lette"] == 0 for r in rows)}, "pagine": rows}
        print(e, result[e]["media"], flush=True)
    (out / "score_tables.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


def score(out):
    pages = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    engines = [d.name for d in out.iterdir() if d.is_dir() and d.name != "img"]
    texts = {e: {p["id"]: json.loads((out / e / f"{p['id']}.json").read_text(encoding="utf-8"))
                 for p in pages if (out / e / f"{p['id']}.json").exists()} for e in engines}
    result = {"motori": engines, "en": {}, "it": {}}
    for e in engines:
        rows_en, rows_it = [], []
        for p in pages:
            rec = texts[e].get(p["id"], {"errore": "mancante"})
            hyp = normalize(rec.get("testo") or "")
            row = {"id": p["id"], "secondi": rec.get("secondi"), "errore": rec.get("errore")}
            if p["lingua"] == "en":
                ref = normalize(p["riferimento"])
                row.update(f1=round(word_f1(ref, hyp), 3), ordine=round(order_ratio(ref, hyp), 3))
                rows_en.append(row)
            else:
                others = [o for o in engines if o != e and p["id"] in texts[o]]
                if others:
                    ref = normalize(texts[others[0]][p["id"]].get("testo") or "")
                    row.update(f1=round(word_f1(ref, hyp), 3), ordine=round(order_ratio(ref, hyp), 3))
                rows_it.append(row)
        result["en"][e] = {"media": summarize(rows_en), "pagine": rows_en}
        result["it"][e] = {"accordo_con_l_altro": summarize(rows_it), "pagine": rows_it}
    (out / "score.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    for e in engines:
        print(e, "EN", result["en"][e]["media"], "| IT accordo", result["it"][e]["accordo_con_l_altro"], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["prepare", "run", "score", "prepare-tables", "score-tables"])
    ap.add_argument("--out", default="/content/ocrcmp")
    ap.add_argument("--engine", choices=["chandra", "oxr", "oxrfull"])
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--k-en", type=int, default=10, help="pagine per ciascun PDF inglese")
    ap.add_argument("--k-it", type=int, default=15)
    ap.add_argument("--seed", type=int, default=32)
    a = ap.parse_args()
    out = Path(a.out)
    if a.phase == "prepare":
        prepare(out, a.k_en, a.k_it, a.seed)
    elif a.phase == "prepare-tables":
        prepare_tables(out, a.k_en, a.seed)
    elif a.phase == "score-tables":
        score_tables(out)
    elif a.phase == "run":
        run(out, a.engine, a.url, a.workers)
    else:
        score(out)


if __name__ == "__main__":
    main()
