Dati: caratteri corrotti nei testi («Con Â-», «FaerÃ»n», «0Â° F»)

## Problema

In molti testi i caratteri speciali (lineetta lunga, apostrofo tipografico, °, ×, û) sono stati letti con la codifica sbagliata e salvati corrotti. L'app li mostra così come sono.

Esempi veri dai dati:
- `amiq-rasol`, caratteristiche: `Str 12, Dex 14, Con Â-, Int 13, Wis 15, Cha 19` (doveva essere `Con —`);
- `aboleth-grand`, descrizione: `obeys the abolethÂs telepathic commands` (doveva essere `aboleth’s`);
- `backblast`, descrizione: `found in grimoires across FaerÃ»n` (doveva essere `Faerûn`);
- `cold-endurance`, beneficio: `between 0Â° F and 90Â° F` (doveva essere `0° F`);
- `abjurant-champion`, descrizione: `equal to 5 Ã— the spell` (doveva essere `5 ×`).

## Numeri misurati (2026-12-03)

| File | Sequenze `Â…` | Sequenze `Ã…` |
|---|---|---|
| `data/monsters.json` | 6.794, di cui 2.507 `Â-` | 41 |
| `data/i18n/it/monsters.json` | 4.128 | 40 |
| `data/feats.json` | 73 | 85 |
| `data/spells.json` | 28 | 69 |
| `data/classes.json` | 5 | 40 |

- Mostri toccati: 1.254 su 2.154, tutti con fonte `complete-reference.com`. I campi più colpiti sono `desc_html` (848 voci), `level_adjustment` (693), `advancement` (285), `organization` (215), `abilities` (205) e `armor_class` (198).
- Negli incantesimi: 61 voci con `Ã»` (Faerûn) e 9 con `Ã—`.
- Nella revisione dell'interfaccia era stato stimato «2.901 volte "Â-"». Il conteggio esatto di oggi è 2.507 `Â-` in `monsters.json`, su 6.794 sequenze corrotte in tutto.

## Dove sta

- Nei dati: `data/*.json` e negli overlay `data/i18n/it/*.json` (per i mostri sono stati copiati dalla base).
- All'origine c'è l'import da complete-reference.com e da dndtools.net: il testo in Windows-1252 è stato letto come UTF-8, o il contrario.

## Proposta

1. Uno script idempotente (per esempio `scripts/fix_mojibake.py`, con `--check` come gli altri) che ripara le sequenze tipiche (`Â-`/`Â—` → `—`, `Â’`/`Â` → `’`, `Â°` → `°`, `Ã—` → `×`, `Ã»` → `û`, `Ã©` → `é`…). Ripara solo dove il risultato è un carattere sensato e lascia un elenco di quello che non sa riparare.
2. Correggere anche gli script di import, perché la corruzione non torni al prossimo giro.
3. Un test in `tests/` che fallisce se nei JSON ricompaiono le sequenze `Â` o `Ã` seguite da un carattere di controllo o di punteggiatura.

## Quando è risolta

- Lo script con `--check` riporta 0 sequenze da riparare in `data/` e `data/i18n/`.
- Il nuovo test passa in CI.
- Nell'app Amiq Rasol mostra `Con —` e non `Con Â-`, e la descrizione di Aboleth Grand riporta «aboleth’s».
- Le caratteristiche dei mostri riparati compaiono di nuovo nel riquadro numerico in cima alla carta. Oggi, se una caratteristica è corrotta, l'app mostra la riga intera come testo.

Collegata alla #32 (qualità dei dati).
