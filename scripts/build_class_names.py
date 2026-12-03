#!/usr/bin/env python3
"""Genera data/class-names.json: una chiave per ogni classe e dominio che compare nel livello degli incantesimi.

Il campo `level` degli incantesimi scrive la stessa classe in più modi: "Cleric 1" nei dati inglesi,
"Chierico 1" oppure ancora "Cleric 1" nell'overlay italiano. I menu dei filtri dell'app leggevano questi nomi così
com'erano, con doppioni (Cleric/Chierico) e domini mescolati alle classi (#35).

La tabella ha come chiave il nome inglese; per ogni voce:
- `kind`: "base", "prestige" o "domain";
- `it`: il nome italiano (manca se è uguale all'inglese);
- `aliases`: altre grafie trovate nei dati (manca se non ce ne sono);
- `uncertain`: true se la chiave inglese di un dominio presente solo nei dati italiani è una deduzione.

Da dove vengono i nomi:
- classi: data/classes.json (nome inglese, `is_prestige`) e data/i18n/it/classes.json (nome italiano), più le poche
  classi che non stanno in classes.json (EXTRA_CLASSES);
- domini: l'elenco DOMAINS qui sotto (i 22 dell'SRD, più quelli che compaiono solo nell'overlay italiano);
- grafie in più: ALIASES.

Uso:
    python scripts/build_class_names.py           # scrive data/class-names.json
    python scripts/build_class_names.py --check   # non scrive; esce con 1 se un nome non si risolve o il file è vecchio
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
OUT = DATA / 'class-names.json'

# Stessa regola di parseSpellLevels in frontend/app.js: "Classe N", con un'eventuale nota tra parentesi ("Wu Jen 1 (acqua)")
LEVEL_RE = re.compile(r'^(.+?)\s+(\d+)(?:\s*\([^)]*\))?$')

# inglese -> (italiano, deduzione incerta)
DOMAINS = {
    # i 22 domini dell'SRD
    'Air': ('Aria', False), 'Animal': ('Animale', False), 'Chaos': ('Caos', False), 'Death': ('Morte', False),
    'Destruction': ('Distruzione', False), 'Earth': ('Terra', False), 'Evil': ('Male', False),
    'Fire': ('Fuoco', False), 'Good': ('Bene', False), 'Healing': ('Guarigione', False),
    'Knowledge': ('Conoscenza', False), 'Law': ('Legge', False), 'Luck': ('Fortuna', False),
    'Magic': ('Magia', False), 'Plant': ('Vegetale', False), 'Protection': ('Protezione', False),
    'Strength': ('Forza', False), 'Sun': ('Sole', False), 'Travel': ('Viaggio', False),
    'Trickery': ('Inganno', False), 'War': ('Guerra', False), 'Water': ('Acqua', False),
    # presenti solo nell'overlay italiano (Spell Compendium e altri manuali)
    'Celerity': ('Celerità', False), 'Celestial': ('Celestiale', False), 'City': ('Città', True),
    'Cold': ('Freddo', False), 'Corruption': ('Corruzione', False), 'Courage': ('Coraggio', False),
    'Darkness': ('Fosche Tenebre', True), 'Deathbound': ('Legame Mortale', False), 'Demonic': ('Demoniaco', False),
    'Dragon': ('Drago', False), 'Endurance': ('Vigore', True), 'Entropy': ('Entropia', False),
    'Fate': ('Destino', True), 'Herald': ('Araldi', True), 'Fey': ('Folletti', False), 'Fury': ('Furia', True), 'Glory': ('Gloria', False),
    'Greed': ('Bramosia', True), 'Hatred': ('Rancore', False), 'Hunger': ('Fame', False), 'Joy': ('Gioia', False),
    'Liberation': ('Liberazione', False), 'Madness': ('Follia', False), 'Mind': ('Mente', False),
    'Pact': ('Patto', False), 'Pleasure': ('Piacere', False), 'Purification': ('Purificazione', False),
    'Slime': ('Melme', False), 'Temptation': ('Tentazione', False), 'Weather': ('Tempo Atmosferico', False),
    'Wrath': ('Collera', False),
}

# classi che compaiono nei livelli ma non in data/classes.json: inglese -> tipo
EXTRA_CLASSES = {
    'Bone Collector': 'prestige', 'Harper Scout': 'prestige', 'Shaman': 'base', 'Sohei': 'base',
}

# nome italiano scelto qui al posto di quello dell'overlay delle classi (che lo lascia in inglese), e grafie in più
IT_NAMES = {'Dread Necromancer': 'Necromante del Terrore'}
ALIASES = {'Dread Necromancer': ['Negromante del Terrore']}


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def level_names(level):
    """Nomi di classe o dominio scritti nel campo level ("Cleric 1, Chierico 2" -> ["Cleric", "Chierico"])."""
    out = []
    for part in re.split(r'[,;]', level or ''):
        m = LEVEL_RE.match(part.strip())
        if m:
            out.append(m.group(1).strip())
    return out


def used_names(data=DATA):
    """Tutti i nomi che compaiono nel livello degli incantesimi, nei dati inglesi e negli overlay."""
    names = set()
    for s in load(data / 'spells.json'):
        names.update(level_names(s.get('level')))
    for overlay in sorted((data / 'i18n').glob('*/spells.json')):
        for s in load(overlay):
            names.update(level_names(s.get('level')))
    return names


def class_catalog(data=DATA):
    """{nome inglese: {"kind", "it"}} dalle classi del database e dal loro overlay italiano."""
    it_names = {o['slug']: o.get('name') for o in load(data / 'i18n/it/classes.json')}
    out = {}
    for c in load(data / 'classes.json'):
        name = c['name'].strip()
        prestige = c.get('is_prestige') in (True, 'True')
        out.setdefault(name, {'kind': 'prestige' if prestige else 'base', 'it': it_names.get(c['slug']) or ''})
    for name, kind in EXTRA_CLASSES.items():
        out.setdefault(name, {'kind': kind, 'it': ''})
    return out


def build(data=DATA):
    """Restituisce (tabella, nomi non risolti)."""
    classes = class_catalog(data)
    lookup = {}  # nome minuscolo -> (chiave, tipo, italiano, incerto)

    def add(name, key, kind, it, uncertain=False):
        lookup.setdefault(name.lower(), (key, kind, it, uncertain))

    for key, (it, unc) in DOMAINS.items():
        add(key, key, 'domain', it, unc)
        add(it, key, 'domain', it, unc)
    for key, info in classes.items():
        it = IT_NAMES.get(key) or info['it']
        add(key, key, info['kind'], it)
        if it:
            add(it, key, info['kind'], it)
        for alias in ALIASES.get(key, []):
            add(alias, key, info['kind'], it)

    table, unresolved = {}, []
    for name in sorted(used_names(data)):
        hit = lookup.get(name.lower())
        if not hit:
            unresolved.append(name)
            continue
        key, kind, it, uncertain = hit
        entry = table.setdefault(key, {'kind': kind})
        if it and it != key:
            entry['it'] = it
        if uncertain:
            entry['uncertain'] = True
        if name not in (key, it):
            entry.setdefault('aliases', [])
            if name not in entry['aliases']:
                entry['aliases'].append(name)
    for entry in table.values():
        if 'aliases' in entry:
            entry['aliases'].sort()
    return dict(sorted(table.items())), unresolved


def render(table):
    return json.dumps(table, ensure_ascii=False, indent=2) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='non scrive; esce con 1 se qualcosa non torna')
    args = ap.parse_args(argv)

    table, unresolved = build()
    kinds = {}
    for e in table.values():
        kinds[e['kind']] = kinds.get(e['kind'], 0) + 1
    print(f"voci: {len(table)} ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))}), "
          f"incerte: {sum(1 for e in table.values() if e.get('uncertain'))}")
    if unresolved:
        print('nomi senza chiave (aggiungerli a DOMAINS, EXTRA_CLASSES o ALIASES):', ', '.join(unresolved))

    text = render(table)
    if args.check:
        stale = not OUT.exists() or OUT.read_text(encoding='utf-8') != text
        if stale:
            print(f'{OUT.relative_to(ROOT)} non è aggiornato: rilanciare senza --check')
        return 1 if unresolved or stale else 0
    if unresolved:
        return 1
    OUT.write_text(text, encoding='utf-8')
    print(f'scritto {OUT.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
