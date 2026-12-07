"""Prova di traduzione EN->IT sulla VM, sugli incantesimi che hanno il testo ufficiale dell'SRD italiano.

Ingresso: inputs/translate_sample.jsonl e inputs/terms.json (da prepare_inputs.py).
Uscita: /content/out/translate/<modello>/<slug>.json (ripresa: le voci fatte si saltano)
        /content/out/translate/summary.json

Misure per voce e per modello:
- chrF contro il testo ufficiale (senza tag HTML);
- termini: per ogni termine EN trovato nel testo, il termine IT obbligatorio compare nella traduzione?
  (misura approssimata: non riconosce plurali e femminili);
- unità: per ogni misura in piedi, compare il valore in metri con 1 piede = 0,3 m?
- tag: lo stesso numero di paragrafi <p>.
Le stesse misure sul testo ufficiale danno il tetto di riferimento.

Uso sulla VM: python /content/cb/translate_bench.py [--models qwen,gemma] [--summary-only] [--out DIR]
"""
import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

MODELS = {
    "qwen": {"hf": "Qwen/Qwen3.8-27B",
             "args": ["--max-model-len", "16384", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
             "sampling": {"temperature": 0.7, "top_p": 0.8, "extra_body": {"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}}}},
    "gemma": {"hf": "google/gemma-4-31B-it",
              "args": ["--max-model-len", "16384", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
              "sampling": {"temperature": 1.0, "top_p": 0.95, "extra_body": {"top_k": 64}}},
    # Varianti ufficiali compresse per A100 da 40 GB
    "qwen27fp8": {"hf": "Qwen/Qwen3.8-27B-FP8",
                  # Qwen3.8 ha strati Mamba: una cache per sequenza, con 40 GB ne restano ~82
                  "args": ["--max-model-len", "8192", "--max-num-seqs", "16", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
                  "sampling": {"temperature": 0.7, "top_p": 0.8, "extra_body": {"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}}}},
    "gemma31qat": {"hf": "google/gemma-4-31B-it-qat-w4a16-ct",
                   "args": ["--max-model-len", "8192", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
                   "sampling": {"temperature": 1.0, "top_p": 0.95, "extra_body": {"top_k": 64}}},
    # Qwen4 (dicembre 2026): MoE con ~3B parametri attivi; in FP8 ~57 GB, solo su G4 (96 GB)
    "qwen4fp8": {"hf": "Qwen/Qwen4-35B-A3B-FP8",
                 "args": ["--max-model-len", "8192", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
                 "sampling": {"temperature": 0.7, "top_p": 0.8, "extra_body": {"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}}}},
    # Varianti per GPU da 24 GB (L4), quando G4 e A100 non sono disponibili
    "qwen9": {"hf": "Qwen/Qwen3.5-9B",
              "args": ["--max-model-len", "8192", "--quantization", "fp8", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
              "sampling": {"temperature": 0.7, "top_p": 0.8, "extra_body": {"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}}}},
    "gemma12": {"hf": "google/gemma-4-12B-it-qat-w4a16-ct",
                "args": ["--max-model-len", "8192", "--limit-mm-per-prompt", '{"image":0,"video":0}'],
                "sampling": {"temperature": 1.0, "top_p": 0.95, "extra_body": {"top_k": 64}}},
}

SYSTEM ="""Sei il traduttore ufficiale italiano di Dungeons & Dragons 3.5 (System Reference Document).
Traduci dall'inglese all'italiano il testo HTML che ricevi.
Regole:
- Conserva tutti i tag HTML e la loro struttura; traduci solo il testo.
- Usa lo stile del manuale italiano: terza persona ("l'incantatore", "il personaggio") al posto di "you".
- Usa SEMPRE le traduzioni obbligatorie dei termini indicate, anche nei rimandi ad altri incantesimi o talenti.
- Converti le misure: 1 piede = 0,3 metri (per esempio 20 ft. -> 6 m, 25 ft. -> 7,5 m), con la virgola decimale.
- Non aggiungere, togliere o spiegare regole. Rispondi solo con l'HTML tradotto."""

FT_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s|-)?(?:ft\b\.?|feet\b|foot\b)", re.I)


def strip_html(s):
    s = re.sub(r"<br\s*/?>|</p>", "\n", s or "")
    s = unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", s)).strip()


def find_terms(text, terms, cap=40):
    """Termini EN presenti nel testo, dai più lunghi, senza sovrapposizioni."""
    found, taken = {}, []
    for en in sorted(terms, key=len, reverse=True):
        flags = 0 if (en.isupper() and len(en) <= 4) else re.I
        for m in re.finditer(r"(?<![\w-])" + re.escape(en) + r"(?![\w-])", text, flags):
            if any(m.start() < b and a < m.end() for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            found[en] = terms[en]
            break
        if len(found) >= cap:
            break
    return found


def fmt_m(feet):
    v = round(feet * 0.3, 2)
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def unit_checks(en_text, it_text):
    res = []
    for m in FT_RE.finditer(en_text):
        n = float(m.group(1).replace(",", ""))
        exp = fmt_m(n)
        cm = str(round(n * 30))
        ok = (re.search(r"(?<![\d,])" + re.escape(exp) + r"\s?(?:m\b|metri)", it_text) is not None
              or (n < 10 and re.search(r"(?<![\d,])" + cm + r"\s?(?:cm\b|centimetri)", it_text) is not None))
        res.append({"ft": m.group(0), "atteso": f"{exp} m", "ok": ok})
    return res


def term_regex(it):
    """Termine IT tollerante a plurale e genere: ogni parola di 4+ lettere perde l'ultima lettera."""
    words = [re.escape(w[:-1]) + r"\w*" if len(w) >= 4 else re.escape(w) for w in it.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(words), re.I)


def term_checks(found, it_text):
    return [{"en": en, "it": it, "ok": term_regex(it).search(it_text) is not None} for en, it in found.items()]


def chrf(hyp, ref):
    from sacrebleu.metrics import CHRF
    return CHRF().sentence_score(hyp, [ref]).score


def translate_model(key, items, terms, outdir, workers):
    import vllm_server
    from openai import OpenAI
    cfg = MODELS[key]
    outdir.mkdir(parents=True, exist_ok=True)
    todo = [it for it in items if not (outdir / f"{it['slug']}.json").exists()]
    if not todo:
        print(f"[{key}] già fatto", flush=True)
        return
    t_load = time.time()
    proc = vllm_server.start(cfg["hf"], cfg["args"])
    print(f"[{key}] caricamento {time.time() - t_load:.0f}s", flush=True)
    client = OpenAI(base_url=vllm_server.BASE_URL, api_key="x", timeout=600)
    s = dict(cfg["sampling"])
    extra = s.pop("extra_body")

    def one(it):
        found = find_terms(strip_html(it["en_html"]), terms)
        user = ""
        if found:
            user += "Traduzioni obbligatorie dei termini:\n" + "\n".join(f"- {e} = {i}" for e, i in found.items()) + "\n\n"
        user += "Testo da tradurre:\n" + it["en_html"]
        t0 = time.time()
        r = client.chat.completions.create(model="m", max_tokens=6000, extra_body=extra, **s,
                                           messages=[{"role": "system", "content": SYSTEM},
                                                     {"role": "user", "content": user}])
        out = (r.choices[0].message.content or "").strip()
        out = re.sub(r"^```(?:html)?\s*|\s*```$", "", out)
        rec = {"slug": it["slug"], "model": cfg["hf"], "seconds": round(time.time() - t0, 1),
               "output_tokens": r.usage.completion_tokens, "finish_reason": r.choices[0].finish_reason,
               "terms_given": found, "it_html": out}
        (outdir / f"{it['slug']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        return rec

    t0 = time.time()
    done = 0
    try:
        with ThreadPoolExecutor(workers) as ex:
            for rec in ex.map(one, todo):
                done += 1
                if done % 10 == 0:
                    print(f"[{key}] {done}/{len(todo)} in {time.time() - t0:.0f}s", flush=True)
    finally:
        vllm_server.stop(proc)
    print(f"[{key}] {done} voci in {time.time() - t0:.0f}s", flush=True)


def summarize(items, terms, root):
    rows = {}
    ref_terms, ref_units = [], []
    for it in items:
        en = strip_html(it["en_html"])
        found = find_terms(en, terms)
        ref_terms += term_checks(found, it["it_ref_text"])
        ref_units += unit_checks(en, it["it_ref_text"])
    rate = lambda xs: round(100 * sum(x["ok"] for x in xs) / len(xs), 1) if xs else None
    summary = {"voci": len(items),
               "riferimento_ufficiale": {"termini_ok_%": rate(ref_terms), "termini_n": len(ref_terms),
                                         "unita_ok_%": rate(ref_units), "unita_n": len(ref_units)},
               "modelli": {}}
    for mdir in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        tc, uc, ch, secs, tags_ok, n, trunc = [], [], [], [], 0, 0, 0
        per = []
        for it in items:
            f = mdir / f"{it['slug']}.json"
            if not f.exists():
                continue
            rec = json.loads(f.read_text(encoding="utf-8"))
            hyp = strip_html(rec["it_html"])
            en = strip_html(it["en_html"])
            t = term_checks(find_terms(en, terms), hyp)
            u = unit_checks(en, hyp)
            c = chrf(hyp, it["it_ref_text"])
            tc += t; uc += u; ch.append(c); secs.append(rec["seconds"]); n += 1
            tags_ok += rec["it_html"].count("<p") == it["en_html"].count("<p")
            trunc += rec.get("finish_reason") == "length"
            per.append({"slug": it["slug"], "chrf": round(c, 1),
                        "termini_mancanti": [x for x in t if not x["ok"]], "unita_sbagliate": [x for x in u if not x["ok"]]})
        if not n:
            continue
        summary["modelli"][mdir.name] = {
            "voci": n, "chrF_medio": round(sum(ch) / n, 1),
            "termini_ok_%": rate(tc), "termini_n": len(tc), "unita_ok_%": rate(uc), "unita_n": len(uc),
            "paragrafi_uguali_%": round(100 * tags_ok / n, 1), "troncate": trunc,
            "secondi_medi_per_voce": round(sum(secs) / n, 1)}
        (Path(root) / f"{mdir.name}_dettaglio.json").write_text(json.dumps(per, ensure_ascii=False, indent=1), encoding="utf-8")
    (Path(root) / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="qwen,gemma")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--out", default="/content/out/translate")
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    items = [json.loads(l) for l in (HERE / "inputs" / "translate_sample.jsonl").read_text(encoding="utf-8").splitlines()]
    terms = json.loads((HERE / "inputs" / "terms.json").read_text(encoding="utf-8"))
    root = Path(a.out)
    if not a.summary_only:
        for key in a.models.split(","):
            try:
                translate_model(key, items, terms, root / key, a.workers)
            except Exception as e:
                print(f"[{key}] FALLITO: {e}", flush=True)
    root.mkdir(parents=True, exist_ok=True)
    summarize(items, terms, root)


if __name__ == "__main__":
    main()
