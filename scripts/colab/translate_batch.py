"""Traduzione automatica EN->IT a lotti, sulla VM Colab (issue #32, tappa 4).

Ingresso: inputs/mt_batch.jsonl e inputs/mt_terms.json (da scripts/mt_prepare.py).
Uscita:   <out>/<categoria>/<slug>.json   un file per voce; le voci già fatte si saltano (ripresa)
          <out>/_summary.json             riepilogo

Due passate: prima i nomi senza traduzione, poi i testi. Così i testi usano i nomi appena proposti
nei rimandi. Un nome proposto dal modello resta traduzione automatica: non è un nome ufficiale.

Ogni voce ha stato "ok" oppure "da_rivedere" con l'elenco dei problemi trovati. Se un controllo di
struttura fallisce (tag, misure, testo troncato) si riprova una volta e si tiene il tentativo migliore.

Uso sulla VM: python /content/cb/translate_batch.py [--out DIR] [--categories spells,feats]
              [--limit N] [--workers 32] [--skip-books CAr,CAd] [--retry-flagged] [--dry-run] [--shard 0/2]
Più VM in parallelo: --shard i/n (oppure un file "mt_shard" accanto allo script con "i/n") tiene solo
le voci la cui impronta di categoria e slug dà resto i: le parti sono disgiunte e si uniscono copiando le cartelle.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mt_checks as mc  # noqa: E402
import mt_units  # noqa: E402

MODEL = "google/gemma-4-31B-it-qat-w4a16-ct"
VLLM_ARGS = ["--max-model-len", "8192", "--limit-mm-per-prompt", '{"image":0,"video":0}']
SAMPLING = {"temperature": 1.0, "top_p": 0.95, "extra_body": {"top_k": 64}}
# 1: prima versione. 2: nomi ufficiali già scritti in italiano nel sorgente (mc.presubstitute) e regola nel prompt.
PROMPT_VERSION = 4
# --ricontrolla: anche i campi senza problemi registrati si rivalutano con i controlli di oggi (vedi needs_retry)
RICONTROLLA = False
MAX_TOKENS = 4000
STRUTTURA = {"troncata", "vuota", "tag_blocco", "tag_in_linea", "misura_mancante", "misura_ripetuta",
             "segnaposto_inventato", "misura_scritta_dal_modello", "numeri_mancanti", "numeri_in_piu",
             "inglese_residuo"}

SYSTEM = """Sei il traduttore ufficiale italiano di Dungeons & Dragons 3.5 (System Reference Document).
Traduci dall'inglese all'italiano il testo HTML che ricevi.
Regole:
- Conserva tutti i tag HTML, nello stesso ordine e con gli stessi attributi; traduci solo il testo. Il testo può essere un pezzo di una pagina più lunga: non chiudere e non aprire tag che non ci sono.
- Usa lo stile del manuale italiano: terza persona ("l'incantatore", "il personaggio") al posto di "you" e degli imperativi ("Choose an energy form" -> "Il personaggio sceglie una forma di energia").
- "Saving throw" e "save" sono sempre "tiro salvezza", mai "salvataggio": "Fortitude save" = "tiro salvezza sulla Tempra", "Reflex save" = "tiro salvezza sui Riflessi", "Will save" = "tiro salvezza sulla Volontà", "save DC" = "CD del tiro salvezza". "Masterwork" = "perfetto" ("masterwork arrow" = "freccia perfetta").
- Non lasciare parole inglesi nel testo, tranne i nomi propri.
- Espressioni di regole, anche in minuscolo: "attack of opportunity" = "attacco di opportunità", "hit points" = "punti ferita", "spell resistance" = "resistenza agli incantesimi", "damage reduction" = "riduzione del danno", "caster level" = "livello dell'incantatore", "base attack bonus" = "bonus di attacco base", "full-round action" = "azione di round completo", "standard action" = "azione standard", "move action" = "azione di movimento", "free action" = "azione gratuita", "touch attack" = "attacco di contatto", "flat-footed" = "colto alla sprovvista", "Armor Class" = "Classe Armatura". "a successful save" = "un tiro salvezza superato".
- Usa SEMPRE le traduzioni obbligatorie dei termini indicate, anche nei rimandi ad altri incantesimi o talenti.
- Alcuni nomi di incantesimi, talenti, abilità, classi e creature sono già scritti in italiano dentro il testo inglese (per esempio "a colpo infuocato spell", "<i>dissolvi magie superiore</i>", "(Sop)"): sono i nomi ufficiali. Lasciali esattamente come sono, con le stesse parole e le stesse maiuscole; adatta solo la frase intorno ("un incantesimo colpo infuocato").
- Le sigle delle capacità sono (Str) straordinaria, (Sop) soprannaturale, (Mag) magica: mai (Ex), (Su), (Sp).
- I segnaposto come [[M1]] sono misure con la loro unità: copiali identici, una volta ciascuno, nel punto giusto della frase (per esempio "a [[M1]]-radius burst" -> "un'esplosione con raggio di [[M1]]"). Non scrivere altre misure e non convertire nulla.
- Conserva identici numeri, dadi e modificatori (2d6, +4, CD 15).
- Non aggiungere, togliere o spiegare regole. Rispondi solo con l'HTML tradotto."""

SYSTEM_NAME = """Sei il traduttore ufficiale italiano di Dungeons & Dragons 3.5.
Ricevi il nome inglese di un elemento di gioco e l'inizio della sua descrizione.
Rispondi SOLO con il nome italiano, su una riga, senza virgolette e senza spiegazioni.
Usa le iniziali maiuscole come nei manuali italiani (per esempio "Palla di Fuoco").
I nomi propri di persone, luoghi e creature inventate restano come in inglese."""

TIPI = {"spells": "incantesimo", "feats": "talento", "skills": "abilità o trucco di abilità", "classes": "classe",
        "races": "razza", "monsters": "mostro", "equipment": "oggetto", "rules": "capitolo di regole"}


def source_hash(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def clean_output(s):
    s = re.sub(r"^```(?:html)?\s*|\s*```$", "", (s or "").strip())
    return s.strip()


def build_user(text, found, proposed):
    user = ""
    if found:
        user += "Traduzioni obbligatorie dei termini:\n" + "\n".join(f"- {e} = {i}" for e, i in found.items()) + "\n\n"
    if proposed:
        user += ("Nomi senza traduzione ufficiale, da tradurre così:\n"
                 + "\n".join(f"- {e} = {i}" for e, i in proposed.items()) + "\n\n")
    return user + "Testo da tradurre:\n" + text


def translate_field(en, complete, index, proposed_index=None, retries=1, presub=True):
    """Traduce un campo. complete(system, user, max_tokens) -> (testo, token, finish_reason).

    Con presub i nomi ufficiali riconosciuti con sicurezza si scrivono in italiano nel sorgente prima di mandarlo
    al modello (mc.presubstitute). I controlli guardano sempre il testo inglese originale.
    """
    src = mc.compact(en)
    prot, items = mt_units.protect(src)
    sent, subs = index.presubstitute(prot) if presub else (prot, [])
    best = None
    tokens = 0
    for _ in range(retries + 1):
        outs, finish = [], "stop"
        for part in mc.split_html(sent):
            if not mc.strip_html(part):
                outs.append(part)
                continue
            found = index.find(part)
            prop = proposed_index.find(part, cap=20) if proposed_index else {}
            out, tok, fin = complete(SYSTEM, build_user(part, found, prop), MAX_TOKENS)
            tokens += tok or 0
            if fin == "length":
                finish = "length"
            lead, tail = re.match(r"\s*", part).group(0), re.search(r"\s*$", part).group(0)
            outs.append(lead + clean_output(out) + tail)
        it_ph = mc.fix_abbreviations("".join(outs))
        final, problems = mc.check_field(src, it_ph, items, index.find(prot, cap=400), finish)
        score = sum(p["tipo"] in STRUTTURA for p in problems)
        if best is None or score < best["_score"]:
            best = {"it_ph": it_ph, "it": final, "misure": items, "problemi": problems, "_score": score}
        if not score:
            break
    best.pop("_score")
    best.update({"hash_sorgente": source_hash(en), "avvisi": mc.unit_warnings(items), "token": tokens,
                 "prompt_version": PROMPT_VERSION, "sostituiti": sorted({f"{x['en']} = {x['it']}" for x in subs})})
    return best


def translate_name(entry, complete):
    name = entry["name_en"]
    ctx = mc.strip_html(entry.get("contesto") or "")[:300]
    user = f"Tipo: {TIPI[entry['category']]}\nNome inglese: {name}\nDescrizione: {ctx or '(assente)'}"
    out, tok, fin = complete(SYSTEM_NAME, user, 60)
    it = clean_output(out).splitlines()[0].strip(' "“”*.') if clean_output(out) else ""
    problems = []
    if not it or fin == "length" or len(it) > max(60, 3 * len(name)) or "[[" in it or "<" in it:
        problems.append({"tipo": "nome_non_valido", "dettaglio": it[:80]})
    if mc.numbers(name) != mc.numbers(it):
        problems.append({"tipo": "numeri_mancanti", "dettaglio": f"{name} -> {it}"})
    return {"it_ph": it, "it": it, "misure": [], "problemi": problems, "avvisi": [], "token": tok or 0,
            "hash_sorgente": source_hash(entry["fields"]["name"]), "prompt_version": PROMPT_VERSION}


def record(entry, fields, seconds, previous=None):
    """File di una voce. I campi di provenienza sono quelli della issue #32."""
    # i campi dei file vecchi hanno la versione del prompt solo nella voce: la si copia nel campo
    old_pv = (previous or {}).get("prompt_version", 1)
    allf = {f: {"prompt_version": old_pv, **d} for f, d in ((previous or {}).get("campi") or {}).items()}
    allf.update(fields)
    flagged = any(f["problemi"] for f in allf.values())
    return {"category": entry["category"], "slug": entry["slug"], "name_en": entry["name_en"],
            "source_book": entry.get("source_book"), "stato": "da_rivedere" if flagged else "ok",
            "text_origin": "machine_from_en", "translated_from": "en", "translation_model": MODEL,
            "translation_date": date.today().isoformat(), "prompt_version": PROMPT_VERSION,
            "secondi": round(((previous or {}).get("secondi") or 0) + seconds, 1), "campi": allf}


def write_json(path, rec):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)  # mai un file a metà se la macchina si spegne


def load_rec(out, entry):
    p = out / entry["category"] / f"{entry['slug']}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None  # file rovinato: si rifà


def field_version(rec, d):
    """Versione del prompt dell'ultimo tentativo su un campo (i file vecchi la hanno solo nella voce)."""
    return max(d.get("prompt_version", (rec or {}).get("prompt_version", 1)), d.get("ultimo_tentativo", 0))


def current_problems(entry, f, d, index=None):
    """Problemi di un campo già tradotto secondo le regole attuali (sigle corrette, controlli di oggi).

    Con l'indice dei termini i campi di testo si ricontrollano da capo (mc.recheck); senza, si tolgono solo
    i termini mancanti che la correzione delle sigle ha sistemato.
    """
    if index is None or f == "name":
        return mc.residual_problems(d)
    return mc.recheck(d, entry["fields"][f], index)[1]


def needs_retry(entry, f, rec, d, retry, index=None):
    """Un campo con problemi va ritradotto? retry: True = qualsiasi problema, oppure un insieme di tipi.

    Solo se l'ultimo tentativo è di una versione del prompt precedente: rilanciare lo stesso comando dopo uno
    spegnimento riprende, non rifà i campi già ritentati. I problemi che si correggono senza ritradurre
    (le sigle (Su) -> (Sop), "3.5" che viene dal glossario) non contano. Un campo senza problemi nel file non si
    ritraduce mai, anche se i controlli di oggi ne trovano uno: si ritraduce solo ciò che era già da rivedere.
    Con RICONTROLLA (--ricontrolla) invece sì: serve dopo l'arrivo di controlli nuovi.
    """
    if not retry or (not d.get("problemi") and not RICONTROLLA) or field_version(rec, d) >= PROMPT_VERSION:
        return False
    probs = current_problems(entry, f, d, index)
    return bool(probs) if retry is True else any(p["tipo"] in retry for p in probs)


def todo_fields(entry, rec, fields, retry_flagged=False, index=None):
    """Campi ancora da fare: mancanti, con l'inglese cambiato o (a richiesta) con problemi."""
    done = (rec or {}).get("campi") or {}
    res = []
    for f in fields:
        if f not in entry["fields"]:
            continue
        d = done.get(f)
        if d is None or d["hash_sorgente"] != source_hash(entry["fields"][f]) \
                or needs_retry(entry, f, rec, d, retry_flagged, index):
            res.append(f)
    return res


def quality(probs):
    """Più basso è meglio: prima i problemi di struttura, poi il numero di problemi."""
    return sum(p["tipo"] in STRUTTURA for p in probs), len(probs)


def keep_better(entry, f, old, new, rec, index=None):
    """Dopo un nuovo tentativo tiene il campo migliore (a parità vince il nuovo).

    Se il vecchio è migliore resta, con "ultimo_tentativo" = versione attuale: la ripresa non lo riprova.
    """
    if old is None or old.get("hash_sorgente") != new.get("hash_sorgente") \
            or quality(new["problemi"]) <= quality(current_problems(entry, f, old, index)):
        return new
    return {"prompt_version": (rec or {}).get("prompt_version", 1), **old, "ultimo_tentativo": PROMPT_VERSION,
            "token": old.get("token", 0) + new.get("token", 0)}


def run_pass(label, entries, pick, work, out, workers, retry_flagged, index=None):
    todo = []
    for e in entries:
        rec = load_rec(out, e)
        fs = todo_fields(e, rec, pick(e), retry_flagged, index)
        if fs:
            todo.append((e, fs, sum(len(e["fields"][f]) for f in fs)))
    todo.sort(key=lambda t: -t[2])  # prima le lunghe: la GPU non resta quasi ferma alla fine
    total = sum(t[2] for t in todo)
    print(f"[{label}] voci da fare {len(todo)}, caratteri {total}", flush=True)
    t0, done, chars, flagged, errors = time.time(), 0, 0, 0, 0

    def one(e, fs):
        t = time.time()
        prev = load_rec(out, e)
        old = (prev or {}).get("campi") or {}
        fields = {f: keep_better(e, f, old.get(f), work(e, f), prev, index) for f in fs}
        rec = record(e, fields, time.time() - t, prev)
        write_json(out / e["category"] / f"{e['slug']}.json", rec)
        return rec["stato"]

    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(one, e, fs): (e, n) for e, fs, n in todo}
        for fut in as_completed(futs):
            e, n = futs[fut]
            done += 1
            chars += n
            try:
                flagged += fut.result() == "da_rivedere"
            except Exception as err:  # la voce resta senza file: la ripresa la rifà
                errors += 1
                print(f"[{label}] ERRORE {e['category']}/{e['slug']}: {err!r}", flush=True)
            if done % 50 == 0 or done == len(todo):
                el = time.time() - t0
                print(f"[{label}] {done}/{len(todo)} in {el:.0f}s, {chars / el:.0f} caratteri/s, "
                      f"mancano ~{(total - chars) / max(1, chars / el) / 60:.0f} min, "
                      f"da rivedere {flagged}, errori {errors}", flush=True)
    return errors


def proposed_names(entries, out):
    """Nomi proposti dal modello nella prima passata, per i rimandi nei testi."""
    terms = {}
    for e in entries:
        rec = load_rec(out, e)
        f = ((rec or {}).get("campi") or {}).get("name")
        if f and not f["problemi"] and f["it"].lower() != e["name_en"].lower():
            terms.setdefault(e["name_en"], {"it": f["it"], "nome": True})
    return terms


def summarize(out):
    tot = {}
    for p in sorted(out.glob("*/*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        c = tot.setdefault(r["category"], {"voci": 0, "ok": 0, "da_rivedere": 0, "token": 0, "problemi": {}})
        c["voci"] += 1
        c[r["stato"]] += 1
        for f in r["campi"].values():
            c["token"] += f["token"]
            for x in f["problemi"]:
                c["problemi"][x["tipo"]] = c["problemi"].get(x["tipo"], 0) + 1
    write_json(out / "_summary.json", tot)
    print(json.dumps(tot, ensure_ascii=False, indent=1))


def shard_of(entry, n):
    return int(hashlib.sha1(f"{entry['category']}/{entry['slug']}".encode()).hexdigest(), 16) % n


def parse_shard(text):
    """"i/n" -> (i, n); vuoto -> None."""
    text = (text or "").strip()
    if not text:
        return None
    i, n = (int(x) for x in text.split("/"))
    if not 0 <= i < n:
        raise ValueError(f"parte non valida: {text}")
    return i, n


def parse_retry(text):
    """"" -> False, "tutti" -> True, "a,b" -> {"a", "b"}."""
    if not text:
        return False
    return True if text == "tutti" else {x.strip() for x in text.split(",") if x.strip()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/content/out/translate_batch")
    ap.add_argument("--inputs", default=str(HERE / "inputs"))
    ap.add_argument("--categories", default="", help="elenco separato da virgole (predefinito: tutte)")
    ap.add_argument("--shard", default="", help="i/n: solo la parte i di n (anche dal file mt_shard)")
    ap.add_argument("--skip-books", default="", help="sigle o nomi di manuali da saltare, separati da virgole")
    ap.add_argument("--limit", type=int, default=0, help="solo le prime N voci (prova)")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--retry-flagged", nargs="?", const="tutti", default="",
                    help="ritraduce i campi con problemi tradotti con un prompt precedente; facoltativo un elenco "
                         "di tipi separati da virgole (per esempio termine_mancante,tag_blocco)")
    ap.add_argument("--ricontrolla", action="store_true",
                    help="con --retry-flagged: rivaluta anche i campi senza problemi registrati, con i controlli di oggi")
    ap.add_argument("--no-server", action="store_true", help="usa un server vLLM già acceso")
    ap.add_argument("--dry-run", action="store_true", help="non traduce: mostra quante voci restano e un prompt")
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()
    global RICONTROLLA
    RICONTROLLA = a.ricontrolla
    out = Path(a.out)
    a.retry_flagged = parse_retry(a.retry_flagged)
    if a.summary_only:
        return summarize(out)
    inp = Path(a.inputs)
    entries = [json.loads(line) for line in (inp / "mt_batch.jsonl").read_text(encoding="utf-8").splitlines() if line]
    terms = json.loads((inp / "mt_terms.json").read_text(encoding="utf-8"))
    cats = {c for c in a.categories.split(",") if c}
    skip = {s.strip().lower() for s in a.skip_books.split(",") if s.strip()}
    entries = [e for e in entries if (not cats or e["category"] in cats)
               and not {str(e.get("source") or "").lower(), str(e.get("source_book") or "").lower()} & skip]
    shard = parse_shard(a.shard or ((HERE / "mt_shard").read_text() if (HERE / "mt_shard").exists() else ""))
    if shard:
        entries = [e for e in entries if shard_of(e, shard[1]) == shard[0]]
        print(f"parte {shard[0]}/{shard[1]}: {len(entries)} voci", flush=True)
    if a.limit:
        entries = entries[:a.limit]
    index = mc.TermIndex(terms)
    names = [e for e in entries if "name" in e["fields"] and e["name_en"] not in terms]
    texts = [e for e in entries if set(e["fields"]) - {"name"}]
    text_fields = lambda e: [f for f in e["fields"] if f != "name"]

    if a.dry_run:
        n = sum(bool(todo_fields(e, load_rec(out, e), ["name"], a.retry_flagged, index)) for e in names)
        t = sum(bool(todo_fields(e, load_rec(out, e), text_fields(e), a.retry_flagged, index)) for e in texts)
        print(f"nomi da fare {n}, voci con testo da fare {t}, termini {len(terms)}")
        if a.retry_flagged:
            kinds = {}
            for e in entries:
                rec = load_rec(out, e)
                for f, d in ((rec or {}).get("campi") or {}).items():
                    if f in e["fields"] and needs_retry(e, f, rec, d, a.retry_flagged, index):
                        for k in {p["tipo"] for p in current_problems(e, f, d, index)}:
                            kinds[k] = kinds.get(k, 0) + 1
            print("campi da ritradurre, per tipo di problema:", json.dumps(kinds, ensure_ascii=False))
        if texts:
            e = texts[0]
            prot = mt_units.protect(mc.compact(e["fields"][text_fields(e)[0]]))[0]
            part = mc.split_html(index.presubstitute(prot)[0])[0]
            print(SYSTEM, "\n-----\n", build_user(part, index.find(part), {}))
        return None

    import vllm_server
    from openai import OpenAI
    proc = None if a.no_server else vllm_server.start(MODEL, VLLM_ARGS)
    client = OpenAI(base_url=vllm_server.BASE_URL, api_key="x", timeout=900, max_retries=3)
    s = dict(SAMPLING)
    extra = s.pop("extra_body")

    def complete(system, user, max_tokens):
        r = client.chat.completions.create(model="m", max_tokens=max_tokens, extra_body=extra, **s,
                                           messages=[{"role": "system", "content": system},
                                                     {"role": "user", "content": user}])
        return r.choices[0].message.content or "", r.usage.completion_tokens, r.choices[0].finish_reason

    errors = 0
    try:
        errors += run_pass("nomi", names, lambda e: ["name"], lambda e, f: translate_name(e, complete),
                           out, a.workers, a.retry_flagged, index)
        prop = mc.TermIndex({k: v for k, v in proposed_names(entries, out).items() if k not in terms})
        errors += run_pass("testi", texts, text_fields,
                           lambda e, f: translate_field(e["fields"][f], complete, index, prop),
                           out, a.workers, a.retry_flagged, index)
    finally:
        if proc:
            vllm_server.stop(proc)
    summarize(out)
    print(f"FINE, errori {errors}" + (": rilanciare lo stesso comando per riprendere" if errors else ""), flush=True)


if __name__ == "__main__":
    main()
