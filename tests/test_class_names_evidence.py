"""Domini presenti solo nei dati italiani (#44): ogni nome inglese ha una prova letta in un manuale, oppure resta
segnato come incerto con il motivo.

Le prove stanno in data/class-names.json (campo `evidence`, generato da scripts/build_class_names.py) e si
ricontrollano qui sul testo delle pagine in data/text-en e data/ocr.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))
import build_class_names  # noqa: E402

TABLE = json.loads((DATA / 'class-names.json').read_text(encoding='utf-8'))

# Nome inglese provato dai manuali letti (#44). Se uno perde la prova o torna incerto, il test fallisce.
PROVEN = {'Darkness': 'Fosche Tenebre', 'Endurance': 'Vigore', 'Greed': 'Bramosia', 'Herald': 'Araldi'}
# Ancora senza prova: il manuale da cui vengono non ha testo inglese letto.
STILL_UNCERTAIN = {'City': 'Città', 'Fate': 'Destino', 'Fury': 'Furia'}


def page_text(rel):
    page = json.loads((DATA / rel).read_text(encoding='utf-8'))
    return page, ' '.join((page.get('text_raw') or '').split())


def test_proven_domains_keep_their_evidence():
    for key, it in PROVEN.items():
        entry = TABLE[key]
        assert entry['kind'] == 'domain' and entry['it'] == it, key
        assert 'uncertain' not in entry and 'uncertain_reason' not in entry, f'{key} è tornato incerto'
        evidence = entry.get('evidence') or []
        assert evidence, f'{key} ha perso la prova'
        # almeno una pagina inglese che scrive il nome del dominio
        assert any(e['language'] == 'en' and re.search(rf'\b{key}\b', e['quote']) for e in evidence), key


def test_every_quote_is_in_its_page():
    checked = 0
    for key, entry in TABLE.items():
        for e in entry.get('evidence', []):
            assert re.fullmatch(r'(text-en|ocr)/[A-Za-z0-9]+/p\d{3}\.json', e['file']), e['file']
            page, text = page_text(e['file'])
            assert e['quote'] in text, (key, e['file'], e['quote'])
            assert (e['book'], e['language'], e['page_pdf']) == (page['book_id'], page['language'], page['page_pdf'])
            assert e.get('page') == page.get('page_printed'), (key, e['file'])
            checked += 1
    assert checked >= len(PROVEN)


def test_uncertain_only_with_a_reason_and_without_evidence():
    uncertain = {k for k, e in TABLE.items() if e.get('uncertain')}
    assert uncertain == set(STILL_UNCERTAIN), 'dominio incerto in più o in meno: aggiornare il test con la prova'
    for key, it in STILL_UNCERTAIN.items():
        entry = TABLE[key]
        assert entry['it'] == it and entry['uncertain'] is True
        assert len(entry.get('uncertain_reason', '')) > 20, f'{key} incerto senza motivo'
        assert 'evidence' not in entry
    assert not [k for k, e in TABLE.items() if 'uncertain_reason' in e and not e.get('uncertain')]
    assert all(e['kind'] == 'domain' for e in TABLE.values() if 'evidence' in e or e.get('uncertain'))


def test_build_refuses_a_quote_not_in_the_page(monkeypatch):
    monkeypatch.setitem(build_class_names.DOMAIN_EVIDENCE, 'Herald',
                        [('text-en/BE/p086.json', 'Heraldry Domain Spells')])
    try:
        build_class_names.build()
    except ValueError as err:
        assert 'Herald' in str(err)
    else:
        raise AssertionError('una citazione assente dalla pagina deve fermare il build')


def test_build_refuses_an_uncertain_domain_without_reason(monkeypatch):
    monkeypatch.setitem(build_class_names.DOMAINS, 'Glory', ('Gloria', True))
    try:
        build_class_names.build()
    except ValueError as err:
        assert 'Glory' in str(err)
    else:
        raise AssertionError('un dominio incerto senza motivo deve fermare il build')
