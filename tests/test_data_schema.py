"""Valida i dati veri del repo con gli schemi in schemas/ e controlla che app e Crowdin non cambino."""
import ast
import fnmatch
import importlib
import json
import pathlib
import re
import shutil
import subprocess
import unicodedata
import sys
from collections import Counter

import pytest
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))

import migrate_provenance as mig  # noqa: E402
import provenance as prov  # noqa: E402

SCHEMAS = ['entry-en.schema.json', 'entry-it.schema.json', 'page.schema.json', 'ocr-progress.schema.json']
ALL_CATEGORIES = prov.CATEGORIES + ['equipment']


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def validator(name):
    schema = load(ROOT / 'schemas' / name)
    return Draft202012Validator(schema)


def errors(v, obj, where):
    return [f'{where}: {"/".join(map(str, e.path))} {e.message[:200]}' for e in v.iter_errors(obj)]


def page_files():
    return [p for d in ('ocr', 'text-en') for p in sorted((DATA / d).glob('*/p*.json'))
            if not p.parent.name.startswith('_')]


def bench_page_files():
    return sorted((DATA / 'ocr/_bench').glob('*/*_p*.json'))


def registry_files():
    return [p for p in sorted((DATA / 'ocr-progress').glob('*.json')) if p.name != 'catalogo-pdf.json']


# ── Schemi ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize('name', SCHEMAS)
def test_schema_is_valid_and_versioned(name):
    schema = load(ROOT / 'schemas' / name)
    Draft202012Validator.check_schema(schema)
    assert schema['schema_version'] == prov.SCHEMA_VERSION
    assert prov.SCHEMA_VERSION in schema['$id']


def test_manifest_declares_version_and_existing_schemas():
    m = load(DATA / 'schema-version.json')
    assert m['schema_version'] == prov.SCHEMA_VERSION
    assert {pathlib.Path(s).name for s in m['files'].values()} == set(SCHEMAS)
    for path in ('data/spells.json', 'data/i18n/it/spells.json', 'data/ocr/CW/p040.json',
                 'data/text-en/PH/p000.json', 'data/ocr-progress/CW.json'):
        assert any(fnmatch.fnmatch(path, g) for g in m['files']), path


@pytest.mark.parametrize('cat', ALL_CATEGORIES)
def test_base_entries_match_schema(cat):
    v = validator('entry-en.schema.json')
    errs = [x for e in load(DATA / f'{cat}.json') for x in errors(v, e, e.get('slug'))]
    assert not errs, errs[:10]


@pytest.mark.parametrize('cat', ALL_CATEGORIES)
def test_overlay_entries_match_schema(cat):
    v = validator('entry-it.schema.json')
    errs = [x for e in load(DATA / f'i18n/it/{cat}.json') for x in errors(v, e, e.get('slug'))]
    assert not errs, errs[:10]


def test_pages_match_schema():
    v = validator('page.schema.json')
    files = page_files() + bench_page_files()
    assert files
    errs = [x for p in files for x in errors(v, load(p), p.relative_to(ROOT))]
    assert not errs, errs[:10]


def test_page_file_matches_its_path():
    for p in page_files():
        d = load(p)
        assert (d['book_id'], f"p{d['page_pdf']:03d}.json") == (p.parent.name, p.name)


def test_registries_match_schema():
    v = validator('ocr-progress.schema.json')
    assert registry_files()
    errs = [x for p in registry_files() for x in errors(v, load(p), p.name)]
    assert not errs, errs[:10]


BAD_OVERLAYS = [
    ({'slug': 'a', 'text_origin': 'ufficiale', 'language': 'it'}, 'valore non previsto'),
    ({'slug': 'a', 'text_origin': 'official_en', 'language': 'it'}, 'origine inglese su testo italiano'),
    ({'slug': 'a', 'text_origin': 'unknown'}, 'origine senza lingua'),
    ({'slug': 'a', 'language': 'en', 'text_origin': 'unknown'}, 'fallback con origine italiana'),
    ({'slug': 'a', 'language': 'it'}, 'testo italiano senza origine'),
    ({'slug': 'a', 'language': 'it', 'text_origin': 'machine_from_en'}, 'automatica senza modello e data'),
    ({'slug': 'a', 'language': 'it', 'text_origin': 'unknown', 'translation_model': 'm'}, 'modello su non automatica'),
    ({'slug': 'a', 'page_printed_it': 'pag. 3', 'book_id_it': 'PH'}, 'pagina non numerica'),
    ({'slug': 'a', 'page_printed_it': 3}, 'pagina senza libro'),
    ({'slug': 'a', 'page_printed_en': 3}, 'pagina inglese nella voce italiana'),
    ({'slug': 'a', 'reviewed': 'no'}, 'reviewed non booleano'),
    ({'slug': 'a', 'language': 'mixed', 'text_origin': 'official_it'}, 'misto ma ufficiale'),
    ({'slug': 'a', 'language': 'it', 'text_origin': 'mixed', 'translated_fields': ['check']}, 'origine mista su italiano'),
    ({'slug': 'a', 'language': 'mixed', 'text_origin': 'mixed'}, 'misto senza elenco dei campi'),
    ({'slug': 'a', 'language': 'unknown', 'text_origin': 'official_it'}, 'lingua ignota ma ufficiale'),
    ({'slug': 'a', 'language': 'it', 'text_origin': 'official_it', 'translation_source': 'ocr'}, 'ocr ma ufficiale'),
    ({'slug': 'a', 'language': 'mixed', 'text_origin': 'machine_from_en', 'translated_fields': ['check']}, 'mista automatica senza modello'),
    ({'name': 'A'}, 'senza slug'),
]


@pytest.mark.parametrize('bad,why', BAD_OVERLAYS, ids=[w for _, w in BAD_OVERLAYS])
def test_overlay_schema_rejects(bad, why):
    assert errors(validator('entry-it.schema.json'), bad, why)


def test_overlay_schema_accepts_partial_machine_translation():
    ok = {'slug': 'a', 'language': 'mixed', 'text_origin': 'machine_from_en', 'translated_fields': ['check'],
          'translated_from': 'en', 'translation_model': 'm', 'translation_date': '2026-12-02'}
    assert not errors(validator('entry-it.schema.json'), ok, 'ok')


def test_overlay_schema_accepts_complete_machine_translation():
    ok = {'slug': 'a', 'language': 'it', 'text_origin': 'machine_from_en', 'translated_from': 'en',
          'translation_model': 'google/gemma-4-31B-it', 'translation_date': '2026-12-02',
          'translation_source': 'auto', 'reviewed': False}
    assert not errors(validator('entry-it.schema.json'), ok, 'ok')


BAD_BASES = [
    ({'slug': 'a', 'name': 'A', 'language': 'it', 'text_origin': 'unknown'}, 'base non inglese'),
    ({'slug': 'a', 'name': 'A', 'language': 'en', 'text_origin': 'official_it'}, 'origine italiana su base'),
    ({'slug': 'a', 'name': 'A', 'language': 'en'}, 'lingua senza origine'),
    ({'slug': 'a', 'name': 'A', 'page_printed_it': 3}, 'pagina italiana nella base'),
    ({'slug': 'a', 'name': 'A', 'book_id': 'PH', 'page_printed_en': 0}, 'pagina zero'),
    ({'slug': 'a', 'name': 'A', 'edition': '4.0'}, 'edizione non prevista'),
]


@pytest.mark.parametrize('bad,why', BAD_BASES, ids=[w for _, w in BAD_BASES])
def test_base_schema_rejects(bad, why):
    assert errors(validator('entry-en.schema.json'), bad, why)


@pytest.mark.parametrize('change', [{'language': 'fr'}, {'stato': 'boh'}, {'date': 'ieri'}, {'page_pdf': -1},
                                    {'book_id': ''}, {'schema_version': '9.9.9'}])
def test_page_schema_rejects(change):
    good = {'book_id': 'PH', 'page_pdf': 3, 'page_printed': None, 'language': 'en', 'engine': 'x',
            'date': '2026-12-02', 'text_raw': ''}
    v = validator('page.schema.json')
    assert not errors(v, good, 'ok')
    assert errors(v, dict(good, **change), 'bad')


def rec_keys(script):
    """Chiavi del dizionario `rec` scritto da uno script Colab (letto senza eseguirlo)."""
    tree = ast.parse((ROOT / 'scripts/colab' / script).read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                and getattr(node.targets[0], 'id', '') == 'rec'):
            return {k.value for k in node.value.keys}
    raise AssertionError(f'{script}: rec non trovato')


@pytest.mark.parametrize('script', ['ocr_batch.py', 'extract_text.py'])
def test_page_schema_covers_what_colab_scripts_write(script):
    schema = load(ROOT / 'schemas/page.schema.json')
    keys = rec_keys(script)
    assert keys <= set(schema['properties'])
    assert set(schema['required']) <= keys


# ── Dati migrati ─────────────────────────────────────────────────────────

def test_migration_of_real_data_is_idempotent(tmp_path):
    """Su una copia dei dati veri: dopo una migrazione, la seconda non cambia niente.

    Non si pretende che il repo sia già migrato: un import da Crowdin non deve bloccare il deploy.
    """
    for rel in ('data/i18n/it', 'data/5clone', 'sources/srd', 'sources/pdf-ita'):
        shutil.copytree(ROOT / rel, tmp_path / rel)
    (tmp_path / 'sources/contrib').mkdir()
    shutil.copy(ROOT / 'sources/contrib/5clone_spells_raw.json', tmp_path / 'sources/contrib')
    for f in DATA.glob('*.json'):
        shutil.copy(f, tmp_path / 'data')
    strip_all(tmp_path)  # si parte da zero: partire da dati già migrati nasconde i difetti
    assert mig.migrate(tmp_path)['changed']
    assert mig.migrate(tmp_path)['changed'] == []


@pytest.mark.parametrize('cat', prov.CATEGORIES)
def test_every_base_entry_declares_language_and_origin(cat):
    missing = [e['slug'] for e in load(DATA / f'{cat}.json') if 'text_origin' not in e or 'language' not in e]
    assert not missing, missing[:10]


@pytest.mark.parametrize('cat', prov.CATEGORIES)
def test_every_overlay_with_text_declares_language(cat):
    missing = [e['slug'] for e in load(DATA / f'i18n/it/{cat}.json')
               if 'language' not in e and any(e.get(f) for f in prov.MAIN_TEXT[cat])]
    assert not missing, missing[:10]


@pytest.mark.parametrize('cat', prov.CATEGORIES)
def test_ocr_text_is_not_official(cat):
    bad = [e['slug'] for e in load(DATA / f'i18n/it/{cat}.json')
           if e.get('translation_source') == 'ocr' and e.get('text_origin') == 'official_it']
    assert not bad, bad[:10]


def test_book_ids_exist_in_catalog():
    known = set(load(DATA / 'sources.json'))
    used = set()
    for cat in prov.CATEGORIES:
        used.update(e['book_id'] for e in load(DATA / f'{cat}.json') if 'book_id' in e)
        used.update(e['book_id_it'] for e in load(DATA / f'i18n/it/{cat}.json') if 'book_id_it' in e)
    used.update(load(p)['book_id'] for p in page_files() + registry_files())
    assert used <= known, used - known


def test_fireball_pages_are_separate():
    en = next(e for e in load(DATA / 'spells.json') if e['slug'] == 'fireball')
    it = next(e for e in load(DATA / 'i18n/it/spells.json') if e['slug'] == 'fireball')
    assert (en.get('book_id'), en.get('page_printed_en')) == ('PH', 231)
    assert (it.get('book_id_it'), it.get('page_printed_it')) == ('PH', 266)


def test_listen_skill_and_trick_are_separate():
    """Avevano lo stesso slug: l'overlay mescolava l'abilità (PHB p. 78) e il trucco (Complete Scoundrel p. 87)."""
    base = {e['slug']: e for e in load(DATA / 'skills.json')}
    over = {e['slug']: e for e in load(DATA / 'i18n/it/skills.json')}
    assert (base['listen']['category'], base['listen']['name']) == ('skill', 'Listen')
    assert (base['listen-to-this']['category'], base['listen-to-this']['name']) == ('skill_trick', 'Listen to This')
    assert over['listen']['name'] == 'Ascoltare' and not {'benefit', 'desc_html'} & set(over['listen'])
    assert over['listen']['source_book'] == 'Manuale del Giocatore 3.5'
    assert 'benefit' in over['listen-to-this'] and 'check' not in over['listen-to-this']


def test_crowdin_english_file_does_not_mix_listen_skill_and_trick():
    """Solo il file inglese: quello italiano lo scrive Crowdin e può essere ancora vecchio (vedi il test dell'import)."""
    flat = load(DATA / 'i18n/crowdin/en/skills.json')
    assert 'listen.benefit' not in flat and 'listen-to-this.benefit' in flat


def wrong_awesome_blow_text():
    """Il testo sbagliato: nell'SRD italiano convertito sta sotto 'Colpo Terrificante' ma è quello di Creare Costrutto."""
    html = (ROOT / 'sources/pdf-ita/05-talenti/talentielenco.html').read_text(encoding='utf-8')
    for m in re.finditer(r'<h([1-6])[^>]*>[^<]*COLPO TERRIFICANTE[^<]*</h\1>', html, re.I):
        section = html[m.end():html.find('<h', m.end())]
        if 'costrutt' in section.lower():
            return section
    raise AssertionError("la sezione sbagliata non c'è più: aggiornare il test")


def test_text_of_another_feat_is_not_official():
    """awesome-blow aveva il testo di 'Creare Costrutto', e Crowdin può ancora rimandarlo: mai con l'etichetta ufficiale.

    Si controllano il testo di oggi (è quello giusto) e la regola, con la prova vera dell'SRD italiano.
    """
    base = {e['slug']: e for e in load(DATA / 'feats.json')}
    e = {x['slug']: x for x in load(DATA / 'i18n/it/feats.json')}['awesome-blow']
    wrong = wrong_awesome_blow_text()
    mine = prov.grams(e['desc_html'])
    assert len(mine & prov.grams(wrong)) / len(mine) < 0.3, 'è tornato il testo di Creare Costrutto'
    assert 'sottrarre 4 dal suo tiro per colpire' in prov.plain(e['desc_html'])

    srd_it = prov.Corpus(ROOT / 'sources/pdf-ita')
    titles = [e['name']] + mig.SRD_TITLES.get('awesome-blow', [])

    def official(text):
        return srd_it.has_entry(text, titles, majority=True)
    assert official(prov.plain(e['desc_html'])) and e['text_origin'] == 'official_it'
    regressed = {'slug': 'awesome-blow', 'name': e['name'], 'desc_html': wrong}
    prov.set_text_provenance(regressed, base['awesome-blow'], 'feats', official)
    assert regressed['language'] == 'it' and regressed['text_origin'] != 'official_it'


SRD_BOOKS = {'PH', 'DMG', 'MM', 'SRD', 'XPH'}


@pytest.mark.parametrize('cat', ['feats', 'classes', 'spells'])
def test_srd_text_is_not_attributed_to_another_book(cat):
    """Barbarian risultava di Eberron p. 33, Acrobatic di Song and Silence. Si corregge con scripts/fix_books.py."""
    bad = [(e['slug'], e['book_id']) for e in load(DATA / f'{cat}.json')
           if e['text_origin'] == 'official_en' and e.get('source') in ('SRD', 'PH') and e['book_id'] not in SRD_BOOKS]
    assert not bad, bad




def test_source_is_the_code_of_the_right_book():
    """SC voleva dire Spell Compendium ma in catalogo è Sunless Citadel; Ci era Complete Scoundrel, ShS Savage Species,
    RotW Races of the Wild (in catalogo RW). Ogni sigla deve stare nel catalogo; fuori dagli incantesimi deve essere
    quella del libro della voce (o SRD per i testi dell'SRD)."""
    sources = load(DATA / 'sources.json')
    catalog = prov.BookCatalog(sources, load(DATA / 'book_name_map.json'))
    wrong = {('SC', 'Spell Compendium'), ('Ci', 'Complete Scoundrel'), ('ShS', 'Savage Species')}
    for cat in prov.CATEGORIES:
        for e in load(DATA / f'{cat}.json'):
            src, book = e.get('source'), e.get('source_book') or e.get('manual_name')
            assert (src, book) not in wrong, (cat, e['slug'])
            if not src or src.islower():  # 'dndtools', 'web', slug di dndtools ('stormwrack'): non sono sigle
                continue
            assert src in sources, (cat, e['slug'], src)
            code = catalog.find(book) if book and cat != 'spells' else None
            assert code in (None, src) or src == 'SRD', (cat, e['slug'], src, book)


def test_book_id_is_the_book_the_text_comes_from():
    """Accelerated Movement: il testo è quello di Complete Adventurer, lo Spell Compendium (p. 7) è una ristampa."""
    e = next(e for e in load(DATA / 'spells.json') if e['slug'] == 'accelerated-movement')
    assert (e['book_id'], e['page_printed_en']) == ('CAd', 142)
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 7'), 'la citazione resta una coppia coerente'


def test_book_page_and_citation_after_the_review_of_2026_12_03():
    """Punti 4-6: book_id è il libro a cui il testo somiglia di più, la pagina è sua, la citazione è una stampa vera."""
    spells = {e['slug']: e for e in load(DATA / 'spells.json')}
    want = {  # (book_id, page_printed_en, manual_name, reference), verificati sul testo letto dei manuali
        'blast-of-flame': ('MH', 34, 'Spell Compendium', 'p. 31'),
        'fireburst-greater': ('MH', 36, 'Spell Compendium', 'p. 94'),
        'winged-mount': ('CD', 190, 'Spell Compendium', 'p. 240'),  # CD: numero dal pie' di pagina dell'OCR
        'bolt-of-glory': ('CD', 155, 'Spell Compendium', 'p. 35'),
        'status-greater': ('BE', 100, 'Book of Exalted Deeds', 'p. 100'),
        'animate-water': ('CAr', 96, 'Spell Compendium', 'p. 13'),
        'animate-fire': ('OA', None, 'Spell Compendium', 'p. 12'),
        'stone-to-flesh': ('PH', 284, "Player's Handbook v.3.5", 'p. 284'),
        'stoneskin': ('PH', 285, "Player's Handbook v.3.5", 'p. 285'),
    }
    got = {s: (spells[s]['book_id'], spells[s].get('page_printed_en'), spells[s]['manual_name'],
               spells[s].get('reference')) for s in want}
    assert got == want
    feats = {e['slug']: e for e in load(DATA / 'feats.json')}
    got = [(feats[s]['page_printed_en'], feats[s]['source_page']) for s in ('improved-bull-rush', 'mounted-combat')]
    assert got == [(95, '95'), (98, '98')]
    upd = next(e for e in load(DATA / 'skills.json') if e['slug'] == 'use-psionic-device')
    assert (upd['book_id'], upd['source'], 'page_printed_en' in upd) == ('SRD', 'SRD', False)


def test_spell_pages_and_citations_agree_with_the_read_books():
    """Con i manuali letti in data/text-en: la pagina di book_id non è quella del titolo in un altro libro, e la
    citazione (manual_name, reference) non indica una pagina dove il titolo non c'è."""
    import fix_books as fb
    catalog = prov.BookCatalog(load(DATA / 'sources.json'), load(DATA / 'book_name_map.json'))
    full = {p.name: fb.read_all(ROOT, p.name) for p in (DATA / 'text-en').iterdir() if p.is_dir()}
    pages, citations = [], []
    for e in load(DATA / 'spells.json'):
        here = {b: fb.title_pages(e['name'], v) for b, v in full.items()}
        n, book = e.get('page_printed_en'), e.get('book_id')
        if e.get('page_pdf_en') is not None:  # pagina del blocco di definizione: il titolo sta su quel file
            raw = unicodedata.normalize('NFKD', load(DATA / 'text-en' / book / f"p{e['page_pdf_en']:03d}.json")['text_raw'])
            name = unicodedata.normalize('NFKD', re.sub(r"^Mage's ", '', e['name']))  # nel PH c'è il nome del mago: "Mordenkainen's Sword"
            if not any(k in fb.letters(raw) for k in fb.title_keys(name)):
                pages.append((e['slug'], book, 'pdf', e['page_pdf_en']))
        elif n and n not in here.get(book, []) and [b for b, v in here.items() if b != book and n in v]:
            pages.append((e['slug'], book, n))
        n, book = mig.page_number(e.get('reference'), r'p\. \d+'), catalog.find(e.get('manual_name') or '')
        if n and n not in here.get(book, []):
            elsewhere = [p for p in here.get(book, []) if p]
            others = [b for b, v in here.items() if b != book and n in v]
            if elsewhere or len(others) == 1:
                citations.append((e['slug'], e.get('manual_name'), n, others or elsewhere))
    assert not pages, pages[:10]
    assert not citations, citations[:10]


def test_book_and_page_of_known_srd_entries():
    feats = {e['slug']: e for e in load(DATA / 'feats.json')}
    classes = {e['slug']: e for e in load(DATA / 'classes.json')}
    got = [(e['source_book'], e['source_page'], e['book_id'], e['page_printed_en'])
           for e in (classes['barbarian'], classes['wizard'], feats['acrobatic'])]
    book = "Player's Handbook v.3.5"
    assert got == [(book, '24', 'PH', 24), (book, '55', 'PH', 55), (book, '89', 'PH', 89)]
    assert 'page_printed_en' not in classes['archmage'], 'il DMG inglese non è stato letto: nessuna pagina inventata'


def test_no_skill_showing_english_is_marked_italian():
    base = {e['slug']: e for e in load(DATA / 'skills.json')}
    for e in load(DATA / 'i18n/it/skills.json'):
        if e.get('language') == 'it':
            b = base[e['slug']]
            shown = [f for f in prov.MAIN_TEXT['skills'] if e.get(f) or b.get(f)]
            assert all(prov.plain(e.get(f)) not in ('', prov.plain(b.get(f))) for f in shown), e['slug']


# ── Frontend ─────────────────────────────────────────────────────────────

NODE_MERGE = r"""
const fs=require('fs'),vm=require('vm');
const ctx=vm.createContext({console,localStorage:{getItem(){return null},setItem(){}}});
vm.runInContext(fs.readFileSync(process.argv[2],'utf8')+';this.applyOverlay=applyOverlay;',ctx);
const base=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const ov=JSON.parse(fs.readFileSync(process.argv[4],'utf8'));
const extra=new Set(JSON.parse(process.argv[5]));
const strip=a=>a.map(e=>Object.fromEntries(Object.entries(e).filter(([k])=>!extra.has(k))));
const map=o=>{const m={};o.forEach(i=>{if(i.slug)m[i.slug]=i});return m};
const withP=strip(ctx.applyOverlay(base,map(ov)));
const without=ctx.applyOverlay(strip(base),map(strip(ov)));
console.log(JSON.stringify(withP)===JSON.stringify(without)?'uguali':'diversi', withP.length);
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
@pytest.mark.parametrize('cat', ALL_CATEGORIES)
def test_frontend_merge_is_the_same_without_new_fields(cat, tmp_path):
    """Esegue la vera applyOverlay di frontend/i18n.js: a parte i campi nuovi, l'app riceve gli stessi dati."""
    js = tmp_path / 'm.js'
    js.write_text(NODE_MERGE, encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/i18n.js'), str(DATA / f'{cat}.json'),
                          str(DATA / f'i18n/it/{cat}.json'), json.dumps(sorted(prov.ALL_FIELDS))],
                         capture_output=True, text=True, check=True).stdout.split()
    assert out[0] == 'uguali' and int(out[1]) == len(load(DATA / f'{cat}.json'))


NODE_RENDER = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,i18nPath,sourcesPath,dataPath,lang]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const sourcesData=JSON.parse(fs.readFileSync(sourcesPath,'utf8'));
const sourceBookMap={};  // come in loadSources di app.js
for(const [k,v] of Object.entries(sourcesData)){const n=(v.name_en||'').toLowerCase();if(n)sourceBookMap[n]=k;}
const span=()=>({set textContent(v){this.h=String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')},
  get innerHTML(){return this.h}});
const ctx=vm.createContext({console,localStorage:{getItem(){return null},setItem(){}},sourcesData,sourceBookMap,sourceSlugMap:{},
  document:{createElement:span},isFullTextSearch:()=>false,searchInput:null,highlightHtml:h=>h});
vm.runInContext(fs.readFileSync(i18nPath,'utf8')+';currentLang='+JSON.stringify(lang)+';'
  +'uiStrings=new Proxy({},{get:(_,k)=>k,has:()=>true});',ctx);  // etichette = chiavi, per cercarle nell'HTML
const names=['esc','escAllowInline','renderFields','closeHtml','renderDesc','renderDetailTitle','itemBookKey','hasUnknownBook','renderSourceBadge',
  'resolveSourceAbbr','sameBookName','explicitPage','renderSourceFooter','hasItalianText','hasTranslatedText','renderSpell','renderFeat','renderClass','renderMonster'];
vm.runInContext(names.map(fn).join(';\n')+';this.r={spells:renderSpell,feats:renderFeat,classes:renderClass,monsters:renderMonster};',ctx);
const items=JSON.parse(fs.readFileSync(dataPath,'utf8'));
console.log(JSON.stringify(items.map(([c,b,o])=>{
  const [e]=ctx.applyOverlay([b],o?{[b.slug]:o}:null);return ctx.r[c](e);})));
"""


def render(tmp_path, *items, lang='it'):
    """Pannello di dettaglio dell'app vera: applyOverlay di frontend/i18n.js, poi renderSpell, renderFeat o renderClass
    di frontend/app.js con renderFields e renderSourceFooter veri e il catalogo data/sources.json.

    items: (categoria, voce inglese, voce dell'overlay o None).
    """
    js, data = tmp_path / 'r.js', tmp_path / 'e.json'
    js.write_text(NODE_RENDER, encoding='utf-8')
    data.write_text(json.dumps(items), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'),
                          str(DATA / 'sources.json'), str(data), lang],
                         capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


def field_html(label, value):
    """Come renderFields: etichetta, poi il valore con l'HTML scappato tranne i/em/b/strong."""
    v = str(value).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    v = re.sub(r'&lt;(/?(?:i|em|b|strong))&gt;', r'<\1>', v)
    return f'<span class="field-label">{label}</span><div class="field-value">{v}</div>'


def footer(html):
    return re.findall(r'source-footer-lang">(\w+)</span> ([^<]*)</div>', html)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_shows_the_italian_text_of_feats_and_not_the_english_fields(tmp_path):
    """L'overlay ha solo desc_html: l'app mostrava benefit, normal e special inglesi al posto del testo italiano."""
    base = {e['slug']: e for e in load(DATA / 'feats.json')}
    feats = [e for e in load(DATA / 'i18n/it/feats.json') if e.get('language') == 'it']
    assert len(feats) > 100
    shown = render(tmp_path, *[('feats', base[e['slug']], e) for e in feats])
    for e, html in zip(feats, shown):
        main, _, english = html.partition('<details')
        assert e['desc_html'] in main and 'detail.english_text' in english, e['slug']
        for field in ('benefit', 'normal', 'special', 'prerequisites'):
            assert f'>detail.feat.{field}<' not in main, (e['slug'], field)
            # nessuna regola inglese si perde: sta nel riquadro a parte
            value = base[e['slug']].get(field)
            assert not value or field_html(f'detail.feat.{field}', value) in english, (e['slug'], field)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_hides_the_english_summary_of_translated_spells(tmp_path):
    """Punto 9: anche sopra un testo 'mixed' (italiano con una tabella inglese) il riassunto inglese non va."""
    s = {'slug': 'x', 'desc_html': '<p>A ball of fire.</p>', 'short_description': 'A ball of fire.'}
    it, mixed, en = render(tmp_path, *[('spells', s, {'slug': 'x', 'desc_html': '<p>Una palla di fuoco.</p>',
                                                       'language': lang}) for lang in ('it', 'mixed', 'en')])
    assert 'A ball of fire.' not in it and 'A ball of fire.' not in mixed and 'A ball of fire.' in en
    base = {e['slug']: e for e in load(DATA / 'spells.json')}
    mixed = [e for e in load(DATA / 'i18n/it/spells.json') if e.get('language') == 'mixed']
    assert {'chill-metal', 'teleport', 'tree-stride'} <= {e['slug'] for e in mixed}
    for e, html in zip(mixed, render(tmp_path, *[('spells', base[e['slug']], e) for e in mixed])):
        assert base[e['slug']].get('short_description') and 'spell-summary' not in html, e['slug']


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_still_shows_english_feats_as_before(tmp_path):
    f = {'slug': 'x', 'benefit': 'B', 'normal': 'N', 'special': 'S', 'prerequisites': 'P', 'desc_html': 'DESC'}
    for lang in ('en', 'mixed'):
        (html,) = render(tmp_path, ('feats', f, {'slug': 'x', 'language': lang}))
        assert field_html('detail.feat.benefit', 'B') in html and 'DESC' not in html


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_does_not_show_an_empty_english_box(tmp_path):
    """Punto 10: un talento italiano senza regole inglesi non ha il riquadro 'Testo inglese' vuoto."""
    feat = {'slug': 'x', 'desc_html': 'x'}
    (html,) = render(tmp_path, ('feats', feat, {'slug': 'x', 'desc_html': '<p>Testo</p>', 'language': 'it'}))
    assert '<p>Testo</p>' in html and '<details' not in html


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_shows_the_english_and_the_italian_citation(tmp_path):
    """Punto 8: l'overlay traduce source_book. Sotto "EN" deve restare il libro inglese, sotto "IT" quello italiano
    con la sua pagina; un source_book non tradotto lascia il nome italiano al catalogo, come prima."""
    def item(cat, slug):
        base = next(e for e in load(DATA / f'{cat}.json') if e['slug'] == slug)
        return cat, base, next((e for e in load(DATA / f'i18n/it/{cat}.json') if e['slug'] == slug), None)
    got = [footer(h) for h in render(tmp_path, item('classes', 'barbarian'), item('feats', 'acrobatic'),
                                     item('classes', 'abjurant-champion'), item('spells', 'fireball'))]
    assert got == [
        [('EN', "Player's Handbook v.3.5, p. 24"), ('IT', 'Manuale del Giocatore 3.5, pag. 24')],
        [('EN', "Player's Handbook v.3.5, p. 89"), ('IT', 'Manuale del Giocatore 3.5, pag. 89')],
        [('EN', 'Complete Mage, p. 50'), ('IT', 'Perfetto Mago, pag. 50')],
        [('EN', "Player's Handbook v.3.5, p. 231"), ('IT', 'Manuale del Giocatore 3.5, pag. 266')],
    ]
    base = {'slug': 'x', 'source': 'dndtools', 'source_book': 'Complete Adventurer', 'source_page': '7'}
    (same,) = render(tmp_path, ('feats', base, {'slug': 'x', 'source_book': 'Complete Adventurer'}))
    assert footer(same) == [('EN', 'Complete Adventurer, p. 7'), ('IT', 'Perfetto Avventuriero')]
    (en,) = render(tmp_path, item('classes', 'barbarian')[:2] + (None,), lang='en')
    assert footer(en) == [('EN', "Player's Handbook v.3.5, p. 24")]


def test_overlay_fields_never_replace_the_english_citation():
    """L'app fonde overlay sopra base: la citazione inglese (libro e pagina) deve sopravvivere."""
    assert not set(prov.OVERLAY_FIELDS) & {'book_id', 'page_printed_en', 'page_pdf_en', 'edition'}


def test_new_fields_do_not_clash_with_fields_the_app_reads():
    app = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    used = {'reference', 'manual_name', 'source', 'source_book', 'source_page', 'edition', 'source_url', 'source_site'}
    assert all(f'.{f}' in app for f in used)
    assert not prov.ALL_FIELDS & used


def test_equipment_has_no_new_fields():
    """renderEquipment mostra a video tutti i campi: la provenienza non deve comparire nell'app."""
    for p in ('equipment.json', 'i18n/it/equipment.json'):
        assert not any(prov.ALL_FIELDS & set(e) for e in load(DATA / p))


# ── Crowdin ──────────────────────────────────────────────────────────────

@pytest.fixture
def crowdin_copy(tmp_path):
    (tmp_path / 'data').mkdir()
    for f in DATA.glob('*.json'):
        shutil.copy(f, tmp_path / 'data')
    shutil.copytree(DATA / 'i18n', tmp_path / 'data/i18n')
    return tmp_path


def module(name, root, monkeypatch):
    m = importlib.import_module(name)
    monkeypatch.setattr(m, 'ROOT', str(root))
    return m


def strip_all(root):
    """Riporta la copia allo stato di prima della migrazione."""
    for cat in prov.CATEGORIES:
        for rel in (f'{cat}.json', f'i18n/it/{cat}.json'):
            p = root / 'data' / rel
            d = [{k: v for k, v in e.items() if k not in prov.ALL_FIELDS} for e in load(p)]
            p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')


def crowdin_files(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding='utf-8')
            for p in sorted((root / 'data/i18n/crowdin').rglob('*.json'))}


def test_crowdin_generate_output_ignores_new_fields(crowdin_copy, monkeypatch):
    gen = module('crowdin_generate', crowdin_copy, monkeypatch)
    gen.generate()
    with_fields = crowdin_files(crowdin_copy)
    strip_all(crowdin_copy)
    gen.generate()
    assert crowdin_files(crowdin_copy) == with_fields
    for cat in prov.CATEGORIES:
        keys = {k.rsplit('.', 1)[-1] for k in json.loads(with_fields[f'data/i18n/crowdin/en/{cat}.json'])}
        assert not keys & prov.ALL_FIELDS


def test_crowdin_import_is_unchanged_and_keeps_provenance(crowdin_copy, monkeypatch, tmp_path_factory):
    """L'import dà gli stessi testi con e senza i campi nuovi, e non perde la provenienza dei testi invariati."""
    plain_copy = tmp_path_factory.mktemp('senza')
    shutil.copytree(crowdin_copy / 'data', plain_copy / 'data')
    strip_all(plain_copy)
    for root in (crowdin_copy, plain_copy):
        module('crowdin_sync', root, monkeypatch).import_translations('it')
    kept = 0
    import fix_manuali_crowdin
    books = fix_manuali_crowdin.Books(ROOT)
    mixed_up = {}  # voci con un manuale di un altro libro su Crowdin
    for cat in ALL_CATEGORIES:
        flat = crowdin_copy / f'data/i18n/crowdin/it/{cat}.json'
        if (crowdin_copy / f'data/{cat}.json').exists() and flat.exists():
            base = {e['slug']: e for e in load(DATA / f'{cat}.json')}
            values = {}
            for k, v in load(flat).items():
                values.setdefault(k.split('.', 1)[0], {})[k.split('.', 1)[1]] = v
            mixed_up[cat] = {s for s, v in values.items() if books.problem(cat, {'slug': s, **v}, base.get(s))}
    for cat in ALL_CATEGORIES:
        rel = f'data/i18n/it/{cat}.json'
        got = load(crowdin_copy / rel)
        confirmed = mixed_up.get(cat, set())

        def without(entries):
            # fix_manuali_crowdin.py decide il manuale di Crowdin anche con book_id_it e page_pdf_it (edizione
            # italiana, pagina confermata sull'OCR): senza i campi nuovi quelle voci si correggono in un altro modo
            return [{k: v for k, v in e.items() if k not in prov.ALL_FIELDS
                     and not (e['slug'] in confirmed and k in ('manual_name', 'source_book', 'reference'))} for e in entries]
        assert without(got) == without(load(plain_copy / rel)), cat

        old = {e['slug']: e for e in load(ROOT / rel)}
        for e in got:
            before = old.get(e['slug'], {})
            if all(e.get(f) == before.get(f) for f in prov.MAIN_TEXT.get(cat, [])):
                assert all(e.get(f) == before.get(f) for f in prov.OVERLAY_FIELDS), (cat, e['slug'])
                kept += 'language' in e
    assert kept > 5000


def test_crowdin_import_of_new_text_resets_the_origin(crowdin_copy, monkeypatch):
    feats = load(DATA / 'i18n/it/feats.json')
    slug = next(e['slug'] for e in feats if e.get('text_origin') == 'official_it')
    p = crowdin_copy / 'data/i18n/crowdin/it/feats.json'
    flat = load(p)
    flat[f'{slug}.desc_html'] = '<p>Il personaggio che usa questo talento ottiene un bonus alle prove di abilità.</p>'
    p.write_text(json.dumps(flat, ensure_ascii=False), encoding='utf-8')
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    e = next(x for x in load(crowdin_copy / 'data/i18n/it/feats.json') if x['slug'] == slug)
    assert (e['language'], e['text_origin']) == ('it', 'unknown')


def test_crowdin_import_marks_new_short_fields_as_unverified(crowdin_copy, monkeypatch):
    """Crowdin non dice quali traduzioni sono approvate: entrano, ma la voce elenca cosa è da verificare."""
    p = crowdin_copy / 'data/i18n/crowdin/it/spells.json'
    flat = load(p)
    flat['fireball.school'] = 'Scuola Nuova'
    p.write_text(json.dumps(flat, ensure_ascii=False), encoding='utf-8')
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    was = next(e for e in load(DATA / 'i18n/it/spells.json') if e['slug'] == 'fireball')
    e = next(e for e in load(crowdin_copy / 'data/i18n/it/spells.json') if e['slug'] == 'fireball')
    assert 'school' in e['unverified_fields'] and e['school'] == 'Scuola Nuova'
    assert (e['language'], e['text_origin']) == (was['language'], was['text_origin']), 'il testo non è cambiato'


def test_unverified_fields_are_short_fields_present_in_the_entry():
    for cat in prov.CATEGORIES:
        for e in load(DATA / f'i18n/it/{cat}.json'):
            for f in e.get('unverified_fields', []):
                assert e.get(f) and f not in prov.MAIN_TEXT[cat], (cat, e['slug'], f)


@pytest.mark.parametrize('cat', ALL_CATEGORIES)
def test_crowdin_import_without_changes_leaves_the_file_identical(crowdin_copy, monkeypatch, cat):
    """Ordine di voci e campi, fine riga e fine file: un import senza novità non deve produrre differenze."""
    p = crowdin_copy / f'data/i18n/it/{cat}.json'
    before = p.read_bytes()
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    assert p.read_bytes().replace(b'\r\n', b'\n') == before.replace(b'\r\n', b'\n')
    assert b'\r' not in p.read_bytes()


def test_overlay_fields_have_the_type_of_the_english_field(crowdin_copy, monkeypatch):
    """I traits delle razze erano diventati un testo: renderRace li scorre come elenco e il dettaglio andava in errore."""
    for root in (ROOT, crowdin_copy):
        if root is crowdin_copy:
            module('crowdin_sync', root, monkeypatch).import_translations('it')
        for cat in ALL_CATEGORIES:
            base = {e['slug']: e for e in load(DATA / f'{cat}.json')}
            for e in load(root / f'data/i18n/it/{cat}.json'):
                for f, v in e.items():
                    if base[e['slug']].get(f) and f not in prov.ALL_FIELDS:
                        assert isinstance(v, type(base[e['slug']][f])), (cat, e['slug'], f)


def test_crowdin_partial_export_loses_nothing(crowdin_copy, monkeypatch):
    """Un export parziale non deve cancellare voci, testi e pagine; una chiave di una voce che non esiste si ignora."""
    p = crowdin_copy / 'data/i18n/crowdin/it/spells.json'
    flat = load(p)
    want = load(crowdin_copy / 'data/i18n/it/spells.json')
    partial = {k: v for k, v in flat.items() if not k.startswith('fireball.')}
    partial.update({'aid.desc_html': None, 'voce-sparita.name': 'Nome'})
    p.write_text(json.dumps(partial, ensure_ascii=False), encoding='utf-8')
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    assert load(crowdin_copy / 'data/i18n/it/spells.json') == want


def test_crowdin_import_keeps_texts_that_crowdin_does_not_have(crowdin_copy, monkeypatch):
    """Il testo delle regole è troppo lungo per Crowdin: un testo italiano già presente non va cancellato."""
    p = crowdin_copy / 'data/i18n/it/rules.json'
    d = load(p)
    d[0]['desc_html'] = '<p>Il testo della regola che non sta su Crowdin.</p>'
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    assert load(p)[0]['desc_html'] == d[0]['desc_html']


def test_crowdin_import_that_fails_leaves_the_file_whole(crowdin_copy, monkeypatch):
    sync = module('crowdin_sync', crowdin_copy, monkeypatch)
    p = crowdin_copy / 'data/i18n/it/skills.json'  # la prima categoria importata
    before = p.read_bytes()

    def broken(*a, **k):
        raise RuntimeError('interrotto')
    monkeypatch.setattr(sync.json, 'dumps', broken)
    monkeypatch.setattr(sync.json, 'dump', broken)
    with pytest.raises(RuntimeError):
        sync.import_translations('it')
    assert p.read_bytes() == before


def old_crowdin_listen_keys(root):
    """Riporta crowdin/it/skills.json alla forma di prima della separazione (come su origin/l10n_master)."""
    p = root / 'data/i18n/crowdin/it/skills.json'
    flat = load(p)
    trick = {k.split('.', 1)[1]: flat.pop(k) for k in list(flat) if k.startswith('listen-to-this.')}
    for f in ('benefit', 'desc_html', 'source_book'):
        if f in trick:  # se Crowdin ha già rimandato la forma vecchia non c'è niente da riportare
            flat[f'listen.{f}'] = trick[f]
    p.write_text(json.dumps(flat, ensure_ascii=False), encoding='utf-8')


def test_crowdin_import_with_old_listen_keys_does_not_mix_them(crowdin_copy, monkeypatch):
    old_crowdin_listen_keys(crowdin_copy)
    module('crowdin_sync', crowdin_copy, monkeypatch).import_translations('it')
    got = {e['slug']: e for e in load(crowdin_copy / 'data/i18n/it/skills.json')}
    want = {e['slug']: e for e in load(DATA / 'i18n/it/skills.json')}
    assert got['listen'] == want['listen']
    assert got['listen-to-this'] == want['listen-to-this']


def test_crowdin_import_works_without_english_file(tmp_path, monkeypatch):
    """Le fixture della traduzione automatica hanno solo i file di traduzione."""
    d = tmp_path / 'data/i18n/crowdin/it'
    d.mkdir(parents=True)
    (d / 'spells.json').write_text(json.dumps({'a.name': 'Nome', 'a.desc_html': 'testo'}), encoding='utf-8')
    module('crowdin_sync', tmp_path, monkeypatch).import_translations('it')
    assert load(tmp_path / 'data/i18n/it/spells.json') == [{'slug': 'a', 'name': 'Nome', 'desc_html': 'testo'}]


def test_machine_overlay_entries_match_schema():
    """Forma scritta da mt_apply.py: origine automatica, senza language."""
    v = validator('entry-it.schema.json')
    e = {'slug': 'a', 'name': 'A', 'desc_html': 'x', 'text_origin': 'machine_from_en', 'translated_from': 'en',
         'translation_model': 'm', 'translation_date': '2026-12-02', 'reviewed': False, 'review_flags': ['x']}
    assert not errors(v, e, 'esempio')
    for p in sorted((DATA / 'i18n/it-machine').glob('*.json')):
        assert not [x for e in load(p) for x in errors(v, e, p.name)]


def test_translation_source_values_are_still_the_old_ones():
    """translation_source e reviewed restano come prima: li leggono Crowdin, i test e il connettore."""
    got = Counter()
    for cat in prov.CATEGORIES:
        got.update(e['translation_source'] for e in load(DATA / f'i18n/it/{cat}.json') if 'translation_source' in e)
    assert got and set(got) <= {'manual', 'auto', 'ocr', 'pdf'}
    assert not prov.ALL_FIELDS & {'translation_source', 'reviewed'}
