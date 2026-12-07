#!/usr/bin/env python3
"""Genera data/class-names.json: una chiave per ogni classe e dominio che compare nel livello degli incantesimi.

Il campo `level` degli incantesimi scrive la stessa classe in più modi: "Cleric 1" nei dati inglesi,
"Chierico 1" oppure ancora "Cleric 1" nell'overlay italiano. I menu dei filtri dell'app leggevano questi nomi così
com'erano, con doppioni (Cleric/Chierico) e domini mescolati alle classi (#35).

La tabella ha come chiave il nome inglese; per ogni voce:
- `kind`: "base", "prestige" o "domain";
- `it`: il nome italiano (manca se è uguale all'inglese);
- `aliases`: altre grafie trovate nei dati (manca se non ce ne sono);
- `evidence`: per un dominio presente solo nei dati italiani, le pagine lette che provano il nome inglese (#44): file
  sotto data/ (`text-en/<libro>/pNNN.json` o `ocr/<libro>/pNNN.json`), `book`, `language`, `page_pdf`, `page`
  (pagina stampata, se nota) e `quote`, la citazione, che deve comparire nel testo della pagina;
- `uncertain`: true se la chiave inglese di un dominio presente solo nei dati italiani è una deduzione, con il motivo
  in `uncertain_reason`.

Da dove vengono i nomi:
- classi: data/classes.json (nome inglese, `is_prestige`) e data/i18n/it/classes.json (nome italiano), più le poche
  classi che non stanno in classes.json (EXTRA_CLASSES);
- domini: l'elenco DOMAINS qui sotto (i 22 dell'SRD, più quelli che compaiono solo nell'overlay italiano), con le
  prove DOMAIN_EVIDENCE e i motivi dei dubbi UNCERTAIN_REASONS;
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
    'Darkness': ('Fosche Tenebre', False), 'Deathbound': ('Legame Mortale', False), 'Demonic': ('Demoniaco', False),
    'Dragon': ('Drago', False), 'Endurance': ('Vigore', False), 'Entropy': ('Entropia', False),
    'Fate': ('Destino', True), 'Herald': ('Araldi', False), 'Fey': ('Folletti', False), 'Fury': ('Furia', True), 'Glory': ('Gloria', False),
    'Greed': ('Bramosia', False), 'Hatred': ('Rancore', False), 'Hunger': ('Fame', False), 'Joy': ('Gioia', False),
    'Liberation': ('Liberazione', False), 'Madness': ('Follia', False), 'Mind': ('Mente', False),
    'Pact': ('Patto', False), 'Pleasure': ('Piacere', False), 'Purification': ('Purificazione', False),
    'Slime': ('Melme', False), 'Temptation': ('Tentazione', False), 'Weather': ('Tempo Atmosferico', False),
    'Wrath': ('Collera', False),
}

# Prove del nome inglese dei domini che compaiono solo nell'overlay italiano (#44): (file sotto data/, citazione).
# La citazione deve stare nel testo della pagina (spazi compattati); libro e pagine si leggono dal file.
DOMAIN_EVIDENCE = {
    # darkbolt: nell'overlay viene da Signori della Follia (LoM, senza testo inglese); lo stesso incantesimo nello Spell
    # Compendium è del dominio Darkness. «Fosche Tenebre» è la resa italiana di «Vile Darkness» (OCR BE p003).
    'Darkness': [
        ('text-en/SpC/p058.json', 'DARKBOLT Evocation [Darkness] Level: Darkness 5'),
        ('text-en/SpC/p272.json', 'Darkness Domain Spells 1 Obscuring Mist'),
        ('text-en/SpC/p272.json', '5 Darkbolt'),
    ],
    # refreshment e sustain: Libro delle Imprese Eroiche, inglese e italiano
    'Endurance': [
        ('text-en/BE/p085.json', 'Endurance Domain Spells'),
        ('text-en/BE/p104.json', 'Refreshment Conjuration (Healing) [Good] Level: Apostle of peace 3, bard 3, cleric 3, '
                                 'Endurance 3'),
        ('text-en/BE/p108.json', 'Sustain Transmutation Level: Apostle of peace 4, cleric 4, Endurance 4'),
        ('ocr/BE/p105.json', 'vassallo di Bahamut 3, Vigore 3'),
        ('ocr/BE/p107.json', 'Sostentare Trasmutazione **Livello:** Apostolo di pace 4, chierico 4, Vigore 4'),
    ],
    # cheat, entice gift, phantasmal thief: Draconomicon (stessi livelli dell'overlay) e Spell Compendium
    'Greed': [
        ('text-en/Dr/p107.json', 'Greed Domain Spells 1 Cheat'),
        ('text-en/Dr/p109.json', 'Cheat Transmutation [Evil] Level: Brd 1, Greed 1, Sor/Wiz 1'),
        ('text-en/Dr/p113.json', 'Entice Gift Enchantment [Mind-Affecting] Level: Greed 2, Sor/Wiz 2'),
        ('text-en/Dr/p114.json', 'Phantasmal Thief Conjuration (Creation) Level: Greed 8, Sor/Wiz 8'),
        ('text-en/SpC/p275.json', 'Greed Domain Spells'),
    ],
    # aspect of the deity, greater: Libro delle Imprese Eroiche, inglese e italiano
    'Herald': [
        ('text-en/BE/p086.json', 'Herald Domain Spells'),
        ('text-en/BE/p090.json', 'Level: Apostle of peace 9, exalted arcan- ist 9, Herald 9'),
        ('ocr/BE/p091.json', 'Apostolo di pace 9, Araldi 9'),
    ],
}

# Perché i domini segnati come incerti in DOMAINS restano incerti (#44)
UNCERTAIN_REASONS = {
    'City': "«Città» viene solo da Razze del Destino (RD), che non ha testo inglese in data/text-en; nessun manuale "
            "letto ha un dominio City o un livello «City N», e i livelli inglesi di dndtools.net non riportano i domini.",
    'Fate': "«Destino» viene da Razze del Destino (RD), senza testo inglese. Il dominio Fate esiste (CW p. 115, SpC "
            "p. 274) ma con altri incantesimi (true strike, augury, bestow curse...), e il Perfetto Guerriero italiano "
            "lo chiama «Dominio del Fato» (OCR CW p114): il dominio di RD potrebbe avere un altro nome inglese.",
    'Fury': "«Furia» viene solo da Codex Immondo I (FCI), che non ha testo inglese in data/text-en; nessun manuale letto "
            "ha un dominio Fury o un livello «Fury N».",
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


def page_text(path):
    """Testo di una pagina letta (data/text-en o data/ocr), con gli spazi compattati."""
    return ' '.join((load(path).get('text_raw') or '').split())


def evidence_entries(key, data=DATA):
    """Le prove di DOMAIN_EVIDENCE come voci della tabella; ValueError se una citazione non sta nella sua pagina."""
    out = []
    for rel, quote in DOMAIN_EVIDENCE.get(key, []):
        page = load(data / rel)
        if quote not in page_text(data / rel):
            raise ValueError(f'{key}: citazione non trovata in data/{rel}: {quote!r}')
        item = {'file': rel, 'book': page['book_id'], 'language': page['language'], 'page_pdf': page['page_pdf']}
        if page.get('page_printed') is not None:
            item['page'] = page['page_printed']
        item['quote'] = quote
        out.append(item)
    return out


def build(data=DATA):
    """Restituisce (tabella, nomi non risolti)."""
    missing = [k for k, (_, unc) in DOMAINS.items() if unc and k not in UNCERTAIN_REASONS]
    both = [k for k, (_, unc) in DOMAINS.items() if unc and k in DOMAIN_EVIDENCE]
    if missing or both:
        raise ValueError(f'domini incerti senza motivo: {missing}; incerti ma con prova: {both}')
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
        if kind == 'domain' and key in DOMAIN_EVIDENCE and 'evidence' not in entry:
            entry['evidence'] = evidence_entries(key, data)
        if uncertain:
            entry['uncertain'] = True
            entry['uncertain_reason'] = UNCERTAIN_REASONS[key]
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
