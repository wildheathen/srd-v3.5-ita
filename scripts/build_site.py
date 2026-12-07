"""Costruisce il sito per GitHub Pages in una cartella (di solito _site), come il passo "Build site" del deploy.

- index.html con ``?v=<commit>`` su ogni file locale (CSS, JS, icone, manifest) e con ``window.CB_VERSION = '<commit>'``, che
  i18n.js aggiunge a ogni altro file chiesto (testi dell'interfaccia, dati, overlay, indice): mai file di due
  deploy insieme (GitHub Pages fa tenere al browser una copia per 10 minuti);
- frontend, catalogo.html, i dati dell'app e gli overlay, il manifest dell'app (manifest.webmanifest) e le icone;
- indice leggero e testo a pezzi delle sezioni grandi (scripts/build_index.py);
- sw.js con la versione dell'app (il commit) e quella dei dati (impronta dei file): quando cambia una delle due il
  browser installa il nuovo service worker, che butta la cache vecchia corrispondente.

Prova in locale: python scripts/build_site.py --out _site && python -m http.server -d _site 8000
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index  # noqa: E402

DATA_FILES = ['spells', 'feats', 'races', 'equipment', 'classes', 'monsters', 'rules', 'skills', 'sources',
              'class-names', 'books-master', 'translation-status']


def commit_sha(root):
    try:
        return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=root, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return 'dev'


def cache_bust(html, version):
    html = re.sub(r'((?:href|src)="(?!https?:|//|data:|#)[^"?#]+)"', rf'\g<1>?v={version}"', html)
    html, n = re.subn(r"window\.CB_VERSION = '[^']*'", f"window.CB_VERSION = '{version}'", html)
    if n != 1:
        raise SystemExit("index.html: manca window.CB_VERSION = '...' (versione dell'app per i file chiesti)")
    return html


def build(out, root=ROOT, version=None):
    root, out = Path(root), Path(out)
    version = version or commit_sha(root)
    if out.exists():
        shutil.rmtree(out)
    (out / 'data').mkdir(parents=True)
    (out / 'frontend' / 'i18n').mkdir(parents=True)

    (out / 'index.html').write_text(cache_bust((root / 'index.html').read_text(encoding='utf-8'), version),
                                    encoding='utf-8')
    # every script and style sheet of the app (app.js, i18n.js, text-index.js, tables.js, style.css...)
    for f in sorted((root / 'frontend').glob('*.js')) + sorted((root / 'frontend').glob('*.css')):
        shutil.copy(f, out / 'frontend' / f.name)
    for f in (root / 'frontend' / 'i18n').glob('*.json'):
        shutil.copy(f, out / 'frontend' / 'i18n' / f.name)
    if (root / 'frontend' / 'icons').exists():
        shutil.copytree(root / 'frontend' / 'icons', out / 'frontend' / 'icons')
    if (root / 'catalogo.html').exists():
        shutil.copy(root / 'catalogo.html', out / 'catalogo.html')
    if (root / 'manifest.webmanifest').exists():
        app = json.loads((root / 'manifest.webmanifest').read_text(encoding='utf-8'))
        for icon in app['icons']:
            icon['src'] += f'?v={version}'
        (out / 'manifest.webmanifest').write_text(json.dumps(app, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    data = root / 'data'
    for name in DATA_FILES:
        shutil.copy(data / f'{name}.json', out / 'data' / f'{name}.json')
    for f in data.glob('translation-status-*.json'):
        shutil.copy(f, out / 'data' / f.name)
    if (data / 'i18n').exists():
        shutil.copytree(data / 'i18n', out / 'data' / 'i18n')

    manifest = build_index.build(out / 'data', out / 'data')
    sw = (root / 'sw.js').read_text(encoding='utf-8')
    sw = sw.replace('__APP_VERSION__', version).replace('__DATA_VERSION__', manifest['version'])
    (out / 'sw.js').write_text(sw, encoding='utf-8')
    return {'app': version, 'data': manifest['version'], 'split': manifest['split']}


def precache_list(sw_text):
    """I file che il service worker salva all'installazione (righe CORE e EXTRA di sw.js), con ?v= risolto.
    Senza build (APP_VERSION segnaposto) il service worker non aggiunge ?v=: qui si legge solo il sw.js costruito."""
    version = re.search(r"const APP_VERSION = '([^']*)'", sw_text).group(1)
    files = []
    for name in ('CORE', 'EXTRA'):
        block = re.search(rf'const {name} = \[(.*?)\];', sw_text, re.S).group(1)
        block = re.sub(r"'([^']*)'\s*\+\s*V\b", lambda m: f"'{m.group(1)}?v={version}'", block)
        files += re.findall(r"'([^']*)'", block)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', default=str(ROOT / '_site'))
    ap.add_argument('--version', help='versione dell\'app (di default il commit corto)')
    args = ap.parse_args(argv)
    info = build(args.out, version=args.version)
    print(f"app {info['app']}, dati {info['data']}; "
          + ', '.join(f"{c} {v['shards']} pezzi" for c, v in info['split'].items()))


if __name__ == '__main__':
    main()
