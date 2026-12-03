"""Confronto rapido di modelli di embedding multilingue su domande di D&D (italiano e inglese).

Ingresso: inputs/embed_corpus.jsonl (incantesimi e talenti) e inputs/embed_queries.json.
Uscita: /content/out/embed/summary.json con recall@5, recall@10 e MRR per modello.

Uso: python /content/cb/embed_bench.py [--models e5,bge,qwen06,qwen4] [--cpu]
Con --cpu, per ogni modello misura anche in un processo separato su CPU (come nel connettore):
parametri, RAM occupata dopo il caricamento e millisecondi per domanda (pesi float32).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

MODELS = {
    "e5": {"hf": "intfloat/multilingual-e5-large", "q": "query: ", "d": "passage: "},
    "e5i": {"hf": "intfloat/multilingual-e5-large-instruct",
            "q": "Instruct: Given a question about Dungeons & Dragons rules, retrieve the matching spell or feat\nQuery: ", "d": ""},
    "bge": {"hf": "BAAI/bge-m3", "q": "", "d": ""},
    "qwen06": {"hf": "Qwen/Qwen3-Embedding-0.6B", "q_prompt": "query", "d": ""},
    "qwen4": {"hf": "Qwen/Qwen3-Embedding-4B", "q_prompt": "query", "d": ""},
    # aggiunti a dicembre 2026; "auto" usa il prompt "query" dichiarato dal modello, se c'è
    "harrier06": {"hf": "microsoft/harrier-oss-v1-0.6b", "q_prompt": "web_search_query", "d": ""},  # dalla scheda del modello
    "harrier270": {"hf": "microsoft/harrier-oss-v1-270m", "q_prompt": "web_search_query", "d": ""},
    "granite311": {"hf": "ibm-granite/granite-embedding-311m-multilingual-r2", "q_prompt": "auto", "d": ""},
    "granite97": {"hf": "ibm-granite/granite-embedding-97m-multilingual-r2", "q_prompt": "auto", "d": ""},
}


def encode_queries(m, cfg, qs, **kw):
    prompt = cfg.get("q_prompt")
    if prompt == "auto":
        prompt = "query" if "query" in (getattr(m, "prompts", None) or {}) else None
    if prompt:
        return m.encode(qs, prompt_name=prompt, normalize_embeddings=True, **kw)
    return m.encode([cfg.get("q", "") + q for q in qs], normalize_embeddings=True, **kw)


def cpu_probe(key, queries_file="embed_queries.json"):
    """Processo separato: RAM e tempi su CPU, come li vedrebbe il connettore."""
    import os
    import psutil
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(4)
    proc = psutil.Process(os.getpid())
    base = proc.memory_info().rss
    t0 = time.time()
    m = SentenceTransformer(MODELS[key]["hf"], device="cpu")
    load = time.time() - t0
    params = sum(p.numel() for p in m.parameters())
    after = proc.memory_info().rss
    qs = [q["q"] for q in json.loads((HERE / "inputs" / queries_file).read_text(encoding="utf-8"))]
    encode_queries(m, MODELS[key], qs[:2])  # riscaldamento
    t1 = time.time()
    for q in qs:
        encode_queries(m, MODELS[key], [q])
    ms = (time.time() - t1) / len(qs) * 1000
    peak = proc.memory_info().rss
    print(json.dumps({"parametri_M": round(params / 1e6), "pesi_fp16_GB": round(params * 2 / 1e9, 2),
                      "ram_caricato_GB": round((after - base) / 1e9, 2), "ram_dopo_domande_GB": round((peak - base) / 1e9, 2),
                      "ms_per_domanda_4thread": round(ms), "caricamento_s": round(load, 1)}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="e5,e5i,bge,qwen06,qwen4")
    ap.add_argument("--out", default="/content/out/embed")
    ap.add_argument("--cpu", action="store_true", help="misura anche RAM e tempi su CPU")
    ap.add_argument("--cpu-probe", help=argparse.SUPPRESS)
    ap.add_argument("--corpus", default="embed_corpus.jsonl", help="file in inputs/ (embed_corpus_it.jsonl: testo italiano dove c'è)")
    ap.add_argument("--queries", default="embed_queries.json", help="file in inputs/ (embed_queries_it.json: solo italiano)")
    a = ap.parse_args()
    if a.cpu_probe:
        return cpu_probe(a.cpu_probe, a.queries)
    import torch
    from sentence_transformers import SentenceTransformer

    corpus = [json.loads(l) for l in (HERE / "inputs" / a.corpus).read_text(encoding="utf-8").splitlines()]
    queries = json.loads((HERE / "inputs" / a.queries).read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {"corpus": len(corpus), "domande": len(queries), "file": [a.corpus, a.queries], "modelli": {}}
    for key in a.models.split(","):
        cfg = MODELS[key]
        t0 = time.time()
        try:
            m = SentenceTransformer(cfg["hf"], device="cuda", model_kwargs={"torch_dtype": torch.float16})
            m.max_seq_length = 512
            D = m.encode([cfg["d"] + c["text"] for c in corpus], batch_size=128, normalize_embeddings=True,
                         convert_to_tensor=True)
            qs = [q["q"] for q in queries]
            Q = encode_queries(m, cfg, qs, convert_to_tensor=True)
            top = (Q @ D.T).topk(20, dim=1).indices.cpu().tolist()
        except Exception as e:
            summary["modelli"][key] = {"errore": str(e)}
            print(f"[{key}] FALLITO: {e}", flush=True)
            continue
        r5 = r10 = mrr = 0
        per = []
        for q, idx in zip(queries, top):
            ids = [corpus[i]["id"] for i in idx]
            ranks = [ids.index(e) + 1 for e in q["expect"] if e in ids]
            best = min(ranks) if ranks else None
            r5 += bool(best and best <= 5)
            r10 += bool(best and best <= 10)
            mrr += 1 / best if best else 0
            per.append({"q": q["q"], "atteso": q["expect"], "posizione": best, "primi5": ids[:5]})
        n = len(queries)
        summary["modelli"][key] = {"hf": cfg["hf"], "recall@5": round(r5 / n, 3), "recall@10": round(r10 / n, 3),
                                   "mrr": round(mrr / n, 3), "secondi": round(time.time() - t0, 1)}
        (out / f"{key}_dettaglio.json").write_text(json.dumps(per, ensure_ascii=False, indent=1), encoding="utf-8")
        del m, D, Q
        torch.cuda.empty_cache()
        if a.cpu:
            r = subprocess.run([sys.executable, __file__, "--cpu-probe", key, "--queries", a.queries], capture_output=True, text=True)
            try:
                summary["modelli"][key]["cpu"] = json.loads(r.stdout.strip().splitlines()[-1])
            except (IndexError, ValueError):
                summary["modelli"][key]["cpu"] = {"errore": (r.stderr or r.stdout)[-500:]}
        print(f"[{key}] {summary['modelli'][key]}", flush=True)
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
