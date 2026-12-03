"""Valida i dati veri del repo con gli schemi in schemas/ e controlla che app e Crowdin non cambino."""
import ast
import fnmatch
import importlib
import json
import pathlib
import shutil
import subprocess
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


def test_text_of_another_feat_is_not_official():
    """awesome-blow aveva il testo di 'Creare Costrutto', e Crowdin può ancora rimandarlo: mai con l'etichetta ufficiale."""
    feats = {e['slug']: e for e in load(DATA / 'i18n/it/feats.json')}
    wrong = 'costrutto' in feats['awesome-blow']['desc_html'].lower()
    assert feats['awesome-blow']['text_origin'] == ('unknown' if wrong else 'official_it')


SRD_BOOKS = {'PH', 'DMG', 'MM', 'SRD', 'XPH'}


@pytest.mark.parametrize('cat', ['feats', 'classes', 'spells'])
def test_srd_text_is_not_attributed_to_another_book(cat):
    """Barbarian risultava di Eberron p. 33, Acrobatic di Song and Silence. Si corregge con scripts/fix_books.py."""
    bad = [(e['slug'], e['book_id']) for e in load(DATA / f'{cat}.json')
           if e['text_origin'] == 'official_en' and e.get('source') in ('SRD', 'PH') and e['book_id'] not in SRD_BOOKS]
    assert not bad, bad


def test_source_is_the_code_of_the_right_book():
    """SC voleva dire Spell Compendium ma in catalogo è Sunless Citadel; Ci era Complete Scoundrel, ShS Savage Species."""
    wrong = {('SC', 'Spell Compendium'), ('Ci', 'Complete Scoundrel'), ('ShS', 'Savage Species')}
    for cat in prov.CATEGORIES:
        bad = [e['slug'] for e in load(DATA / f'{cat}.json')
               if (e.get('source'), e.get('source_book') or e.get('manual_name')) in wrong]
        assert not bad, (cat, bad[:5])


def test_book_id_is_the_book_the_text_comes_from():
    """Accelerated Movement: il testo è quello di Complete Adventurer, lo Spell Compendium (p. 7) è una ristampa."""
    e = next(e for e in load(DATA / 'spells.json') if e['slug'] == 'accelerated-movement')
    assert (e['book_id'], e['page_printed_en']) == ('CAd', 142)
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 7'), 'la citazione resta una coppia coerente'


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
const src=fs.readFileSync(process.argv[2],'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)return '';return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const ctx=vm.createContext({t:k=>k,esc:x=>x,renderDetailTitle:e=>'',renderSourceFooter:e=>'',
  renderDesc:d=>d||'',renderFields:a=>a.filter(f=>f[1]).map(f=>f[0]+'='+f[1]).join(';')});
vm.runInContext(['hasItalianText','renderSpell','renderFeat'].map(fn).join(';')+';this.r={spells:renderSpell,feats:renderFeat};',ctx);
console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3],'utf8')).map(([c,e])=>ctx.r[c](e))));
"""


def render(tmp_path, *entries):
    """Pannello di dettaglio prodotto dalle vere renderSpell e renderFeat di frontend/app.js."""
    js, data = tmp_path / 'r.js', tmp_path / 'e.json'
    js.write_text(NODE_RENDER, encoding='utf-8')
    data.write_text(json.dumps(entries), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(data)],
                         capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_shows_the_italian_text_of_feats_and_not_the_english_fields(tmp_path):
    """L'overlay ha solo desc_html: l'app mostrava benefit, normal e special inglesi al posto del testo italiano."""
    base = {e['slug']: e for e in load(DATA / 'feats.json')}
    feats = [e for e in load(DATA / 'i18n/it/feats.json') if e.get('language') == 'it']
    assert len(feats) > 100
    shown = render(tmp_path, *[['feats', {**base[e['slug']], **e}] for e in feats])
    for e, html in zip(feats, shown):
        assert e['desc_html'] in html, e['slug']
        main, _, english = html.partition('<details')
        assert e['desc_html'] in main and 'detail.english_text' in english, e['slug']
        for field in ('benefit', 'normal', 'special', 'prerequisites'):
            assert f'detail.feat.{field}=' not in main, (e['slug'], field)
            # nessuna regola inglese si perde: sta nel riquadro a parte
            value = base[e['slug']].get(field)
            assert not value or f'detail.feat.{field}={value}' in english, (e['slug'], field)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_hides_the_english_summary_of_italian_spells(tmp_path):
    s = {'desc_html': '<p>x</p>', 'short_description': 'A ball of fire.'}
    it, en = render(tmp_path, ['spells', dict(s, language='it')], ['spells', dict(s, language='en')])
    assert 'A ball of fire.' not in it and 'A ball of fire.' in en


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_still_shows_english_feats_as_before(tmp_path):
    f = {'benefit': 'B', 'normal': 'N', 'special': 'S', 'prerequisites': 'P', 'desc_html': 'DESC'}
    for lang in ('en', 'mixed'):
        (html,) = render(tmp_path, ['feats', dict(f, language=lang)])
        assert 'detail.feat.benefit=B' in html and 'DESC' not in html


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
    for cat in ALL_CATEGORIES:
        rel = f'data/i18n/it/{cat}.json'
        got = load(crowdin_copy / rel)

        def without(entries):
            return [{k: v for k, v in e.items() if k not in prov.ALL_FIELDS} for e in entries]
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
