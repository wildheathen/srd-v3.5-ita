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


if __name__ == "__main__":
    main()
