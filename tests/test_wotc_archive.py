"""Scraper dell'archivio WotC (scripts/colab/wotc_archive.py). Nessuna rete: il trasporto è finto."""
import gzip
import importlib.util
import json
import pathlib
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = pathlib.Path(__file__).resolve().parent / 'fixtures' / 'wotc'

_spec = importlib.util.spec_from_file_location('wotc_archive', ROOT / 'scripts' / 'colab' / 'wotc_archive.py')
wa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wa)

RG1 = 'http://archive.wizards.com/default.asp?x=dnd/rg/20040120a'
RG1_WB = 'https://web.archive.org/web/2016/' + RG1
RG1_ID = 'https://web.archive.org/web/2016id_/' + RG1
PAGE = b'<html><head><title>T</title></head><body><p>Testo di prova.</p></body></html>'


def manifest():
    return wa.parse_index((FIXTURES / 'index.html').read_text(encoding='utf-8'))


def by_title(entries, title):
    return next(e for e in entries if e['titolo'] == title)


class FakeNet:
    """Trasporto finto: per ogni URL una lista di risposte (status, header, corpo) o un'eccezione."""

    def __init__(self, routes=None):
        self.routes = {k: list(v) for k, v in (routes or {}).items()}
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if url not in self.routes:
            return 404, {}, b''
        answers = self.routes[url]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeClock:
    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


def make_fetcher(net, clock=None, **kw):
    clock = clock or FakeClock()
    return wa.Fetcher(transport=net, sleep=clock.sleep, clock=clock, **kw)


def ok(body=PAGE, **headers):
    return 200, {'content-type': 'text/html', **headers}, body


def cdx(*rows):
    head = ['urlkey', 'timestamp', 'original', 'mimetype', 'statuscode', 'digest', 'length']
    data = [head] + [['k', ts, orig, 'text/html', '200', 'd', '1'] for ts, orig in rows] if rows else []
    return 200, {}, json.dumps(data).encode()


def www(url):
    return url.replace('archive.wizards.com', 'www.wizards.com')


# ── Indice ───────────────────────────────────────────────────────────────

class TestIndex:
    def test_only_wizards_articles_deduplicated(self):
        assert [e['titolo'] for e in manifest()] == [
            'Does It Stack? (Part One)', 'Does It Stack? (Part Two)', 'Official D&D Updates',
            'Birthright downloads', 'Living Greyhawk Deities v.2.0', 'Gearing Up for Eberron: Overview']

    def test_entry_fields(self):
        e = by_title(manifest(), 'Does It Stack? (Part One)')
        assert e['sezione'] == 'Feature articles'
        assert e['serie'] == 'Rules of the Game'
        assert e['data'] == '2004-01-20'
        assert e['anno'] == 2004
        assert e['url_originale'] == RG1
        assert e['url_wayback'] == RG1_WB
        assert e['tipo'] == 'articolo'
        assert e['id'] == 'dnd_rg_20040120a'

    def test_duplicate_records_the_other_series(self):
        e = by_title(manifest(), 'Does It Stack? (Part One)')
        assert e['altre_serie'] == ['2003 Eberron Archives']

    def test_section_without_list_keeps_its_original_index(self):
        e = by_title(manifest(), 'Official D&D Updates')
        assert e['tipo'] == 'indice'
        assert e['serie'] == 'Official D&D Updates'

    def test_year_indices_section(self):
        e = by_title(manifest(), 'Gearing Up for Eberron: Overview')
        assert e['sezione'] == 'Indices by year: Eberron'
        assert e['serie'] == '2003 Eberron Archives'

    def test_download_without_date(self):
        e = by_title(manifest(), 'Living Greyhawk Deities v.2.0')
        assert e['tipo'] == 'file'
        assert e['data'] is None and e['anno'] is None

    def test_year_from_url_when_date_is_missing(self):
        e = by_title(manifest(), 'Birthright downloads')
        assert e['data'] is None
        assert e['anno'] == 2002

    def test_ids_are_unique_and_safe_for_files(self):
        ids = [e['id'] for e in manifest()]
        assert len(set(i.lower() for i in ids)) == len(ids)
        allowed = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-')
        assert all(set(i) <= allowed for i in ids)


# ── URL ──────────────────────────────────────────────────────────────────

class TestUrls:
    def test_id_variant(self):
        assert wa.id_url(RG1_WB) == RG1_ID

    def test_id_variant_replaces_other_modifier(self):
        assert wa.id_url('https://web.archive.org/web/20160101000000if_/' + RG1) == \
            'https://web.archive.org/web/20160101000000id_/' + RG1

    def test_id_variant_archive_it(self):
        assert wa.id_url('https://wayback.archive-it.org/1213/20090602170206/http://www.wizards.com/a') == \
            'https://wayback.archive-it.org/1213/20090602170206id_/http://www.wizards.com/a'

    def test_cdx_url(self):
        url = wa.cdx_url(RG1)
        assert url.startswith('https://web.archive.org/cdx/search/cdx?')
        assert urllib.parse.parse_qs(urllib.parse.urlsplit(url).query) == {
            'url': [RG1], 'output': ['json'], 'limit': ['-1'], 'filter': ['statuscode:200']}


# ── Fetcher ──────────────────────────────────────────────────────────────

class TestFetcher:
    def test_waits_between_requests(self):
        clock = FakeClock()
        f = make_fetcher(FakeNet({RG1_ID: [ok()]}), clock, delay=5)
        f.get(RG1_ID)
        clock.now += 2
        f.get(RG1_ID)
        assert clock.sleeps == [3]

    def test_exponential_backoff_on_429_and_5xx(self):
        clock = FakeClock()
        net = FakeNet({RG1_ID: [(429, {}, b''), (503, {}, b''), (500, {}, b''), ok()]})
        r = make_fetcher(net, clock, delay=0, backoff=10).get(RG1_ID)
        assert r.status == 200
        assert clock.sleeps == [10, 20, 40]

    def test_retry_after_seconds_wins_over_backoff_and_cap(self):
        clock = FakeClock()
        net = FakeNet({RG1_ID: [(429, {'retry-after': '900'}, b''), ok()]})
        make_fetcher(net, clock, delay=0, backoff=10, max_backoff=600).get(RG1_ID)
        assert clock.sleeps == [900]

    def test_retry_after_http_date(self):
        clock = FakeClock()
        clock.now = 0.0
        net = FakeNet({RG1_ID: [(503, {'retry-after': 'Thu, 01 Jan 1970 00:02:00 GMT'}, b''), ok()]})
        f = wa.Fetcher(transport=net, sleep=clock.sleep, clock=clock, wall_clock=clock, delay=0, backoff=10)
        f.get(RG1_ID)
        assert clock.sleeps == [120]

    def test_archived_server_error_is_not_retried(self):
        # la Wayback ripropone lo status catturato: non è un guasto dell'archivio
        net = FakeNet({RG1_ID: [(503, {'memento-datetime': 'Tue, 01 Nov 2016 10:00:00 GMT'}, b'')]})
        assert make_fetcher(net, delay=0).get(RG1_ID).status == 503
        assert len(net.calls) == 1

    def test_network_errors_are_retried_then_given_up(self):
        clock = FakeClock()
        net = FakeNet({RG1_ID: [OSError('connessione rifiutata')]})
        with pytest.raises(wa.FetchError):
            make_fetcher(net, clock, delay=0, backoff=10, max_backoff=25, retries=3).get(RG1_ID)
        assert len(net.calls) == 4
        assert clock.sleeps == [10, 20, 25]

    def test_404_is_not_retried(self):
        net = FakeNet()
        assert make_fetcher(net, delay=0).get(RG1_ID).status == 404
        assert len(net.calls) == 1

    def test_redirects_are_followed_and_throttled(self):
        clock = FakeClock()
        final = 'https://web.archive.org/web/20160304000000id_/' + RG1
        net = FakeNet({RG1_ID: [(302, {'location': final}, b'')], final: [ok()]})
        r = make_fetcher(net, clock, delay=5).get(RG1_ID)
        assert r.url == final and r.status == 200
        assert clock.sleeps == [5]

    def test_never_follows_a_redirect_outside_the_archive(self):
        net = FakeNet({RG1_ID: [(302, {'location': 'http://dnd.wizards.com/'}, b'')]})
        assert make_fetcher(net, delay=0).get(RG1_ID).status == 302
        assert net.calls == [RG1_ID]

    def test_gzip_body_is_decompressed(self):
        net = FakeNet({RG1_ID: [ok(gzip.compress(PAGE), **{'content-encoding': 'gzip'})]})
        assert make_fetcher(net, delay=0).get(RG1_ID).body == PAGE


# ── Snapshot e riserva CDX ───────────────────────────────────────────────

class TestSnapshot:
    def test_direct_snapshot(self):
        net = FakeNet({RG1_ID: [ok()]})
        r = wa.fetch_snapshot(make_fetcher(net, delay=0), RG1_WB, RG1)
        assert r.body == PAGE and net.calls == [RG1_ID]

    def test_cdx_fallback_takes_the_latest_capture(self):
        hit = 'https://web.archive.org/web/20150202000000id_/' + RG1
        net = FakeNet({wa.cdx_url(RG1): [cdx(('20140101000000', RG1), ('20150202000000', RG1))], hit: [ok()]})
        assert wa.fetch_snapshot(make_fetcher(net, delay=0), RG1_WB, RG1).url == hit

    def test_cdx_fallback_tries_the_www_host(self):
        hit = 'https://web.archive.org/web/20080101000000id_/' + www(RG1)
        net = FakeNet({wa.cdx_url(RG1): [cdx()], wa.cdx_url(www(RG1)): [cdx(('20080101000000', www(RG1)))],
                       hit: [ok()]})
        assert wa.fetch_snapshot(make_fetcher(net, delay=0), RG1_WB, RG1).url == hit

    def test_redirect_to_another_page_counts_as_missing(self):
        home = 'https://web.archive.org/web/2016id_/http://archive.wizards.com/default.asp?x=dnd'
        net = FakeNet({RG1_ID: [(302, {'location': home}, b'')], home: [ok()],
                       wa.cdx_url(RG1): [cdx()], wa.cdx_url(www(RG1)): [cdx()]})
        assert wa.fetch_snapshot(make_fetcher(net, delay=0), RG1_WB, RG1) is None

    def test_redirect_to_the_same_page_on_www_is_accepted(self):
        other = 'https://web.archive.org/web/20080101000000id_/' + www(RG1).replace('.com/', '.com:80/')
        net = FakeNet({RG1_ID: [(302, {'location': other}, b'')], other: [ok()]})
        assert wa.fetch_snapshot(make_fetcher(net, delay=0), RG1_WB, RG1).url == other


# ── Giro completo e ripresa ──────────────────────────────────────────────

def entry(n):
    url = f'http://archive.wizards.com/default.asp?x=dnd/rg/{n}'
    return {'id': f'dnd_rg_{n}', 'titolo': f'Articolo {n}', 'sezione': 'Feature articles',
            'serie': 'Rules of the Game', 'altre_serie': [], 'data': '2004-01-20', 'anno': 2004,
            'tipo': 'articolo', 'url_originale': url, 'url_wayback': 'https://web.archive.org/web/2016/' + url}


def direct(e):
    return wa.id_url(e['url_wayback'])


def missing_routes(e):
    return {wa.cdx_url(e['url_originale']): [cdx()], wa.cdx_url(www(e['url_originale'])): [cdx()]}


def quiet(message):
    pass


class TestRun:
    def test_writes_raw_html_and_metadata(self, tmp_path):
        e = entry(1)
        stats = wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok()]}), delay=0), log=quiet)
        folder = tmp_path / 'rules-of-the-game'
        assert (folder / 'dnd_rg_1.html').read_bytes() == PAGE
        meta = json.loads((folder / 'dnd_rg_1.json').read_text(encoding='utf-8'))
        assert meta['stato'] == 'ok' and meta['titolo'] == 'Articolo 1' and meta['serie'] == 'Rules of the Game'
        assert meta['testo'] == 'Testo di prova.' and meta['url_snapshot'] == direct(e)
        assert stats['ok'] == 1

    def test_resume_skips_what_is_done_and_what_is_missing(self, tmp_path):
        done, gone = entry(1), entry(2)
        net = FakeNet({direct(done): [ok()], **missing_routes(gone)})
        wa.run([done, gone], tmp_path, make_fetcher(net, delay=0), log=quiet)
        net2 = FakeNet()
        stats = wa.run([done, gone], tmp_path, make_fetcher(net2, delay=0), log=quiet)
        assert net2.calls == [] and stats['saltati'] == 2

    def test_missing_can_be_retried(self, tmp_path):
        gone = entry(2)
        stats = wa.run([gone], tmp_path, make_fetcher(FakeNet(missing_routes(gone)), delay=0), log=quiet)
        assert stats['mancanti'] == 1
        stats = wa.run([gone], tmp_path, make_fetcher(FakeNet({direct(gone): [ok()]}), delay=0),
                       retry_missing=True, log=quiet)
        assert stats['ok'] == 1

    def test_failed_download_is_retried_on_next_run(self, tmp_path):
        e = entry(1)
        net = FakeNet({direct(e): [(503, {}, b'')]})
        stats = wa.run([e], tmp_path, make_fetcher(net, delay=0, retries=1), log=quiet)
        assert stats['errori'] == 1
        stats = wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok()]}), delay=0), log=quiet)
        assert stats['ok'] == 1

    def test_stops_after_too_many_consecutive_failures(self, tmp_path):
        entries = [entry(n) for n in range(10)]
        net = FakeNet({direct(e): [(503, {}, b'')] for e in entries})
        stats = wa.run(entries, tmp_path, make_fetcher(net, delay=0, retries=0), max_failures=3, log=quiet)
        assert stats['errori'] == 3 and len(net.calls) == 3 and stats['interrotto']

    def test_max_counts_only_new_work(self, tmp_path):
        entries = [entry(n) for n in range(4)]
        net = FakeNet({direct(e): [ok()] for e in entries})
        wa.run(entries, tmp_path, make_fetcher(net, delay=0), limit=1, log=quiet)
        stats = wa.run(entries, tmp_path, make_fetcher(net, delay=0), limit=2, log=quiet)
        assert stats['saltati'] == 1 and stats['ok'] == 2 and len(net.calls) == 3

    def test_progress_log_has_counts_and_remaining_time(self, tmp_path):
        entries = [entry(n) for n in range(3)]
        net = FakeNet({direct(e): [ok()] for e in entries})
        lines = []
        wa.run(entries, tmp_path, make_fetcher(net, delay=5), log=lines.append)
        assert '[1/3]' in lines[0] and 'restano ~10s' in lines[0]
        assert '[2/3]' in lines[1] and 'ok 2' in lines[1]

    def test_file_entry_is_saved_as_binary(self, tmp_path):
        url = 'http://archive.wizards.com//downloads/LG_Deities.zip'
        e = {**entry(1), 'id': 'downloads_LG_Deities.zip', 'tipo': 'file', 'url_originale': url,
             'url_wayback': 'https://web.archive.org/web/2016/' + url}
        net = FakeNet({direct(e): [(200, {'content-type': 'application/zip'}, b'PK\x03\x04zip')]})
        wa.run([e], tmp_path, make_fetcher(net, delay=0), log=quiet)
        folder = tmp_path / 'rules-of-the-game'
        assert (folder / 'downloads_LG_Deities.zip').read_bytes() == b'PK\x03\x04zip'
        meta = json.loads((folder / 'downloads_LG_Deities.zip.json').read_text(encoding='utf-8'))
        assert meta['file'] == 'downloads_LG_Deities.zip' and meta['stato'] == 'ok'

    def test_html_error_page_is_not_saved_as_a_file(self, tmp_path):
        url = 'http://archive.wizards.com//downloads/LG_Deities.zip'
        e = {**entry(1), 'id': 'x.zip', 'tipo': 'file', 'url_originale': url,
             'url_wayback': 'https://web.archive.org/web/2016/' + url}
        stats = wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok()]}), delay=0), log=quiet)
        assert stats['mancanti'] == 1 and not (tmp_path / 'rules-of-the-game' / 'x.zip').exists()


# ── Riga di comando ──────────────────────────────────────────────────────

class TestCli:
    def test_builds_the_manifest_from_a_local_index(self, tmp_path):
        net = FakeNet()
        code = wa.main(['--out', str(tmp_path), '--index', str(FIXTURES / 'index.html'), '--solo-manifest'],
                       transport=net)
        saved = json.loads((tmp_path / 'manifest.json').read_text(encoding='utf-8'))
        assert code == 0 and net.calls == [] and len(saved['voci']) == 6

    def test_reuses_the_saved_manifest_and_honours_filter_and_max(self, tmp_path):
        wa.main(['--out', str(tmp_path), '--index', str(FIXTURES / 'index.html'), '--solo-manifest'],
                transport=FakeNet())
        net = FakeNet({RG1_ID: [ok()]})
        code = wa.main(['--out', str(tmp_path), '--filtra', 'dnd/rg/', '--max', '1', '--delay', '0'], transport=net)
        assert code == 0 and net.calls == [RG1_ID]
        assert (tmp_path / 'rules-of-the-game' / 'dnd_rg_20040120a.json').exists()

    def test_empty_index_is_an_error(self, tmp_path):
        net = FakeNet({wa.INDEX_URL: [ok(b'<html></html>')]})
        assert wa.main(['--out', str(tmp_path), '--delay', '0'], transport=net) == 1
        assert not (tmp_path / 'manifest.json').exists()


def index_with(*items):
    lis = ''.join(f'<li><a href="https://web.archive.org/web/2016/{url}">{title}</a> ({date})</li>'
                  for title, url, date in items)
    return wa.parse_index('<main><h2 id="full-article-list-by-category">x</h2><h3>News</h3>'
                          f'<h4>2007 News</h4><ul>{lis}</ul></main>')


class TestIndexDefects:
    def test_impossible_date_falls_back_to_the_url(self):
        e, f = index_with(
            ('Easter Eggs', 'http://archive.wizards.com/default.asp?x=dnd/news/20070401a', '2107-04-01'),
            ('Errata', 'http://archive.wizards.com/default.asp?x=dnd/mi/faq', '0000-00-00'))
        assert e['data'] is None and e['anno'] == 2007
        assert f['data'] is None and f['anno'] == 2007

    def test_navigation_parameter_does_not_make_a_new_article(self):
        base = 'http://archive.wizards.com/default.asp?x=dnd/iw/20040912a'
        zeif = 'http://archive.wizards.com/default.asp?x=lg/region/zeif'
        entries = index_with(('A', base + '&o=dnd/iweb', '2004-09-12'), ('A', base + '&o=dnd/iwfr', '2004-09-12'),
                             ('Zeif', zeif, '2006-01-01'), ('Zeif 2', zeif + '&page=2', '2006-01-01'))
        assert [e['titolo'] for e in entries] == ['A', 'Zeif', 'Zeif 2']


# ── Testo dell'articolo ──────────────────────────────────────────────────

def article(name, url=RG1):
    return wa.extract(wa.decode((FIXTURES / name).read_bytes()), url)


class TestExtract:
    def test_page_metadata(self):
        a = article('article_2003.html')
        assert a['titolo_pagina'] == 'Rules of Prova: Il titolo (Part One)'
        assert a['autore'] == 'Autrice Inventata'
        assert a['data_pagina'] == '2004-01-20'
        assert a['modello'] == '2003'

    def test_only_the_article_in_clean_paragraphs(self):
        assert article('article_2003.html')['testo'].split('\n\n') == [
            'Il titolo (Part One)', 'By Autrice Inventata',
            'Primo paragrafo con corsivo e a capo nel sorgente, perché così è.', 'Secondo paragrafo.',
            'Livello Bonus', '1 +2', 'Scarica il PDF oppure il secondo (zip, di nuovo).']

    def test_links_of_the_article_only(self):
        a = article('article_2003.html')
        assert a['link_pdf'] == ['http://archive.wizards.com/dnd/files/Esempio.pdf',
                                 'http://archive.wizards.com/files/Extra%20due.PDF?v=1']
        assert a['link_zip'] == ['http://archive.wizards.com/dnd/files/Esempio.zip']

    def test_2002_layout_with_windows_quotes(self):
        a = article('article_2002.html', 'http://archive.wizards.com/dnd/article.asp?x=dnd/wd/wd20020120a')
        assert a['modello'] == '2002'
        assert a['autore'] == 'Autore Inventato'
        assert a['testo'].split('\n\n') == ['Compositore', 'by Autore Inventato',
                                            'Testo dell’articolo con “virgolette”.']
        assert a['data_pagina'] is None

    def test_declared_latin1_is_read_as_windows(self):
        page = b'<meta content="text/html; charset=ISO-8859-1"><p>l\x92ascia</p>'
        assert 'l’ascia' in wa.decode(page)

    def test_unknown_layout_keeps_the_whole_page(self):
        a = wa.extract('<html><head><title>X</title></head><body><p>Uno</p><p>Due</p></body></html>', RG1)
        assert a['modello'] == 'pagina intera' and a['testo'] == 'Uno\n\nDue' and a['autore'] is None

    def test_run_takes_the_date_from_the_page_when_the_index_has_none(self, tmp_path):
        e = {**entry(1), 'data': None, 'anno': None}
        net = FakeNet({direct(e): [ok((FIXTURES / 'article_2003.html').read_bytes())]})
        wa.run([e], tmp_path, make_fetcher(net, delay=0), log=quiet)
        meta = json.loads((tmp_path / 'rules-of-the-game' / 'dnd_rg_1.json').read_text(encoding='utf-8'))
        assert meta['data'] == '2004-01-20' and meta['anno'] == 2004

    def test_reextract_rebuilds_text_without_network(self, tmp_path):
        e = entry(1)
        wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok()]}), delay=0), log=quiet)
        meta_path = tmp_path / 'rules-of-the-game' / 'dnd_rg_1.json'
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        meta['testo'] = 'vecchio'
        meta_path.write_text(json.dumps(meta), encoding='utf-8')
        assert wa.reextract([e], tmp_path) == 1
        assert json.loads(meta_path.read_text(encoding='utf-8'))['testo'] == 'Testo di prova.'


# ── PDF collegati ────────────────────────────────────────────────────────

PDF_URL = 'http://archive.wizards.com/dnd/files/Esempio.pdf'
PDF_ID = 'https://web.archive.org/web/2016id_/' + PDF_URL


def with_article(tmp_path):
    e = entry(1)
    body = f'<html><body><p><a href="{PDF_URL}">PDF</a></p></body></html>'.encode()
    wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok(body)]}), delay=0), log=quiet)
    return e, tmp_path / 'rules-of-the-game'


class TestPdf:
    def test_downloads_next_to_the_article_and_resumes(self, tmp_path):
        e, folder = with_article(tmp_path)
        net = FakeNet({PDF_ID: [(200, {'content-type': 'application/pdf'}, b'%PDF-1.4 x')]})
        stats = wa.run_pdfs([e], tmp_path, make_fetcher(net, delay=0), log=quiet)
        meta = json.loads((folder / 'dnd_rg_1.json').read_text(encoding='utf-8'))
        (item,) = meta['pdf']
        assert item['url'] == PDF_URL and item['stato'] == 'ok'
        assert (folder / item['file']).read_bytes() == b'%PDF-1.4 x'
        assert item['file'].startswith('dnd_rg_1__') and item['file'].lower().endswith('.pdf')
        assert stats['ok'] == 1
        net2 = FakeNet()
        stats = wa.run_pdfs([e], tmp_path, make_fetcher(net2, delay=0), log=quiet)
        assert net2.calls == [] and stats['saltati'] == 1

    def test_something_that_is_not_a_pdf_is_recorded_as_missing(self, tmp_path):
        e, folder = with_article(tmp_path)
        stats = wa.run_pdfs([e], tmp_path, make_fetcher(FakeNet({PDF_ID: [ok()]}), delay=0), log=quiet)
        assert stats['mancanti'] == 1 and not list(folder.glob('*.pdf'))

    def test_failed_pdf_is_retried(self, tmp_path):
        e, _ = with_article(tmp_path)
        broken = FakeNet({PDF_ID: [(503, {}, b'')]})
        stats = wa.run_pdfs([e], tmp_path, make_fetcher(broken, delay=0, retries=0), log=quiet)
        assert stats['errori'] == 1
        net = FakeNet({PDF_ID: [(200, {}, b'%PDF-1.4')]})
        assert wa.run_pdfs([e], tmp_path, make_fetcher(net, delay=0), log=quiet)['ok'] == 1


ZIP_URL = 'http://archive.wizards.com/dnd/files/Esempio.zip'
ZIP_ID = 'https://web.archive.org/web/2016id_/' + ZIP_URL


class TestZip:
    def article(self, tmp_path):
        e = entry(1)
        body = f'<html><body><p><a href="{ZIP_URL}">zip</a> <a href="{ZIP_URL}">ancora</a></p></body></html>'.encode()
        wa.run([e], tmp_path, make_fetcher(FakeNet({direct(e): [ok(body)]}), delay=0), log=quiet)
        return e, tmp_path / 'rules-of-the-game'

    def test_downloads_zip_once_and_resumes(self, tmp_path):
        e, folder = self.article(tmp_path)
        net = FakeNet({ZIP_ID: [(200, {'content-type': 'application/zip'}, b'PK\x03\x04dati')]})
        stats = wa.run_attachments([e], tmp_path, make_fetcher(net, delay=0), 'zip', log=quiet)
        assert stats['ok'] == 1
        (item,) = json.loads((folder / 'dnd_rg_1.json').read_text(encoding='utf-8'))['zip']
        assert item['stato'] == 'ok' and item['file'].endswith('.zip')
        assert (folder / item['file']).read_bytes() == b'PK\x03\x04dati'
        net2 = FakeNet()
        assert wa.run_attachments([e], tmp_path, make_fetcher(net2, delay=0), 'zip', log=quiet)['saltati'] == 1
        assert net2.calls == []

    def test_an_html_page_instead_of_a_zip_is_missing(self, tmp_path):
        e, folder = self.article(tmp_path)
        stats = wa.run_attachments([e], tmp_path, make_fetcher(FakeNet({ZIP_ID: [ok()]}), delay=0), 'zip', log=quiet)
        assert stats['mancanti'] == 1 and not list(folder.glob('*.zip'))


class TestCliPasses:
    def test_pdf_pass_and_offline_reextraction(self, tmp_path):
        index = str(FIXTURES / 'index.html')
        wa.main(['--out', str(tmp_path), '--index', index, '--solo-manifest'], transport=FakeNet())
        body = f'<html><body><p><a href="{PDF_URL}">PDF</a></p></body></html>'.encode()
        net = FakeNet({RG1_ID: [ok(body)], PDF_ID: [(200, {}, b'%PDF-1.4')]})
        args = ['--out', str(tmp_path), '--filtra', '20040120a', '--delay', '0']
        assert wa.main(args + ['--pdf'], transport=net) == 0
        assert len(list((tmp_path / 'rules-of-the-game').glob('*.pdf'))) == 1
        offline = FakeNet()
        assert wa.main(args + ['--riestrai'], transport=offline) == 0 and offline.calls == []
        meta = json.loads((tmp_path / 'rules-of-the-game' / 'dnd_rg_20040120a.json').read_text(encoding='utf-8'))
        assert meta['pdf'][0]['stato'] == 'ok' and meta['testo'] == 'PDF'
