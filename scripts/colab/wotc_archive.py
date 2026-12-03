"""Scarica con garbo l'archivio degli articoli web di Wizards of the Coast per D&D 3e (2000-2009).

L'indice è https://orbitalflower.github.io/rpg/wizards-3e-archive.html; gli articoli vengono dagli
snapshot della Wayback Machine, in variante "id_" (l'originale, senza barra né link riscritti).
Gira su una VM Colab solo CPU e usa soltanto la libreria standard.

Uso:
  python wotc_archive.py --out <cartella> [--max N] [--delay 5] [--pdf] [--zip]
  python wotc_archive.py --out <cartella> --riestrai      # rifà il testo dagli HTML, senza rete

Nella cartella di uscita: manifest.json e una sottocartella per serie con <id>.html (grezzo) e
<id>.json (metadati e testo). Rilanciando, ciò che c'è già viene saltato.
"""
import argparse
import email.utils
import gzip
import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import namedtuple
from datetime import datetime, timezone
from functools import partial
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

INDEX_URL = "https://orbitalflower.github.io/rpg/wizards-3e-archive.html"
USER_AGENT = "crystal-ball-archiver/0.1"
ARCHIVE_HOSTS = {"web.archive.org", "wayback.archive-it.org"}
FILE_EXTENSIONS = (".zip", ".pdf", ".exe", ".sit", ".hqx", ".jpg", ".jpeg", ".gif", ".png", ".doc", ".rtf", ".xls")
SNAPSHOT_RE = re.compile(r"^(https?://(?:web\.archive\.org/web|wayback\.archive-it\.org/\d+)/\d+)(?:[a-z]{2}_)?/(.+)$")

Response = namedtuple("Response", "status headers body url")


class FetchError(Exception):
    """Errore passeggero (rete, 429, 5xx) rimasto tale dopo tutti i tentativi."""


# ── URL ──────────────────────────────────────────────────────────────────

def original_url(url):
    """URL originale contenuto in un URL Wayback; gli altri URL tornano invariati."""
    m = SNAPSHOT_RE.match(url)
    return m.group(2) if m else url


def id_url(url):
    m = SNAPSHOT_RE.match(url)
    return f"{m.group(1)}id_/{m.group(2)}" if m else url


def cdx_url(url):
    query = urllib.parse.urlencode({"url": url, "output": "json", "limit": -1, "filter": "statuscode:200"})
    return "https://web.archive.org/cdx/search/cdx?" + query


def is_wizards(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host == "wizards.com" or host.endswith(".wizards.com")


def url_key(url):
    """Chiave di deduplica: www e archive sono lo stesso sito, maiuscole e doppie barre non contano."""
    parts = urllib.parse.urlsplit(url)
    host = re.sub(r"^(www|archive)\.", "", (parts.hostname or "").lower())
    path = re.sub(r"/{2,}", "/", parts.path)
    # o= dice solo da quale menu si è arrivati
    query = "&".join(p for p in parts.query.split("&") if not p.lower().startswith("o="))
    return f"{host}{path}?{query}".lower().rstrip("?")


def page_identity(url):
    """Cosa identifica la pagina: il parametro x= dei vari .asp, altrimenti il percorso."""
    parts = urllib.parse.urlsplit(url)
    x = urllib.parse.parse_qs(parts.query).get("x")
    value = x[0] if x else parts.path
    return re.sub(r"/{2,}", "/", value).strip("/").lower()


def host_variants(url):
    """L'URL com'è e con l'altro nome del sito: prima del 2014 gli articoli stavano su www."""
    other = None
    if "//archive.wizards.com" in url:
        other = url.replace("//archive.wizards.com", "//www.wizards.com", 1)
    elif "//www.wizards.com" in url:
        other = url.replace("//www.wizards.com", "//archive.wizards.com", 1)
    return [url, other] if other else [url]


# ── Indice ───────────────────────────────────────────────────────────────

def squeeze(text):
    return re.sub(r"\s+", " ", text).strip()


class IndexParser(HTMLParser):
    """Raccoglie i link dell'elenco per categoria e per anno, con i titoli h3/h4 che li contengono."""

    CONTENT = ("full-article-list-by-category", "indices-by-year")

    def __init__(self):
        super().__init__()
        self.links = []          # dict: href, title, tail, h2, h3, h4, kind
        self.h2 = self.h3 = self.h4 = ""
        self.heading = None
        self.li = 0
        self.paragraph = None    # testo del <p> aperto
        self.link = None         # <a> aperto
        self.tail_of = None      # link di cui si sta leggendo la data
        self.original_index = None
        self.items_in_block = 0

    def close_block(self):
        """Una sezione senza elenco è fatta della sola pagina "Original index": si tiene quella."""
        if self.original_index and not self.items_in_block and self.h2 == self.CONTENT[0]:
            self.links.append(self.original_index)
        self.original_index = None
        self.items_in_block = 0

    def context(self, href, kind):
        return {"href": href, "title": "", "tail": "", "h2": self.h2, "h3": self.h3, "h4": self.h4, "kind": kind}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tail_of = None
        if tag in ("h2", "h3", "h4"):
            self.close_block()
            self.heading = tag
            if tag == "h2":
                self.h2, self.h3, self.h4 = attrs.get("id") or "", "", ""
            elif tag == "h3":
                self.h3, self.h4 = "", ""
            else:
                self.h4 = ""
        elif tag == "li":
            self.li += 1
        elif tag == "p":
            self.paragraph = ""
        elif tag == "a" and self.h2 in self.CONTENT and attrs.get("href"):
            if self.li:
                self.link = self.context(attrs["href"], "voce")
            elif self.paragraph is not None and squeeze(self.paragraph).startswith("Original index"):
                self.link = self.context(attrs["href"], "indice")

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            if self.link["kind"] == "voce":
                self.links.append(self.link)
                self.items_in_block += 1
                self.tail_of = self.link
            else:
                self.original_index = self.link
            self.link = None
            return
        self.tail_of = None
        if tag == self.heading:
            self.heading = None
        elif tag == "li":
            self.li = max(0, self.li - 1)
        elif tag == "p":
            self.paragraph = None

    def handle_data(self, data):
        if self.heading == "h3":
            self.h3 += data
        elif self.heading == "h4":
            self.h4 += data
        if self.link:
            self.link["title"] += data
        elif self.tail_of:
            self.tail_of["tail"] += data
        if self.paragraph is not None:
            self.paragraph += data

    def close(self):
        super().close()
        self.close_block()


def make_id(url, used):
    parts = urllib.parse.urlsplit(url)
    x = urllib.parse.parse_qs(parts.query).get("x")
    if x:
        script = parts.path.rsplit("/", 1)[-1].lower()
        raw = x[0] if script == "default.asp" else f"{script.split('.')[0]}_{x[0]}"
    else:
        raw = parts.path
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("_.") or "pagina"
    if len(name) > 120 or name.lower() in used:
        name = f"{name[:110]}-{hashlib.sha1(url.encode()).hexdigest()[:8]}"
    used.add(name.lower())
    return name


def year_of(date, url, series):
    if date:
        return int(date[:4])
    m = re.search(r"(?<!\d)(200\d)(0[1-9]|1[0-2])([0-2]\d|3[01])", url) or re.match(r"(200\d)\b", series)
    return int(m.group(1)) if m else None


def parse_index(html):
    """Indice di orbitalflower -> voci del manifest, una per URL originale di wizards.com."""
    parser = IndexParser()
    parser.feed(html)
    parser.close()
    entries, seen, used_ids = [], {}, set()
    for link in parser.links:
        href = link["href"].strip()
        url = original_url(href)
        if not is_wizards(url):
            continue
        h3, h4 = squeeze(link["h3"]), squeeze(link["h4"])
        series = h4 or h3
        section = f"Indices by year: {h3}" if link["h2"] == "indices-by-year" else h3
        key = url_key(url)
        if key in seen:
            first = seen[key]
            if series != first["serie"] and series not in first["altre_serie"]:
                first["altre_serie"].append(series)
            continue
        m = re.match(r"\s*\((\d{4}-\d{2}-\d{2})\)", link["tail"])
        date = m.group(1) if m and "1999" <= m.group(1)[:4] <= "2015" else None  # nell'indice ci sono refusi
        title = squeeze(link["title"])
        if link["kind"] == "indice":
            kind, title = "indice", series
        elif urllib.parse.urlsplit(url).path.lower().endswith(FILE_EXTENSIONS):
            kind = "file"
        else:
            kind = "articolo"
        entry = {"id": make_id(url, used_ids), "titolo": title, "sezione": section, "serie": series,
                 "altre_serie": [], "data": date, "anno": year_of(date, url, series), "tipo": kind,
                 "url_originale": url,
                 "url_wayback": href if SNAPSHOT_RE.match(href) else f"https://web.archive.org/web/2016/{href}"}
        seen[key] = entry
        entries.append(entry)
    return entries


# ── Rete ─────────────────────────────────────────────────────────────────

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http_transport(url, timeout=90):
    """Una sola richiesta HTTP, senza seguire i redirect (li segue Fetcher, con la sua attesa)."""
    opener = urllib.request.build_opener(_NoRedirect)
    # gli URL Wayback possono contenere spazi o caratteri non ASCII
    safe = urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*-._~")
    request = urllib.request.Request(safe, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(request, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def decompress(body, headers):
    """La variante id_ ripropone la compressione originale della pagina."""
    encoding = headers.get("content-encoding", "").lower()
    if body[:2] == b"\x1f\x8b" and "gzip" in encoding:
        return gzip.decompress(body)
    if encoding == "deflate":
        try:
            return zlib.decompress(body)
        except zlib.error:
            return body
    return body


class Fetcher:
    """Richieste distanziate di `delay` secondi, con attesa crescente su 429, 5xx ed errori di rete."""

    def __init__(self, transport=http_transport, delay=5.0, retries=6, backoff=30.0, max_backoff=900.0,
                 sleep=time.sleep, clock=time.monotonic, wall_clock=time.time, log=None):
        self.transport, self.delay, self.retries = transport, delay, retries
        self.backoff, self.max_backoff = backoff, max_backoff
        self.sleep, self.clock, self.wall_clock = sleep, clock, wall_clock
        self.log = log or (lambda message: None)
        self.last = None
        self.requests = 0

    def retry_after(self, headers):
        value = headers.get("retry-after", "").strip()
        if value.isdigit():
            return int(value)
        try:
            return max(0.0, email.utils.parsedate_to_datetime(value).timestamp() - self.wall_clock())
        except (TypeError, ValueError):
            return 0

    def request(self, url):
        for attempt in range(self.retries + 1):
            if self.last is not None:
                wait = self.delay - (self.clock() - self.last)
                if wait > 0:
                    self.sleep(wait)
            self.last = self.clock()
            self.requests += 1
            asked = 0
            try:
                status, headers, body = self.transport(url)
            except (OSError, http.client.HTTPException) as e:
                problem = f"{type(e).__name__}: {e}"
            else:
                # con memento-datetime lo status è quello catturato allora, non un guasto di oggi
                if "memento-datetime" in headers or (status != 429 and status < 500):
                    return status, headers, body
                problem, asked = f"HTTP {status}", self.retry_after(headers)
            if attempt == self.retries:
                break
            pause = max(asked, min(self.backoff * 2 ** attempt, self.max_backoff))
            self.log(f"  {problem}: nuovo tentativo tra {pause:.0f}s ({url})")
            self.sleep(pause)
        raise FetchError(f"{problem} dopo {self.retries + 1} tentativi: {url}")

    def get(self, url):
        """Segue i redirect solo dentro l'archivio: mai verso il sito vivo di Wizards."""
        for _ in range(10):
            status, headers, body = self.request(url)
            if status in (301, 302, 303, 307, 308) and headers.get("location"):
                target = urllib.parse.urljoin(url, headers["location"])
                if (urllib.parse.urlsplit(target).hostname or "") in ARCHIVE_HOSTS:
                    url = id_url(target)
                    continue
            return Response(status, headers, decompress(body, headers), url)
        return Response(310, {}, b"", url)


def fetch_snapshot(fetcher, url_wayback, original):
    """Lo snapshot indicato dall'indice; se manca, l'ultimo con status 200 secondo la CDX API."""
    r = fetcher.get(id_url(url_wayback))
    if r.status == 200 and page_identity(original_url(r.url)) == page_identity(original):
        return r
    for variant in host_variants(original):
        answer = fetcher.get(cdx_url(variant))
        if answer.status != 200 or not answer.body.strip():
            continue
        try:
            rows = json.loads(answer.body)
        except ValueError as e:
            raise FetchError(f"risposta CDX illeggibile per {variant}: {e}") from e
        if len(rows) < 2:
            continue
        row = dict(zip(rows[0], rows[-1]))
        r = fetcher.get(f"https://web.archive.org/web/{row['timestamp']}id_/{row['original']}")
        if r.status == 200:
            return r
    return None


# ── Estrazione ───────────────────────────────────────────────────────────

def decode(body, content_type=""):
    m = re.search(r"charset=[\"']?([\w-]+)", content_type) or \
        re.search(r"charset=[\"']?([\w-]+)", body[:4096].decode("ascii", "replace"))
    declared = m.group(1).lower() if m else ""
    if declared in ("", "utf-8", "utf8"):
        try:
            return body.decode("utf-8")
        except UnicodeDecodeError:
            pass
    # le pagine dichiarate latin-1 usano in realtà le virgolette di Windows
    return body.decode("cp1252", "replace")


class TextParser(HTMLParser):
    BLOCKS = {"p", "br", "div", "table", "tr", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6",
              "blockquote", "hr", "pre"}
    SKIP = {"script", "style", "title", "noscript"}

    def __init__(self):
        super().__init__()
        self.paragraphs, self.current, self.skip = [], "", 0
        self.links = []

    def flush(self):
        text = squeeze(self.current)
        if text:
            self.paragraphs.append(text)
        self.current = ""

    def handle_starttag(self, tag, attrs):
        if tag == "a" and dict(attrs).get("href"):
            self.links.append(dict(attrs)["href"].strip())
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCKS:
            self.flush()
        elif tag in ("td", "th"):
            self.current += " "

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCKS:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.current += data


def article_region(html):
    """La parte di pagina che contiene l'articolo, secondo i due modelli del sito."""
    m = re.search(r"class=[\"']size4red", html)
    if m:  # modello dal 2003: dal titolo ai riquadri degli articoli recenti
        start = html.rfind("<", 0, m.start())
        end = html.find("article_box_1a.jpg", start)
        return "2003", html[start:html.rfind("<", start, end) if end > 0 else len(html)]
    m = re.search(r"<td\s+valign=[\"']?top[\"']?\s+width=[\"']?580\b", html, re.I)
    if m:  # modello del 2002: la colonna centrale, fino alla riga di chiusura
        end = html.find("dnd_terminator", m.start())
        if end > 0:
            return "2002", html[m.start():html.rfind("<", m.start(), end)]
    return "pagina intera", html


def first_text(pattern, html):
    m = re.search(pattern, html, re.I | re.S)
    return squeeze(unescape(re.sub(r"<[^>]+>", "", m.group(1)))) if m else ""


def find_author(html, paragraphs):
    for pattern in (r'<meta\s+name="target"\s+content="([^"]*)"', r'class="byline"[^>]*>(.*?)</span>'):
        m = re.match(r"[,\s]*by\s+(.+)", first_text(pattern, html), re.I)
        if m:
            return m.group(1).strip(" ,")
    for text in paragraphs[:6]:
        m = re.fullmatch(r"by\s+(.{3,80})", text, re.I)
        if m:
            return m.group(1)
    return None


def extract(html, url):
    model, region = article_region(html)
    parser = TextParser()
    parser.feed(region)
    parser.close()
    parser.flush()
    links = {".pdf": [], ".zip": []}
    for href in parser.links:
        try:
            target = original_url(urllib.parse.urljoin(url, href))
            extension = urllib.parse.urlsplit(target).path[-4:].lower()
        except ValueError:  # href malformato
            continue
        if extension in links and target not in links[extension]:
            links[extension].append(target)
    date = re.search(r'class="nboxdate"[^>]*>\s*(\d\d)/(\d\d)/(\d{4})', html)
    return {"titolo_pagina": first_text(r"<title[^>]*>(.*?)</title>", html),
            "autore": find_author(html, parser.paragraphs),
            "data_pagina": f"{date.group(3)}-{date.group(1)}-{date.group(2)}" if date else None,
            "modello": model, "testo": "\n\n".join(parser.paragraphs),
            "link_pdf": links[".pdf"], "link_zip": links[".zip"]}


# ── Salvataggio e giro ───────────────────────────────────────────────────

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "").replace("’", "")).strip("-") or "varie"


def paths_for(entry, out):
    folder = Path(out) / slug(entry["serie"])
    if entry["tipo"] == "file":
        return folder / entry["id"], folder / f"{entry['id']}.json"
    return folder / f"{entry['id']}.html", folder / f"{entry['id']}.json"


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_json(path, value):
    write_atomic(path, json.dumps(value, ensure_ascii=False, indent=1).encode("utf-8"))


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def is_done(entry, out, retry_missing):
    raw, meta_path = paths_for(entry, out)
    meta = read_json(meta_path)
    if not meta:
        return False
    if meta.get("stato") == "mancante":
        return not retry_missing
    return raw.exists()


def add_text(meta, body, content_type=""):
    meta.update(extract(decode(body, content_type), meta["url_originale"]))
    if not meta.get("data") and meta["data_pagina"]:
        meta["data"], meta["anno"] = meta["data_pagina"], int(meta["data_pagina"][:4])


def reextract(entries, out):
    """Rifà testo e metadati dagli HTML già salvati, senza rete."""
    count = 0
    for entry in entries:
        raw, meta_path = paths_for(entry, out)
        meta = read_json(meta_path)
        if meta and meta.get("stato") == "ok" and entry["tipo"] != "file" and raw.exists():
            add_text(meta, raw.read_bytes())
            write_json(meta_path, meta)
            count += 1
    return count


def process(entry, out, fetcher):
    raw, meta_path = paths_for(entry, out)
    r = fetch_snapshot(fetcher, entry["url_wayback"], entry["url_originale"])
    is_file = entry["tipo"] == "file"
    # per un file, una pagina HTML al suo posto vuol dire che il file non è stato archiviato
    if r is not None and is_file and r.body.lstrip()[:1] == b"<":
        r = None
    meta = dict(entry)
    meta["scaricato"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if r is None:
        meta["stato"] = "mancante"
    else:
        meta.update(stato="ok", url_snapshot=r.url, file=raw.name, byte=len(r.body))
        write_atomic(raw, r.body)
        if not is_file:
            add_text(meta, r.body, r.headers.get("content-type", ""))
    write_json(meta_path, meta)
    return meta["stato"]


def duration(seconds):
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    if hours:
        return f"{hours}h {rest // 60:02d}m"
    if rest >= 60:
        return f"{rest // 60}m {rest % 60:02d}s"
    return f"{rest}s"


def work_through(jobs, skipped, fetcher, limit, max_failures, log):
    """Esegue i lavori (etichetta, url, funzione) con conteggi, tempo restante e arresto di sicurezza."""
    stats = {"ok": 0, "mancanti": 0, "errori": 0, "saltati": skipped, "interrotto": False}
    if limit is not None:
        jobs = jobs[:limit]
    started, failures = fetcher.clock(), 0
    for i, (label, url, job) in enumerate(jobs, 1):
        try:
            state = job()
        except Exception as e:  # una voce difettosa non deve fermare ore di lavoro
            state = "errore"
            stats["errori"] += 1
            failures += 1
            log(f"  errore su {url}: {e}")
        else:
            stats["ok" if state == "ok" else "mancanti"] += 1
            failures = 0
        elapsed = fetcher.clock() - started
        left = max(elapsed / i, fetcher.delay) * (len(jobs) - i)
        log(f"[{i}/{len(jobs)}] {state} {label} | ok {stats['ok']}, mancanti {stats['mancanti']}, "
            f"errori {stats['errori']}, saltati {stats['saltati']} | "
            f"trascorsi {duration(elapsed)}, restano ~{duration(left)}")
        if failures >= max_failures:
            stats["interrotto"] = True
            log(f"Interrotto dopo {failures} errori di fila: l'archivio non risponde. Rilanciare più tardi.")
            break
    return stats


def run(entries, out, fetcher, limit=None, retry_missing=False, max_failures=5, log=print):
    todo = [e for e in entries if not is_done(e, out, retry_missing)]
    jobs = [(f"{slug(e['serie'])}/{e['id']}", e["url_originale"], partial(process, e, out, fetcher)) for e in todo]
    return work_through(jobs, len(entries) - len(todo), fetcher, limit, max_failures, log)


# ── Allegati PDF e ZIP (secondo passaggio) ───────────────────────────────

ATTACHMENTS = {"pdf": (".pdf", lambda body: b"%PDF" in body[:1024]),
               "zip": (".zip", lambda body: body[:4] == b"PK")}


def attachment_name(entry_id, url, ext=".pdf"):
    base = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])[:-len(ext)]
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base)[:60]
    return f"{entry_id}__{base}-{hashlib.sha1(url.encode()).hexdigest()[:6]}{ext}"


def pdf_name(entry_id, url):
    return attachment_name(entry_id, url, ".pdf")


def process_attachment(entry, url, out, fetcher, kind="pdf"):
    ext, valid = ATTACHMENTS[kind]
    meta_path = paths_for(entry, out)[1]
    r = fetch_snapshot(fetcher, f"https://web.archive.org/web/2016/{url}", url)
    item = {"url": url, "stato": "mancante"}
    if r is not None and valid(r.body):
        item.update(stato="ok", file=attachment_name(entry["id"], url, ext), url_snapshot=r.url, byte=len(r.body))
        write_atomic(meta_path.with_name(item["file"]), r.body)
    meta = read_json(meta_path)
    meta[kind] = [p for p in meta.get(kind, []) if p["url"] != url] + [item]
    write_json(meta_path, meta)
    return item["stato"]


def process_pdf(entry, url, out, fetcher):
    return process_attachment(entry, url, out, fetcher, "pdf")


def run_attachments(entries, out, fetcher, kind="pdf", limit=None, retry_missing=False, max_failures=5, log=print):
    jobs, skipped = [], 0
    for entry in entries:
        meta_path = paths_for(entry, out)[1]
        meta = read_json(meta_path) or {}
        known = {p["url"]: p for p in meta.get(kind, [])}
        for url in dict.fromkeys(meta.get(f"link_{kind}", [])):
            item = known.get(url)
            if item and (meta_path.with_name(item["file"]).exists() if item["stato"] == "ok" else not retry_missing):
                skipped += 1
                continue
            jobs.append((f"{kind} di {entry['id']}", url, partial(process_attachment, entry, url, out, fetcher, kind)))
    return work_through(jobs, skipped, fetcher, limit, max_failures, log)


def run_pdfs(entries, out, fetcher, **options):
    return run_attachments(entries, out, fetcher, "pdf", **options)


# ── Riga di comando ──────────────────────────────────────────────────────

def load_manifest(out, index, fetcher):
    """Il manifest salvato, a meno che --index non chieda di rifarlo."""
    path = out / "manifest.json"
    if index is None:
        saved = read_json(path)
        if saved:
            return saved["voci"]
        index = INDEX_URL
    if index.startswith("http"):
        r = fetcher.get(index)
        if r.status != 200:
            raise FetchError(f"indice non scaricato (HTTP {r.status}): {index}")
        html = decode(r.body, r.headers.get("content-type", ""))
    else:
        html = Path(index).read_text(encoding="utf-8")
    entries = parse_index(html)
    if entries:
        write_json(path, {"fonte": INDEX_URL, "generato": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          "voci": entries})
    return entries


def log_line(message):
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def main(argv=None, transport=http_transport):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="cartella di uscita")
    ap.add_argument("--index", help="file o URL dell'indice (rifà il manifest)")
    ap.add_argument("--delay", type=float, default=5.0, help="secondi tra due richieste (predefinito 5)")
    ap.add_argument("--max", type=int, help="al massimo N voci nuove (per le prove)")
    ap.add_argument("--filtra", help="solo le voci il cui URL originale contiene questa espressione regolare")
    ap.add_argument("--riprova-mancanti", action="store_true", help="ritenta anche le voci senza snapshot")
    ap.add_argument("--solo-manifest", action="store_true", help="scrive manifest.json e si ferma")
    ap.add_argument("--pdf", action="store_true", help="dopo gli articoli scarica i PDF che linkano")
    ap.add_argument("--zip", action="store_true", help="dopo gli articoli scarica gli ZIP che linkano (non li apre)")
    ap.add_argument("--riestrai", action="store_true", help="rifà il testo dagli HTML salvati, senza rete")
    a = ap.parse_args(argv)
    out = Path(a.out)
    fetcher = Fetcher(transport=transport, delay=a.delay, log=log_line)
    try:
        entries = load_manifest(out, a.index, fetcher)
    except (FetchError, OSError) as e:
        log_line(str(e))
        return 1
    if not entries:
        log_line("Nessuna voce nell'indice: la pagina è cambiata?")
        return 1
    log_line(f"Manifest: {len(entries)} voci")
    if a.solo_manifest:
        return 0
    if a.filtra:
        entries = [e for e in entries if re.search(a.filtra, e["url_originale"], re.I)]
    if a.riestrai:
        log_line(f"Testo rifatto per {reextract(entries, out)} voci")
        return 0
    options = {"limit": a.max, "retry_missing": a.riprova_mancanti, "log": log_line}
    stats = run(entries, out, fetcher, **options)
    log_line(f"Articoli: {stats}, richieste {fetcher.requests}")
    if a.pdf and not stats["interrotto"]:
        stats = run_pdfs(entries, out, fetcher, **options)
        log_line(f"PDF: {stats}, richieste totali {fetcher.requests}")
    if a.zip and not stats["interrotto"]:
        stats = run_attachments(entries, out, fetcher, "zip", **options)
        log_line(f"ZIP: {stats}, richieste totali {fetcher.requests}")
    return 2 if stats["interrotto"] else 0


if __name__ == "__main__":
    sys.exit(main())
