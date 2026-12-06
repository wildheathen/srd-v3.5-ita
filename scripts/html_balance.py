#!/usr/bin/env python3
"""Tag HTML sbilanciati nei campi dei dati (issue #47, punto 4).

Legge un frammento HTML come lo legge il browser (regole HTML5 semplificate) e scrive esplicitamente quello
che il browser fa da solo:

- un tag di chiusura senza apertura ("di troppo") viene tolto: il browser lo ignora, ma un </div> di troppo
  chiude il contenitore dell'app e un </p> di troppo crea un paragrafo vuoto;
- un tag mai chiuso viene chiuso dove il browser lo chiude: un <p> prima del blocco che lo interrompe
  (<h4>, <table>, <div>, <ul> ...), un <li> prima del <li> seguente, una cella prima della cella seguente,
  un elemento prima della chiusura del suo contenitore, gli altri alla fine del campo;
- un tag senza ">" (per esempio "</p" + a capo + "<h4>") viene completato: il browser lo unisce al tag
  seguente, che sparisce (l'intestazione «Requirements» delle classi si vedeva come testo); un nome troncato
  ("</ta") diventa la chiusura dell'elemento aperto più vicino il cui nome comincia così ("</table>");
- <tr>, <td>, <th> fuori da una tabella vengono tolti (il browser li ignora: avanzi delle pagine di
  complete-reference.com).

Un solo caso cambia la resa invece di copiarla: una tabella ancora aperta quando arriva un </div> che non
chiude niente (le tabelle delle classi copiate da dndtools.net, dove il </table> manca prima del </div> del
blocco). Lì si chiude la tabella, come voleva la pagina; il browser invece la teneva aperta e spostava il
titolo «Class skills» sopra la tabella.

Uso: balance(html, eventi) -> html corretto; issues(html) -> [(tipo, tag)]. Solo libreria standard.
"""
from __future__ import annotations

import re

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source',
        'track', 'wbr'}
# elementi il cui inizio chiude un <p> aperto
P_CLOSERS = {'address', 'article', 'aside', 'blockquote', 'center', 'details', 'dialog', 'dir', 'div', 'dl',
             'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header',
             'hgroup', 'hr', 'main', 'menu', 'nav', 'ol', 'p', 'pre', 'section', 'summary', 'table', 'ul', 'li',
             'dd', 'dt'}
SCOPE = {'applet', 'caption', 'html', 'table', 'td', 'th', 'marquee', 'object', 'template'}
TABLE_PARTS = {'tr', 'td', 'th', 'tbody', 'thead', 'tfoot', 'caption', 'colgroup'}

COMMENT_RE = re.compile(r'<!--.*?(?:-->|$)', re.S)
# nome del tag fino a spazio, "/", "<" o ">"; negli attributi "<" e ">" contano solo tra virgolette
TAG_RE = re.compile(r'<(/?)([a-zA-Z][^\s/<>]*)((?:[^<>"\']|"[^"]*"|\'[^\']*\')*)(>)?')
WS = ' \t\r\n'


def _tokens(s: str):
    """(inizio, fine, chiusura?, nome, completo?, match) per ogni tag fuori dai commenti."""
    masked = COMMENT_RE.sub(lambda m: ' ' * len(m.group()), s)
    for m in TAG_RE.finditer(masked):
        yield m.start(), m.end(), bool(m.group(1)), m.group(2).lower(), m.group(4) is not None, m


def _before_ws(s: str, pos: int) -> int:
    """Dove inserire una chiusura prima di `pos`: subito dopo l'ultimo carattere non bianco."""
    while pos > 0 and s[pos - 1] in WS:
        pos -= 1
    return pos


def balance(s: str, events: list | None = None) -> str:
    """Rende bilanciato il frammento. Idempotente: balance(balance(x)) == balance(x)."""
    if not isinstance(s, str) or '<' not in s:
        return s
    ev = events if events is not None else []
    edits = []   # (inizio, fine, testo): s[inizio:fine] diventa testo
    stack = []   # nomi degli elementi aperti

    def close(idx, at, kind):
        """Chiude gli elementi da stack[idx] alla cima, scrivendo le chiusure in `at`."""
        names = stack[idx:][::-1]
        edits.append((at, at, ''.join(f'</{n}>' for n in names)))
        ev.extend((kind, n) for n in names)
        del stack[idx:]

    def find(name, scope):
        for i in range(len(stack) - 1, -1, -1):
            if stack[i] == name:
                return i
            if stack[i] in scope:
                return None
        return None

    def nearest(names):
        return next((j for j in range(len(stack) - 1, -1, -1) if stack[j] in names), None)

    for start, end, is_close, name, complete, m in _tokens(s):
        def drop(start=start, end=end, name=name):
            """Toglie il tag (anche se era appena stato completato)."""
            if edits and edits[-1][0] == start and edits[-1][1] > start:  # il tag era stato completato
                edits[-1] = (start, edits[-1][1], '')
            else:
                edits.append((start, end, ''))

        if not complete:
            fixed = name
            if is_close and name not in stack:
                fixed = next((n for n in reversed(stack) if n.startswith(name)), name)
            attrs = m.group(3).rstrip()
            edits.append((start, start + 1 + len(m.group(1)) + len(m.group(2)) + len(attrs),
                          '<' + m.group(1) + fixed + attrs + '>'))
            ev.append(('tag senza ">" completato', name))
            name = fixed
        if name in VOID:
            continue

        if not is_close:
            if name in TABLE_PARTS and 'table' not in stack:
                drop()
                ev.append(('tag di tabella fuori da una tabella (tolto)', name))
                continue
            at = _before_ws(s, start)
            if name in P_CLOSERS:
                i = find('p', SCOPE | {'button'})
                if i is not None:
                    close(i, at, 'chiuso prima del blocco seguente')
            if name == 'li':
                i = find('li', SCOPE | {'ol', 'ul'})
                if i is not None:
                    close(i, at, 'chiuso prima del <li> seguente')
            elif name in ('dd', 'dt'):
                i = nearest(('dd', 'dt', 'dl'))
                if i is not None and stack[i] != 'dl':
                    close(i, at, 'chiuso prima della voce seguente')
            elif name in ('td', 'th'):
                i = nearest(('td', 'th', 'table'))
                if i is not None and stack[i] != 'table':
                    close(i, at, 'chiuso prima della cella seguente')
            elif name in ('tr', 'tbody', 'thead', 'tfoot'):
                stop = ('tr', 'table') if name == 'tr' else ('tbody', 'thead', 'tfoot', 'table')
                i = nearest(stop)
                if i is not None and stack[i] != 'table':
                    close(i, at, 'chiuso prima della riga seguente')
            elif name == 'table':
                i = nearest(('table', 'td', 'th', 'caption'))
                if i is not None and stack[i] == 'table':
                    close(i, at, 'tabella chiusa prima di una nuova tabella')
            stack.append(name)
            continue

        # tag di chiusura
        if name == 'div' and find('div', SCOPE) is None and 'table' in stack:
            i = stack.index('table')
            if 'div' not in stack[i:]:
                close(i, _before_ws(s, start), 'tabella troncata chiusa al </div> del blocco')
                drop()
                ev.append(('chiusura di troppo (tolta)', name))
                continue
        if name in TABLE_PARTS or name == 'table':
            scope = {'html', 'table', 'template'} - ({'table'} if name == 'table' else set())
        elif name == 'p':
            scope = SCOPE | {'button'}
        elif name == 'li':
            scope = SCOPE | {'ol', 'ul'}
        else:
            scope = SCOPE
        i = find(name, scope)
        if i is None:
            drop()
            ev.append(('chiusura di troppo (tolta)', name))
            continue
        if i < len(stack) - 1:
            close(i + 1, _before_ws(s, start), 'chiuso prima della chiusura del contenitore')
        stack.pop()

    if stack:
        close(0, _before_ws(s, len(s)), 'mai chiuso (chiuso alla fine)')

    if not edits:
        return s
    out, last = [], 0
    for pos, stop, text in sorted(edits, key=lambda e: (e[0], e[1])):
        if pos < last:
            raise ValueError(f'modifiche sovrapposte in posizione {pos}')
        out.append(s[last:pos])
        out.append(text)
        last = stop
    out.append(s[last:])
    return ''.join(out)


def issues(s: str) -> list[tuple[str, str]]:
    """Problemi trovati (tipo, tag), senza modificare il testo."""
    ev: list = []
    balance(s, ev)
    return ev
