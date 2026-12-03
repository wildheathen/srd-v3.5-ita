#!/usr/bin/env python3
"""
crowdin_sync.py
Sincronizza le traduzioni da Crowdin (flat JSON) verso i file app (array JSON).

Usage:
  # Importa traduzioni da Crowdin → aggiorna data/i18n/it/*.json
  python3 scripts/crowdin_sync.py import it

  # Rigenera i file sorgente EN e IT flat (dopo aggiornamenti alla sorgente)
  python3 scripts/crowdin_sync.py generate
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from provenance import MAIN_TEXT, OVERLAY_FIELDS, mark_unverified, refresh_after_import  # noqa: E402

# Campi non traducibili da conservare. La provenienza si azzera se Crowdin cambia il testo.
METADATA_FIELDS = ["translation_source", "reviewed"] + OVERLAY_FIELDS

TRANSLATABLE_FIELDS = {
    "skills":    ["name", "source_book", "check", "action", "special", "synergy", "try_again", "restriction", "untrained", "benefit", "desc_html"],
    "classes":   ["name", "source_book", "reference", "table_html", "desc_html_dndtools", "desc_html"],
    "equipment": ["name", "category"],
    "feats":     ["name", "source_book", "reference", "desc_html"],
    "monsters":  ["name", "source_book", "desc_html"],
    "races":     ["name", "source_book", "traits", "desc_html"],
    "rules":     ["name", "desc_html"],
    "spells":    ["name", "summary_it", "school", "level", "manual_name", "reference", "desc_html"],
}

def split_old_listen_keys(flat, existing):
    """L'abilità Listen e il trucco "Listen to This" avevano lo stesso slug. Finché Crowdin manda le chiavi
    vecchie (si riconoscono da listen.benefit, che solo il trucco ha), i testi del trucco vanno al suo slug."""
    if "listen.benefit" not in flat:
        return
    for field in ("source_book", "benefit", "desc_html"):
        if f"listen.{field}" in flat:
            flat.setdefault(f"listen-to-this.{field}", flat.pop(f"listen.{field}"))
            flat.pop(f"listen.{field}", None)
    for slug, field in (("listen", "source_book"), ("listen-to-this", "name")):
        if existing.get(slug, {}).get(field):
            flat.setdefault(f"{slug}.{field}", existing[slug][field])


def load_machine(lang_code, name):
    """Testi della traduzione automatica non revisionati: {slug: {campo: testo}} (vedi mt_apply.py)."""
    path = os.path.join(ROOT, "data", "i18n", f"{lang_code}-machine", f"{name}.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {e["slug"]: e for e in json.load(f) if not e.get("reviewed")}


def is_machine_text(machine, slug, field, value):
    """True se il testo arrivato da Crowdin è uguale a un suggerimento automatico non revisionato."""
    m = machine.get(slug, {}).get(field)
    if isinstance(m, list):
        m = "\n".join(str(v) for v in m)
    return bool(m) and " ".join(m.split()) == " ".join(value.split())


def like_base(value, base_value):
    """Crowdin ha solo testi: i campi che in inglese sono un elenco (traits delle razze) tornano un elenco."""
    if not isinstance(base_value, list):
        return value
    if value == "\n".join(base_value):  # non tradotto: alcune righe inglesi contengono un a capo
        return list(base_value)
    return [line.strip() for line in value.split("\n") if line.strip()]


def keep_order(new, old):
    """Campi nell'ordine che avevano: così un import che non cambia niente non cambia il file."""
    return {k: new[k] for k in [*old, *new] if k in new}


def import_translations(lang_code):
    """
    Importa flat JSON da data/i18n/crowdin/{lang}/ 
    e aggiorna data/i18n/{lang}/*.json (formato array).
    """
    crowdin_dir = os.path.join(ROOT, "data", "i18n", "crowdin", lang_code)
    app_dir = os.path.join(ROOT, "data", "i18n", lang_code)
    os.makedirs(app_dir, exist_ok=True)

    for name, fields in TRANSLATABLE_FIELDS.items():
        crowdin_path = os.path.join(crowdin_dir, f"{name}.json")
        app_path = os.path.join(app_dir, f"{name}.json")

        if not os.path.exists(crowdin_path):
            print(f"[SKIP] {name}.json - file Crowdin non trovato")
            continue

        # Carica flat JSON da Crowdin
        with open(crowdin_path, encoding="utf-8") as f:
            flat = json.load(f)

        # Carica array esistente (se presente) per preservare metadati
        existing, end_of_file = {}, ""
        if os.path.exists(app_path):
            with open(app_path, encoding="utf-8") as f:
                text = f.read()
            existing_list = json.loads(text)
            end_of_file = "\n" if text.endswith("\n") else ""
            for entry in existing_list:
                if "slug" in entry:
                    existing[entry["slug"]] = entry

        if name == "skills":
            split_old_listen_keys(flat, existing)

        # Raggruppa per slug
        by_slug = {}
        for key, val in flat.items():
            if "." not in key:
                continue
            slug, field = key.split(".", 1)
            if slug not in by_slug:
                by_slug[slug] = {}
            by_slug[slug][field] = val

        # Voci inglesi: servono per capire se il testo importato è una traduzione
        base_path = os.path.join(ROOT, "data", f"{name}.json")
        base = {}
        if os.path.exists(base_path):
            with open(base_path, encoding="utf-8") as f:
                base = {e["slug"]: e for e in json.load(f) if e.get("slug")}

        # Costruisci nuovo array
        new_entries = []
        translated_count = 0
        machine = load_machine(lang_code, name)
        machine_skipped = 0
        for slug, translations in by_slug.items():
            entry = {"slug": slug}
            # Preserva metadati esistenti
            if slug in existing:
                for meta_key in METADATA_FIELDS:
                    if meta_key in existing[slug]:
                        entry[meta_key] = existing[slug][meta_key]
            # Aggiorna campi tradotti
            for field in fields:
                if field in translations and translations[field].strip():
                    # Crowdin può esportare anche i suggerimenti non approvati: non devono diventare
                    # testo ufficiale senza etichetta. Si tiene il valore che c'era.
                    if is_machine_text(machine, slug, field, translations[field]):
                        machine_skipped += 1
                        if existing.get(slug, {}).get(field):
                            entry[field] = existing[slug][field]
                        continue
                    entry[field] = like_base(translations[field], base.get(slug, {}).get(field))
                    translated_count += 1
            refresh_after_import(entry, existing.get(slug), base.get(slug, {}), name)
            if name in MAIN_TEXT:
                short = [f for f in fields if f not in MAIN_TEXT[name]]
                mark_unverified(entry, existing.get(slug), base.get(slug), short)
            if len(entry) > 1:  # ha almeno un campo oltre slug
                new_entries.append(keep_order(entry, existing.get(slug, {})))

        position = {slug: i for i, slug in enumerate(existing)}
        new_entries.sort(key=lambda e: position.get(e["slug"], len(position)))
        with open(app_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(new_entries, f, indent=2, ensure_ascii=False)
            f.write(end_of_file)
        print(f"[{lang_code.upper()}] {name}.json: {len(new_entries)} entries, {translated_count} campi tradotti")
        if machine_skipped:
            print(f"  {machine_skipped} campi saltati: traduzione automatica non revisionata")

def generate():
    """Rigenera i file flat Crowdin da sorgenti."""
    from crowdin_generate import generate as gen
    gen()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "import":
        lang = sys.argv[2] if len(sys.argv) > 2 else "it"
        print(f"Importando traduzioni {lang.upper()} da Crowdin...")
        import_translations(lang)
        print("Sync completato.")
    elif cmd == "generate":
        generate()
    else:
        print(f"Comando sconosciuto: {cmd}")
        print(__doc__)
        sys.exit(1)
