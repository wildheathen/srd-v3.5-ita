"""Genera i tre mockup statici delle direzioni visive da una struttura comune.

    python docs/design/mockup/_genera.py

Ogni pagina è autonoma (stile in linea). Schermate: #lista, #fuoco, #mostri, #troll, #preparati;
variante: ?v=2 (A notte, B notte, C scuro).
"""
from pathlib import Path

DIR = Path(__file__).resolve().parent

FONTS = {
    "a": "https://fonts.googleapis.com/css2?family=Alegreya:ital,wght@0,400;0,600;1,400&family=Barlow:wght@400;500;600&family=Barlow+Semi+Condensed:wght@600;700&display=swap",
    "b": "https://fonts.googleapis.com/css2?family=Alegreya:ital,wght@0,400;0,600;1,400&family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;0,800;1,400&family=Alegreya+Sans+SC:wght@500;700;800&display=swap",
    "c": None,
}
PAGES = [
    ("a", "a-carte.html", "_a-carte.css", "A · Carte sul tavolo"),
    ("b", "b-scheda.html", "_b-scheda.css", "B · Scheda del personaggio"),
    ("c", "c-moderno.html", "_c-moderno.css", "C · Strumento moderno pulito"),
]


def main() -> None:
    body = (DIR / "_body.html").read_text(encoding="utf-8")
    base = (DIR / "_base.css").read_text(encoding="utf-8")
    for key, out, css, title in PAGES:
        style = base + "\n" + (DIR / css).read_text(encoding="utf-8")
        font = FONTS[key]
        links = (
            '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{font}">\n'
        ) if font else ""
        html = (
            "<!DOCTYPE html>\n<html lang=\"it\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            f"<title>Crystal Ball — mockup {title}</title>\n{links}<style>\n{style}</style>\n</head>\n"
            f"<body data-dir=\"{key}\">\n{body}</body>\n</html>\n"
        )
        (DIR / out).write_text(html, encoding="utf-8", newline="\n")
        print("scritto", out)
    (DIR / "index.html").write_text(indice(), encoding="utf-8", newline="\n")
    print("scritto index.html")


VARIANTI_A = [
    (1, "Carte chiare", "La proposta di partenza: carte in cartoncino chiaro sul panno verde."),
    (2, "Carte scure", "Stesse carte in versione scura, per giocare con poca luce."),
    (3, "Colori pieni", "Panno più saturo; ogni riga e i campi del dettaglio prendono una tinta leggera della scuola; gettone e livelli in ottone."),
    (4, "Scure col bordo", "Carte scure con il bordo del colore della scuola (o del tipo di mostro): la scuola si riconosce anche dal contorno."),
    (5, "Icone e compatta", "Carte chiare con un'icona per scuola al posto della sigla (nome completo al passaggio del mouse e per i lettori di schermo); dettaglio più fitto."),
]
SCHERMATE = [("lista", "Lista incantesimi"), ("fuoco", "Palla di Fuoco"), ("mostri", "Lista mostri"), ("troll", "Troll"), ("preparati", "Preparati")]
LARGHI = [
    ("a-carte-v1-fuoco-2560x1080", "21:9, 2560×1080: lista, scheda su due colonne, Preparati fissati a destra"),
    ("a-carte-v1-troll-2560x1080-chat", "21:9: il pannello sulla scheda «Chiedi» (anteprima della chat MCP, non attiva)"),
    ("a-carte-v1-fuoco-2560x1080-pannello-nascosto", "21:9 col pannello nascosto (pulsante «Preparati» in alto a destra)"),
    ("a-carte-v1-fuoco-1920x1080", "16:9, 1920×1080: tre colonne, scheda su due colonne"),
    ("a-carte-v1-fuoco-1920x1080-chat", "16:9, 1920×1080, pannello sulla chat"),
    ("a-carte-v1-troll-1440x900", "16:9, 1440×900: lo spazio non basta, il pannello è chiuso"),
    ("a-carte-v1-troll-1440x900-pannello-aperto", "1440×900: il pannello si apre sopra il dettaglio (Esc o clic fuori lo chiudono)"),
    ("a-carte-v1-fuoco-1440x900-chat", "1440×900: pannello aperto sulla chat"),
]
CSS_INDICE = """body{margin:0;font:16px/1.5 system-ui,'Segoe UI',sans-serif;color:#1b1d20;background:#f4f5f6}
main{max-width:1280px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:28px;margin:0 0 8px}h2{font-size:22px;margin:44px 0 6px}h3{font-size:18px;margin:28px 0 4px}
p{margin:0 0 8px;max-width:78ch}.note{color:#555b61;font-size:14px}
.links{display:flex;flex-wrap:wrap;gap:6px 14px;margin:8px 0 12px;font-size:15px}.links b{font-weight:600}
a{color:#2446b8}code{font-size:14px}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.shots.wide{grid-template-columns:repeat(auto-fill,minmax(520px,1fr))}
figure{margin:0}figure img{width:100%;border:1px solid #d5d8dc;border-radius:6px;display:block}
figcaption{font-size:13px;color:#555b61;margin-top:4px}"""


def _fig(nome: str, didascalia: str) -> str:
    return (f'<figure><a href="shots/{nome}.png"><img loading="lazy" src="shots/{nome}.png" alt="{didascalia}"></a>'
            f"<figcaption>{didascalia}</figcaption></figure>")


def indice() -> str:
    out = [f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Crystal Ball — mockup</title><style>{CSS_INDICE}</style></head><body><main>
<h1>Crystal Ball — mockup</h1>
<p>Davide ha scelto la direzione <b>A · Carte sul tavolo</b>. Qui sotto le cinque varianti di A da confrontare, il desktop largo con il pannello laterale e, in fondo, le direzioni scartate.</p>
<p class="note">Mockup statici, non collegati ai dati; contenuto vero (Mago livelli 2–3, Palla di Fuoco, Troll, Preparati di un mago). Valori dei campi tradotti a mano per il mockup: nei dati di oggi sono in inglese. Lancia, Nuovo giorno, Annulla e la chat sono disegnati ma non funzionano. Restringete la finestra sotto i 960 px per la vista telefono; il pannello laterale c'è solo sul desktop. Screenshot di Impeccable in <code>shots/</code> (<code>_genera.py</code>, poi <code>_screenshot.sh</code>).</p>
<h2>A · le cinque varianti</h2>"""]
    for v, nome, desc in VARIANTI_A:
        out.append(f"<h3>Variante {v} · {nome}</h3><p>{desc}</p>")
        out.append('<div class="links"><b>Apri:</b>' + "".join(f' <a href="a-carte.html?v={v}#{s}">{n}</a>' for s, n in SCHERMATE) + "</div>")
        figs = [_fig(f"a-carte-v{v}-{s}-telefono", f"v{v} · {n} · telefono") for s, n in SCHERMATE]
        out.append('<div class="shots">' + "".join(figs) + "</div>")
        out.append('<div class="shots wide" style="margin-top:10px">'
                   + _fig(f"a-carte-v{v}-lista-1440x900", f"v{v} · 1440×900")
                   + _fig(f"a-carte-v{v}-troll-1920x1080", f"v{v} · Troll · 1920×1080")
                   + _fig(f"a-carte-v{v}-fuoco-2560x1080", f"v{v} · Palla di Fuoco · 2560×1080") + "</div>")
    out.append("""<h2>Desktop largo e pannello laterale</h2>
<p>Da 1680 px di larghezza in su il pannello sta fisso a destra, con due schede: <b>Preparati</b> (Lancia, slot, Nuovo giorno) e <b>Chiedi</b>, il posto per la futura chat collegata al connettore MCP (solo anteprima). Con il dettaglio largo almeno 1000 px la scheda va su due colonne: dati a sinistra, testo a destra. Sotto i 1680 px il pannello si apre dal pulsante «Preparati» in alto e scorre sopra il dettaglio; sul telefono non c'è e i Preparati restano nella barra in basso.</p>
<div class="links"><b>Prova:</b> <a href="a-carte.html?v=1#fuoco">pannello fisso</a> <a href="a-carte.html?v=1&amp;pannello=chat#troll">chat</a> <a href="a-carte.html?v=1&amp;pannello=chiuso#fuoco">pannello nascosto</a> <a href="a-carte.html?v=1&amp;pannello=aperto#troll">pannello aperto (schermi più stretti)</a></div>
<div class="shots wide">""" + "".join(_fig(n, d) for n, d in LARGHI) + "</div>")
    out.append("<h2>Direzioni scartate</h2><p class=\"note\">B (scheda del personaggio) e C (strumento moderno pulito), per confronto. Variante 2: B notte, C scuro.</p>")
    for key, title in (("b-scheda", "B · Scheda del personaggio"), ("c-moderno", "C · Strumento moderno pulito")):
        out.append(f"<h3>{title}</h3>")
        out.append('<div class="links">' + "".join(f' <a href="{key}.html?v={v}#{s}">v{v} {n}</a>' for v in (1, 2) for s, n in SCHERMATE) + "</div>")
        out.append('<div class="shots">' + "".join(_fig(f"{key}-v{v}-{s}-telefono", f"v{v} · {n}") for v in (1, 2) for s, n in SCHERMATE) + "</div>")
    out.append("</main></body></html>\n")
    return "\n".join(out)


if __name__ == "__main__":
    main()
