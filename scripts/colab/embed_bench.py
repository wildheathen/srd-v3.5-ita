"""Confronto rapido di modelli di embedding multilingue su domande di D&D (italiano e inglese).

Ingresso: inputs/embed_corpus.jsonl (incantesimi e talenti) e inputs/embed_queries.json.
Uscita: /content/out/embed/summary.json con recall@5, recall@10 e MRR per modello.

Uso: python /content/cb/embed_bench.py [--models e5,bge,qwen06,qwen4]
"""
import argparse
import json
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
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="e5,e5i,bge,qwen06,qwen4")
    ap.add_argument("--out", default="/content/out/embed")
    a = ap.parse_args()
    import torch
    from sentence_transformers import SentenceTransformer

    corpus = [json.loads(l) for l in (HERE / "inputs" / "embed_corpus.jsonl").read_text(encoding="utf-8").splitlines()]
    queries = json.loads((HERE / "inputs" / "embed_queries.json").read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {"corpus": len(corpus), "domande": len(queries), "modelli": {}}
    for key in a.models.split(","):
        cfg = MODELS[key]
        t0 = time.time()
        try:
            m = SentenceTransformer(cfg["hf"], device="cuda", model_kwargs={"torch_dtype": torch.float16})
            m.max_seq_length = 512
            D = m.encode([cfg["d"] + c["text"] for c in corpus], batch_size=128, normalize_embeddings=True,
                         convert_to_tensor=True)
            qs = [q["q"] for q in queries]
            if "q_prompt" in cfg:
                Q = m.encode(qs, prompt_name=cfg["q_prompt"], normalize_embeddings=True, convert_to_tensor=True)
            else:
                Q = m.encode([cfg["q"] + q for q in qs], normalize_embeddings=True, convert_to_tensor=True)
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
        print(f"[{key}] {summary['modelli'][key]}", flush=True)
        del m, D, Q
        torch.cuda.empty_cache()
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
