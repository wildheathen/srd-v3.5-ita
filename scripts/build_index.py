"""Indice leggero e testo a pezzi per le sezioni grandi dell'app (issue #38).

Per ogni sezione grande (incantesimi, talenti, classi, mostri, regole) scrive, sotto la cartella dei dati del sito:

- ``index/<sezione>.json``: le voci con i soli campi che servono a lista, filtri, ordinamento e badge della fonte,
  più ``_k``, il numero del pezzo che contiene la voce intera;
- ``index/<lingua>/<sezione>.json``: gli stessi campi presi dall'overlay della lingua (nome tradotto, scuola, tipo...);
- ``detail/<sezione>/<k>.json`` e ``detail/<lingua>/<sezione>/<k>.json``: le voci intere, base e overlay,
  divise in pezzi di circa ``SHARD_BYTES`` byte (voci consecutive, nell'ordine del file);
- ``index/manifest.json``: le sezioni divise, il numero di pezzi e ``version``, un'impronta dei file dei dati
  pubblicati (sezioni, overlay, catalogo, indice e pezzi) che il service worker usa come nome della cache dei
  dati: se resta uguale, i dati salvati per l'uso offline sono identici a quelli sul server.

I file interi ``<sezione>.json`` e ``i18n/<lingua>/<sezione>.json`` restano: li usa la ricerca nella descrizione
e l'esportazione CSV dello Stato traduzioni. L'app, se ``index/manifest.json`` manca (copia locale senza build),
carica i file interi come prima.

Uso: python scripts/build_index.py --data <cartella dati> --out <cartella dati del sito>
(di solito lo chiama scripts/build_site.py).
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Campi della lista e dei filtri, oltre a COMMON. Tenere allineato con getMeta, populate*Filters,
# renderResults, cardColor, renderSourceBadge e le liste Preparati/Appresi di frontend/app.js.
SPLIT = {
    'spells': ['school', 'level'],
    'feats': ['type'],
    'classes': ['is_prestige', 'hit_die'],
    'monsters': ['type', 'challenge_rating'],
    'rules': [],
}
# language: in Italian the app merges the machine translation (it-machine) only where the overlay is not Italian
COMMON = ['slug', 'name', 'source', 'source_book', 'book_id', 'edition', 'language']
SHARD_BYTES = 150_000

# File dei dati che entrano nell'impronta: le sezioni, gli overlay e il catalogo dei manuali.
# Lo stato delle traduzioni ha la data di generazione e l'app lo chiede sempre alla rete.
VERSION_FILES = ['spells', 'feats', 'skills', 'classes', 'races', 'equipment', 'monsters', 'rules', 'sources',
                 'class-names', 'books-master']


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def dump(obj, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    path.write_bytes(raw)
    return raw


def entry_size(e):
    return len(json.dumps(e, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))


def shard_numbers(entries, limit=SHARD_BYTES):
    """Numero del pezzo per ogni voce: voci consecutive finché il pezzo non supera `limit` byte."""
    out, k, size = [], 0, 0
    for e in entries:
        s = entry_size(e)
        if size and size + s > limit:
            k, size = k + 1, 0
        out.append(k)
        size += s
    return out


def pick(entry, fields):
    return {f: entry[f] for f in fields if f in entry}


def languages(data_dir):
    root = Path(data_dir) / 'i18n'
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []


def data_version(data_dir, generated=()):
    """Impronta dei dati letti dall'app (sezioni, overlay, catalogo) e dei file generati (nome, byte):
    cambia solo se cambia un file che l'app può leggere, anche solo il formato dell'indice."""
    data_dir = Path(data_dir)
    h = hashlib.sha256()
    files = [data_dir / f'{n}.json' for n in VERSION_FILES]
    files += sorted((data_dir / 'i18n').glob('*/*.json')) if (data_dir / 'i18n').exists() else []
    for f in files:
        if f.exists():
            h.update(f.relative_to(data_dir).as_posix().encode('utf-8') + b'\0')
            h.update(f.read_bytes())
    for name, raw in sorted(generated):
        h.update(name.encode('utf-8') + b'\0')
        h.update(raw)
    return h.hexdigest()[:12]


def build(data_dir, out_dir, limit=SHARD_BYTES):
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    langs = languages(data_dir)
    split = {}
    generated = []

    def write(obj, rel):
        generated.append((rel, dump(obj, out_dir / rel)))

    for cat, extra in SPLIT.items():
        base_path = data_dir / f'{cat}.json'
        if not base_path.exists():
            continue
        base = load(base_path)
        fields = COMMON + extra
        ks = shard_numbers(base, limit)
        shard_of = {e['slug']: k for e, k in zip(base, ks)}
        n = (max(ks) + 1) if ks else 0

        write([{**pick(e, fields), '_k': k} for e, k in zip(base, ks)], f'index/{cat}.json')
        shards = [[] for _ in range(n)]
        for e, k in zip(base, ks):
            shards[k].append(e)
        for k, part in enumerate(shards):
            write(part, f'detail/{cat}/{k}.json')

        for lang in langs:
            ov_path = data_dir / 'i18n' / lang / f'{cat}.json'
            overlay = [o for o in (load(ov_path) if ov_path.exists() else []) if o.get('slug') in shard_of]
            # language: the app merges the machine translation (it-machine) only where the overlay is not Italian
            write([p for p in (pick(o, fields) for o in overlay) if len(p) > 1], f'index/{lang}/{cat}.json')
            ov_shards = [[] for _ in range(n)]
            for o in overlay:
                ov_shards[shard_of[o['slug']]].append(o)
            for k, part in enumerate(ov_shards):
                write(part, f'detail/{lang}/{cat}/{k}.json')
        split[cat] = {'shards': n}
    manifest = {'version': data_version(data_dir, generated), 'split': split}
    dump(manifest, out_dir / 'index' / 'manifest.json')
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data', default=str(ROOT / 'data'), help='cartella dei dati di partenza')
    ap.add_argument('--out', required=True, help='cartella dei dati del sito (es. _site/data)')
    args = ap.parse_args(argv)
    m = build(args.data, args.out)
    print(f"version {m['version']}: " + ', '.join(f"{c} {v['shards']} pezzi" for c, v in m['split'].items()))


if __name__ == '__main__':
    main()
