"""Genera la dashboard di catalogo: cosa abbiamo, a che punto è, cosa manca.

Fonti (tutte nel repo): data/sources.json (manuali conosciuti), data/books-master.json (elenco completo dei
manuali 3.0/3.5, facoltativo), data/ocr-progress/catalogo-pdf.json (PDF su Drive), data/ocr-progress/<libro>.json
e data/ocr/, data/text-en/ (pagine lette), data/*.json + data/i18n/it/*.json (voci e traduzioni).

Uscita: data/catalogo-stato.json e catalogo.html (pagina statica, si apre anche senza server).

Uso: python scripts/build_dashboard.py
"""
import html
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CATS = ["spells", "feats", "classes", "races", "skills", "monsters", "equipment", "rules"]


def load(p, default=None):
    p = DATA / p
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def text_of(o):
    return (o.get("desc_html") or o.get("benefit") or "").strip()


def main():
    sources = load("sources.json", {})
    master = load("books-master.json", [])
    catalog = load("ocr-progress/catalogo-pdf.json", {"pdf": []})["pdf"]

    books = {}
    for k, v in sources.items():
        books[k] = {"id": k, "title_en": v.get("name_en"), "title_it": v.get("name_it"), "edition": None,
                    "type": None, "setting": None, "year": None}
    for m in master:  # elenco completo (dalla ricerca): aggiunge i libri che non conosciamo ancora
        k = m.get("abbreviation") or m["title_en"]
        b = books.setdefault(k, {"id": k, "title_en": m["title_en"], "title_it": None})
        for f in ("edition", "type", "setting", "year"):
            b[f] = b.get(f) or m.get(f)

    # PDF disponibili
    for b in books.values():
        b["pdf"] = {"it": None, "en": None}
    for p in catalog:
        b = books.setdefault(p["book_id"], {"id": p["book_id"], "title_en": p["file"], "title_it": None, "pdf": {"it": None, "en": None}})
        b["pdf"][p["language"]] = {"tipo": p["tipo"], "pagine": p.get("pagine"), "file": p["file"]}

    # pagine lette
    for b in books.values():
        b["lette"] = {"it": Counter(), "en": Counter()}
    for lang, folder in (("it", "ocr"), ("en", "text-en")):
        root = DATA / folder
        if not root.exists():
            continue
        for d in root.iterdir():
            if not d.is_dir() or d.name.startswith("_") or d.name not in books:
                continue
            for f in d.glob("p*.json"):
                try:
                    stato = json.loads(f.read_text(encoding="utf-8")).get("stato") or "letta"
                except json.JSONDecodeError:
                    stato = "illeggibile"
                books[d.name]["lette"][lang][stato] += 1

    # voci e traduzioni per manuale
    voci = defaultdict(Counter)
    tradotte = defaultdict(Counter)
    for cat in CATS:
        base = load(f"{cat}.json", [])
        ov = {o["slug"]: o for o in load(f"i18n/it/{cat}.json", []) if "slug" in o}
        for e in base:
            src = e.get("source") or "?"
            voci[src][cat] += 1
            o = ov.get(e.get("slug"))
            if o and text_of(o) and text_of(o) != text_of(e):
                tradotte[src][cat] += 1

    rows = []
    for b in books.values():
        lette = {lang: dict(c) for lang, c in b["lette"].items()}
        n_voci = sum(voci[b["id"]].values())
        n_trad = sum(tradotte[b["id"]].values())
        pdf_any = b["pdf"]["it"] or b["pdf"]["en"]
        tot_pag = max((x or {}).get("pagine") or 0 for x in b["pdf"].values())
        lette_tot = sum(sum(c.values()) for c in b["lette"].values())
        if not pdf_any:
            stato = "manca il PDF"
        elif lette_tot == 0:
            stato = "PDF presente, da leggere"
        elif tot_pag and lette_tot < tot_pag:
            stato = "lettura in corso"
        else:
            stato = "testo disponibile"
        rows.append({**{k: b.get(k) for k in ("id", "title_en", "title_it", "edition", "type", "setting", "year")},
                     "pdf": b["pdf"], "pagine_lette": lette, "voci": dict(voci[b["id"]]), "voci_totali": n_voci,
                     "voci_tradotte": n_trad, "stato": stato})
    rows.sort(key=lambda r: (r["stato"] == "manca il PDF", -(r["voci_totali"] or 0), r["title_en"] or ""))

    summary = Counter(r["stato"] for r in rows)
    out = {"generato": datetime.now().isoformat(timespec="minutes"), "riepilogo": dict(summary), "manuali": rows}
    (DATA / "catalogo-stato.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "catalogo.html").write_text(render(out), encoding="utf-8")
    print(f"{len(rows)} manuali: {dict(summary)}")


def render(d):
    def pdf_cell(p):
        return html.escape(f"{p['tipo'].replace('_', ' ')}, {p['pagine']} pag.") if p else "—"

    def pages_cell(c):
        if not c:
            return "—"
        return ", ".join(f"{v} {html.escape(k)}" for k, v in sorted(c.items()))

    trs = []
    for r in d["manuali"]:
        cls = {"manca il PDF": "manca", "PDF presente, da leggere": "da-leggere", "lettura in corso": "corso", "testo disponibile": "ok"}[r["stato"]]
        voci = ", ".join(f"{v} {k}" for k, v in sorted(r["voci"].items(), key=lambda x: -x[1])) or "—"
        trad = f"{r['voci_tradotte']}/{r['voci_totali']}" if r["voci_totali"] else "—"
        trs.append(
            f"<tr class='{cls}' data-stato='{cls}' data-ed='{html.escape(str(r['edition'] or ''))}'>"
            f"<td><b>{html.escape(r['id'])}</b></td>"
            f"<td>{html.escape(r['title_en'] or '')}<br><small>{html.escape(r['title_it'] or '')}</small></td>"
            f"<td>{html.escape(str(r['edition'] or ''))}</td><td>{html.escape(r['type'] or '')}{(' · ' + html.escape(r['setting'])) if r.get('setting') else ''}</td>"
            f"<td>{pdf_cell(r['pdf']['it'])}</td><td>{pdf_cell(r['pdf']['en'])}</td>"
            f"<td>{pages_cell(r['pagine_lette'].get('it'))}</td><td>{pages_cell(r['pagine_lette'].get('en'))}</td>"
            f"<td><small>{html.escape(voci)}</small></td><td>{trad}</td><td><span class='badge {cls}'>{html.escape(r['stato'])}</span></td></tr>")
    cards = "".join(f"<div class='card'><div class='n'>{v}</div><div>{html.escape(k)}</div></div>" for k, v in d["riepilogo"].items())
    return f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><title>Crystal Ball — catalogo dei manuali</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{{font-family:system-ui,Segoe UI,sans-serif;margin:24px;background:#14161a;color:#e6e6e6}}
h1{{margin:0 0 4px}} .sub{{color:#9aa0a6;margin-bottom:16px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}} .card{{background:#1e2228;padding:12px 16px;border-radius:8px;min-width:150px}}
.card .n{{font-size:28px;font-weight:700}}
input,select{{background:#1e2228;color:#e6e6e6;border:1px solid #333;border-radius:6px;padding:6px 8px;margin-right:8px}}
table{{border-collapse:collapse;width:100%;margin-top:12px;font-size:14px}} th,td{{border-bottom:1px solid #2a2f36;padding:6px 8px;text-align:left;vertical-align:top}}
th{{position:sticky;top:0;background:#1e2228;cursor:pointer}} small{{color:#9aa0a6}}
.badge{{padding:2px 8px;border-radius:10px;font-size:12px;white-space:nowrap}} .ok{{background:#1f4d2b}} .corso{{background:#5a4a12}} .da-leggere{{background:#203a5c}} .manca{{background:#4d1f1f}}
tr.manca td{{color:#b0b0b0}}
</style></head><body>
<h1>Crystal Ball — catalogo dei manuali D&amp;D 3.0/3.5</h1>
<div class="sub">Generato il {html.escape(d['generato'])} da <code>scripts/build_dashboard.py</code>. I PDF stanno su Google Drive, mai nel repository.</div>
<div class="cards">{cards}</div>
<input id="q" placeholder="Cerca titolo o sigla…" oninput="f()">
<select id="s" onchange="f()"><option value="">Tutti gli stati</option><option value="ok">testo disponibile</option><option value="corso">lettura in corso</option><option value="da-leggere">da leggere</option><option value="manca">manca il PDF</option></select>
<select id="e" onchange="f()"><option value="">Tutte le edizioni</option><option>3.0</option><option>3.5</option></select>
<table><thead><tr><th>Sigla</th><th>Titolo EN / IT</th><th>Ed.</th><th>Tipo</th><th>PDF IT</th><th>PDF EN</th><th>Pagine lette IT</th><th>Pagine lette EN</th><th>Voci nel database</th><th>Tradotte IT</th><th>Stato</th></tr></thead>
<tbody id="t">{''.join(trs)}</tbody></table>
<script>
function f(){{const q=document.getElementById('q').value.toLowerCase(),s=document.getElementById('s').value,e=document.getElementById('e').value;
for(const tr of document.querySelectorAll('#t tr')){{const ok=(!q||tr.textContent.toLowerCase().includes(q))&&(!s||tr.dataset.stato===s)&&(!e||tr.dataset.ed===e);tr.style.display=ok?'':'none';}}}}
</script></body></html>"""


if __name__ == "__main__":
    main()
