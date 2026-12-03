"""Genera la dashboard di catalogo: cosa abbiamo, a che punto è, cosa manca.

Fonti (tutte nel repo): data/sources.json (manuali conosciuti), data/books-master.json (elenco completo dei
manuali 3.0/3.5, facoltativo), data/ocr-progress/catalogo-pdf.json (PDF su Drive), data/ocr-progress/<libro>.json
(registro italiano) e <libro>.en.json (registro inglese), data/ocr/ e data/text-en/ (pagine lette),
data/*.json + data/i18n/it/*.json (voci e traduzioni). Lo script legge soltanto: scrive solo le due uscite.

Le pagine si contano per lingua, mai sommando italiano e inglese. Se una pagina sta nel registro vale lo stato
del registro; le pagine che hanno solo il file contano con lo stato del file.

Uscita: data/catalogo-stato.json e catalogo.html (pagina statica, si apre anche senza server).

Le voci si contano sul manuale indicato da source; vale book_id solo se source non è affidabile (vedi voce_book).
Limite: una voce conta per un solo manuale; per contare le ristampe servirebbe un elenco di manuali per voce.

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
LANGS = {"it": "ocr", "en": "text-en"}  # lingua -> cartella dei file pagina
LETTE = ("letta", "rivista_auto", "verificata")  # stati di una pagina con un testo utilizzabile
# sigle di sources.json usate nei dati per un altro libro: SC = Spell Compendium (non Sunless Citadel),
# Ci = trucchi di abilità del Complete Scoundrel (non CityScape)
SIGLE_AMBIGUE = ("SC", "Ci")


def load(p, default=None):
    p = DATA / p
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def text_of(o):
    return (o.get("desc_html") or o.get("benefit") or "").strip()


def voce_book(e, sources):
    """Manuale su cui contare una voce. book_id non sostituisce una sigla buona: nelle ristampe e nei testi
    dell'SRD indica un altro libro rispetto a quello del testo."""
    src = e.get("source")
    if e.get("book_id") and (src not in sources or src in SIGLE_AMBIGUE):
        return e["book_id"]
    return src or "?"


def read_json(p):
    """JSON di un file che un altro lavoro può stare scrivendo: None se non si legge."""
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return None


def read_pages():
    """{(libro, lingua): {pagina: (stato, modello)}} dai file pagina e dai registri; i titoli dai registri."""
    pages, titles = defaultdict(dict), {}
    for lang, folder in LANGS.items():
        root = DATA / folder
        if not root.exists():
            continue
        for d in root.iterdir():
            if not d.is_dir() or d.name.startswith("_"):
                continue
            for f in d.glob("p[0-9]*.json"):
                o = read_json(f)
                n = int(f.stem[1:]) if f.stem[1:].isdigit() else f.stem
                if o is None:
                    pages[d.name, lang][n] = ("illeggibile", None)
                else:
                    pages[d.name, lang][n] = (o.get("stato") or "letta", o.get("model") or o.get("engine"))
    for f in sorted((DATA / "ocr-progress").glob("*.json")):
        if f.name == "catalogo-pdf.json":
            continue
        r = read_json(f)
        if r is None:
            print(f"registro illeggibile, valgono i file pagina: {f.name}")
            continue
        key = (r["book_id"], r["language"])
        titles.setdefault(r["book_id"], (r.get("book_en"), r.get("book_it")))
        for p in r["pages"]:
            _, modello = pages[key].get(p["page_pdf"], (None, None))
            pages[key][p["page_pdf"]] = (p["stato"], p.get("modello") or modello)
    return pages, titles


def reading_mode(modello):
    if not modello:
        return "modo non indicato"
    return "testo digitale" if modello.startswith("pymupdf") else "OCR"


def reading(pagine, pdfs):
    """Avanzamento di un libro in una lingua; None se non c'è né un PDF né una pagina."""
    fatte = [(s, m) for s, m in pagine.values() if s != "non_scansionata"]
    if not fatte and not pdfs:
        return None
    stati = Counter(s for s, _ in fatte)
    modi = Counter(reading_mode(m) for s, m in fatte if s != "illeggibile")
    # con più PDF nella stessa lingua il totale è di quello da cui si legge: il digitale, se non si è fatto OCR
    digitale = not modi["OCR"]
    scelto = min(pdfs, key=lambda p: (p["tipo"] == "testo_digitale") != digitale, default=None)
    return {"lette": sum(stati[s] for s in LETTE), "problema": stati["problema"],
            "totale": scelto and scelto.get("pagine"), "stati": dict(stati), "modi": dict(modi)}


def book_status(pdf, lettura):
    if not any(pdf.values()):
        return "manca il PDF"
    if not any(x and x["stati"] for x in lettura.values()):
        return "PDF presente, da leggere"
    for lang, pdfs in pdf.items():
        if not pdfs:
            continue
        x = lettura[lang]
        # finito: tutte le pagine tentate (lette o con problema) e almeno una con un testo
        if not x["lette"] or (x["totale"] and x["lette"] + x["problema"] < x["totale"]):
            return "lettura in corso"
    return "testo disponibile"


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

    # PDF disponibili (anche più di uno per lingua) e pagine lette
    pages, titles = read_pages()

    def book(k, title_en, title_it=None):
        return books.setdefault(k, {"id": k, "title_en": title_en, "title_it": title_it})

    for p in catalog:
        b = book(p["book_id"], titles.get(p["book_id"], (None, None))[0] or p["file"])
        b.setdefault("pdf", {lang: [] for lang in LANGS})[p["language"]].append(
            {"tipo": p["tipo"], "pagine": p.get("pagine"), "file": p["file"]})
    for k, _ in pages:
        en, it = titles.get(k, (None, None))
        book(k, en or k, it)

    # voci e traduzioni per manuale
    voci = defaultdict(Counter)
    tradotte = defaultdict(Counter)
    for cat in CATS:
        base = load(f"{cat}.json", [])
        ov = {o["slug"]: o for o in load(f"i18n/it/{cat}.json", []) if "slug" in o}
        for e in base:
            k = voce_book(e, sources)
            voci[k][cat] += 1
            o = ov.get(e.get("slug"))
            if o and text_of(o) and text_of(o) != text_of(e):
                tradotte[k][cat] += 1

    rows = []
    for b in books.values():
        pdf = b.get("pdf") or {lang: [] for lang in LANGS}
        lettura = {lang: reading(pages.get((b["id"], lang), {}), pdf[lang]) for lang in LANGS}
        n_voci = sum(voci[b["id"]].values())
        n_trad = sum(tradotte[b["id"]].values())
        stato = book_status(pdf, lettura)
        rows.append({**{k: b.get(k) for k in ("id", "title_en", "title_it", "edition", "type", "setting", "year")},
                     "pdf": pdf, "pagine_lette": {lang: (x or {}).get("stati", {}) for lang, x in lettura.items()},
                     "lettura": lettura, "voci": dict(voci[b["id"]]), "voci_totali": n_voci,
                     "voci_tradotte": n_trad, "stato": stato})
    rows.sort(key=lambda r: (r["stato"] == "manca il PDF", -(r["voci_totali"] or 0), r["title_en"] or ""))

    summary = Counter(r["stato"] for r in rows)
    totali = {}
    for lang in LANGS:
        xs = [r["lettura"][lang] for r in rows if r["lettura"][lang] and r["lettura"][lang]["stati"]]
        totali[lang] = {"manuali": len(xs), "lette": sum(x["lette"] for x in xs),
                        "problema": sum(x["problema"] for x in xs),
                        "modi": dict(sum((Counter(x["modi"]) for x in xs), Counter()))}
    out = {"generato": datetime.now().isoformat(timespec="minutes"), "riepilogo": dict(summary), "totali": totali,
           "manuali": rows}
    (DATA / "catalogo-stato.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "catalogo.html").write_text(render(out), encoding="utf-8")
    print(f"{len(rows)} manuali: {dict(summary)}")
    for lang, x in totali.items():
        print(f"pagine {lang}: {x['lette']} lette, {x['problema']} con problema, {x['manuali']} manuali, {x['modi']}")


def render(d):
    def pdf_cell(pdfs):
        return "<br>".join(html.escape(f"{p['tipo'].replace('_', ' ')}, {p['pagine']} pag.") for p in pdfs) or "—"

    def pages_cell(x):
        if not x or not x["stati"]:
            return "—"
        modi = x["modi"]
        come = ", ".join(modi) if len(modi) < 2 else ", ".join(f"{k} {v}" for k, v in sorted(modi.items()))
        parti = [f"{x['lette']}/{x['totale'] or '?'}" + (f" ({come})" if come else "")]
        parti += [f"{x['stati'][s]} {s.replace('_', ' ')}" for s in ("rivista_auto", "verificata") if s in x["stati"]]
        if x["problema"]:
            parti.append(f"{x['problema']} con problema")
        parti += [f"{v} {s}" for s, v in sorted(x["stati"].items()) if s not in (*LETTE, "problema")]
        return html.escape(", ".join(parti))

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
            f"<td>{pages_cell(r['lettura']['it'])}</td><td>{pages_cell(r['lettura']['en'])}</td>"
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
