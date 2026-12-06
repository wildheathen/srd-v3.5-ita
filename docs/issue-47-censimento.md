# Issue #47: censimento dei problemi nei dati

Generato da `python scripts/fix_issue47.py --check --report docs/issue-47-censimento.md`.
I numeri «prima» sono misurati sui dati del commit `86f21e4a`; «dopo» è il risultato dello
script (simulato in memoria con `--check`, uguale a quello scritto senza `--check`).

Si contano le **voci** (una voce con più problemi conta una volta per tipo) e le **occorrenze**.
File guardati (numero di voci): `data/spells.json` (3623), `data/feats.json` (2987), `data/skills.json` (113), `data/classes.json` (753), `data/races.json` (42), `data/equipment.json` (269), `data/monsters.json` (2154), `data/rules.json` (19), `data/i18n/it/spells.json` (3623), `data/i18n/it/feats.json` (2987), `data/i18n/it/skills.json` (113), `data/i18n/it/classes.json` (753), `data/i18n/it/races.json` (42), `data/i18n/it/equipment.json` (269), `data/i18n/it/monsters.json` (2154), `data/i18n/it/rules.json` (19).
Le tabelle si contano sull'HTML già bilanciato: una tabella mai chiusa altrimenti non si legge.

## Come si misura e come si corregge

- **HTML**: `scripts/html_balance.py` legge ogni campo come il browser (regole HTML5 semplificate).
  «Chiusure di troppo» comprende anche `<tr>`/`<td>` fuori da una tabella; «tag mai chiusi» comprende
  i tag chiusi solo implicitamente (un `<p>` interrotto da un `<h4>`). La correzione scrive le
  chiusure dove il browser le fa già, quindi la pagina si vede come prima; cambiano la resa solo i tag
  senza «>» (il tag che inghiottivano ricompare) e le tabelle delle classi chiuse al `</div>` del blocco.
- **Celle con «?»**: «?» da solo, prima di una cifra, dentro una parola o in testa a una parola
  (dndtools.net ha scritto «?» al posto dei caratteri non ASCII). Il valore si prende da una riga della
  stessa tabella nella fonte (SRD inglese in `sources/srd/`, testo letto del manuale della voce in
  `data/text-en/<libro>/`): la tabella della fonte deve avere almeno tre righe uguali a quella dei
  dati, e la riga deve essere uguale in tutte le altre celle.
- **Righe di larghezza diversa**: righe più corte o più lunghe della larghezza più comune della tabella.
  Si correggono solo la riga troncata e il colspan dell'intestazione confermati dalla stessa tabella
  della fonte; le altre (note a piè di tabella, intestazioni con una colonna in più) restano aperte.
- **Tabelle italiane delle abilità**: campo `check` dell'overlay italiano con meno tabelle
  dell'inglese, o con tabelle irregolari, o con le vecchie tabelle `srd-table` della lettura del PDF.
  Il testo dell'SRD italiano (già nel campo, da `sources/pdf-ita/`) viene rimesso in forma di tabella
  con la forma della tabella del Manuale del Giocatore italiano letto (`data/ocr/PH/`), solo se il
  tratto sostituito ha esattamente le stesse lettere e cifre della tabella.
- **Link alle abilità**: `href="/skills/<slug>/"` di dndtools.net diventa `#/abilita/<slug>`
  (routing della #36, clic gestito come i rimandi della #40) se l'abilità esiste in `data/skills.json`;
  altrimenti resta il testo. Gli altri link a pagine inesistenti sono solo contati.
- **«?» fuori dalle tabelle**: solo contati («?» dentro una parola o prima di una cifra): non fanno
  parte del punto 1 della issue e non c'è una fonte riga per riga.

## HTML: chiusure di troppo

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/spells.json` | 29 | 29 | 0 | 0 |
| `data/feats.json` | 15 | 15 | 0 | 0 |
| `data/skills.json` | 2 | 4 | 0 | 0 |
| `data/classes.json` | 178 | 600 | 0 | 0 |
| `data/races.json` | 35 | 73 | 0 | 0 |
| `data/monsters.json` | 1576 | 17221 | 0 | 0 |
| `data/i18n/it/spells.json` | 29 | 29 | 0 | 0 |
| `data/i18n/it/feats.json` | 7 | 7 | 0 | 0 |
| `data/i18n/it/skills.json` | 2 | 3 | 0 | 0 |
| `data/i18n/it/classes.json` | 178 | 600 | 0 | 0 |
| `data/i18n/it/races.json` | 35 | 73 | 0 | 0 |
| `data/i18n/it/monsters.json` | 1576 | 17209 | 0 | 0 |

## HTML: tag mai chiusi

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/spells.json` | 29 | 29 | 0 | 0 |
| `data/feats.json` | 10 | 10 | 0 | 0 |
| `data/skills.json` | 23 | 71 | 0 | 0 |
| `data/classes.json` | 679 | 1758 | 0 | 0 |
| `data/races.json` | 3 | 3 | 0 | 0 |
| `data/monsters.json` | 43 | 84 | 0 | 0 |
| `data/i18n/it/spells.json` | 29 | 29 | 0 | 0 |
| `data/i18n/it/feats.json` | 10 | 10 | 0 | 0 |
| `data/i18n/it/skills.json` | 23 | 51 | 0 | 0 |
| `data/i18n/it/classes.json` | 679 | 1758 | 0 | 0 |
| `data/i18n/it/races.json` | 3 | 3 | 0 | 0 |
| `data/i18n/it/monsters.json` | 43 | 84 | 0 | 0 |

## Fuori tabella: «?» persi nel testo (solo conteggio)

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/spells.json` | 79 | 125 | 79 | 125 |
| `data/feats.json` | 24 | 56 | 24 | 56 |
| `data/skills.json` | 38 | 278 | 38 | 278 |
| `data/classes.json` | 90 | 534 | 90 | 534 |
| `data/monsters.json` | 5 | 12 | 5 | 12 |
| `data/i18n/it/spells.json` | 76 | 122 | 76 | 122 |
| `data/i18n/it/feats.json` | 23 | 32 | 23 | 32 |
| `data/i18n/it/skills.json` | 38 | 193 | 38 | 193 |
| `data/i18n/it/classes.json` | 90 | 533 | 90 | 533 |
| `data/i18n/it/monsters.json` | 5 | 12 | 5 | 12 |

## Tabelle: celle con «?»

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/spells.json` | 1 | 3 | 1 | 3 |
| `data/feats.json` | 1 | 4 | 1 | 4 |
| `data/skills.json` | 15 | 68 | 2 | 4 |
| `data/classes.json` | 11 | 81 | 6 | 15 |
| `data/i18n/it/spells.json` | 1 | 3 | 1 | 3 |
| `data/i18n/it/feats.json` | 1 | 4 | 1 | 4 |
| `data/i18n/it/skills.json` | 14 | 34 | 2 | 3 |
| `data/i18n/it/classes.json` | 11 | 81 | 6 | 15 |

## HTML: tag senza ">"

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/feats.json` | 11 | 20 | 0 | 0 |
| `data/skills.json` | 28 | 62 | 0 | 0 |
| `data/classes.json` | 29 | 31 | 0 | 0 |
| `data/i18n/it/feats.json` | 11 | 12 | 0 | 0 |
| `data/i18n/it/skills.json` | 27 | 57 | 0 | 0 |
| `data/i18n/it/classes.json` | 29 | 31 | 0 | 0 |

## Altri link a pagine inesistenti

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/classes.json` | 48 | 185 | 48 | 185 |
| `data/monsters.json` | 24 | 43 | 24 | 43 |
| `data/i18n/it/classes.json` | 48 | 185 | 48 | 185 |
| `data/i18n/it/monsters.json` | 24 | 43 | 24 | 43 |

## Link alle abilità dndtools

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/classes.json` | 13 | 164 | 0 | 0 |
| `data/i18n/it/classes.json` | 13 | 164 | 0 | 0 |

## Tabelle: righe di larghezza diversa

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/classes.json` | 14 | 18 | 13 | 16 |
| `data/monsters.json` | 1 | 1 | 1 | 1 |
| `data/i18n/it/skills.json` | 5 | 7 | 1 | 1 |
| `data/i18n/it/classes.json` | 14 | 18 | 13 | 16 |
| `data/i18n/it/monsters.json` | 1 | 1 | 1 | 1 |

## Tabelle IT abilità lette male

| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |
|---|---:|---:|---:|---:|
| `data/i18n/it/skills.json` | 26 | 26 | 9 | 9 |

## Correzioni fatte dallo script

| File | Correzione | Occorrenze |
|---|---|---:|
| `data/classes.json` | ? riempito dalla fonte | 66 |
| `data/classes.json` | chiuso prima del blocco seguente | 605 |
| `data/classes.json` | chiuso prima della cella seguente | 1 |
| `data/classes.json` | chiusura di troppo (tolta) | 600 |
| `data/classes.json` | colspan dell'intestazione dalla fonte | 1 |
| `data/classes.json` | link all'abilità -> voce dell'app | 164 |
| `data/classes.json` | mai chiuso (chiuso alla fine) | 1147 |
| `data/classes.json` | riga completata dalla fonte | 1 |
| `data/classes.json` | tabella troncata chiusa al </div> del blocco | 5 |
| `data/classes.json` | tag senza ">" completato | 31 |
| `data/feats.json` | chiuso prima del blocco seguente | 7 |
| `data/feats.json` | chiuso prima della chiusura del contenitore | 1 |
| `data/feats.json` | chiusura di troppo (tolta) | 15 |
| `data/feats.json` | mai chiuso (chiuso alla fine) | 2 |
| `data/feats.json` | tag senza ">" completato | 20 |
| `data/i18n/it/classes.json` | ? riempito dalla fonte | 66 |
| `data/i18n/it/classes.json` | chiuso prima del blocco seguente | 605 |
| `data/i18n/it/classes.json` | chiuso prima della cella seguente | 1 |
| `data/i18n/it/classes.json` | chiusura di troppo (tolta) | 600 |
| `data/i18n/it/classes.json` | colspan dell'intestazione dalla fonte | 1 |
| `data/i18n/it/classes.json` | link all'abilità -> voce dell'app | 164 |
| `data/i18n/it/classes.json` | mai chiuso (chiuso alla fine) | 1147 |
| `data/i18n/it/classes.json` | riga completata dalla fonte | 1 |
| `data/i18n/it/classes.json` | tabella troncata chiusa al </div> del blocco | 5 |
| `data/i18n/it/classes.json` | tag senza ">" completato | 31 |
| `data/i18n/it/feats.json` | chiuso prima del blocco seguente | 7 |
| `data/i18n/it/feats.json` | chiuso prima della chiusura del contenitore | 1 |
| `data/i18n/it/feats.json` | chiusura di troppo (tolta) | 7 |
| `data/i18n/it/feats.json` | mai chiuso (chiuso alla fine) | 2 |
| `data/i18n/it/feats.json` | tag senza ">" completato | 12 |
| `data/i18n/it/monsters.json` | chiuso prima del blocco seguente | 45 |
| `data/i18n/it/monsters.json` | chiuso prima della chiusura del contenitore | 2 |
| `data/i18n/it/monsters.json` | chiusura di troppo (tolta) | 10181 |
| `data/i18n/it/monsters.json` | mai chiuso (chiuso alla fine) | 37 |
| `data/i18n/it/monsters.json` | tag di tabella fuori da una tabella (tolto) | 7028 |
| `data/i18n/it/races.json` | chiuso prima del blocco seguente | 3 |
| `data/i18n/it/races.json` | chiusura di troppo (tolta) | 73 |
| `data/i18n/it/skills.json` | ? riempito dalla fonte | 31 |
| `data/i18n/it/skills.json` | chiuso prima del blocco seguente | 32 |
| `data/i18n/it/skills.json` | chiuso prima della chiusura del contenitore | 1 |
| `data/i18n/it/skills.json` | chiusura di troppo (tolta) | 3 |
| `data/i18n/it/skills.json` | mai chiuso (chiuso alla fine) | 19 |
| `data/i18n/it/skills.json` | tabella dal manuale italiano letto | 24 |
| `data/i18n/it/skills.json` | tag senza ">" completato | 57 |
| `data/i18n/it/skills.json` | vecchia tabella doppia tolta | 14 |
| `data/i18n/it/spells.json` | chiuso prima del blocco seguente | 29 |
| `data/i18n/it/spells.json` | chiusura di troppo (tolta) | 29 |
| `data/monsters.json` | chiuso prima del blocco seguente | 45 |
| `data/monsters.json` | chiuso prima della chiusura del contenitore | 2 |
| `data/monsters.json` | chiusura di troppo (tolta) | 10193 |
| `data/monsters.json` | mai chiuso (chiuso alla fine) | 37 |
| `data/monsters.json` | tag di tabella fuori da una tabella (tolto) | 7028 |
| `data/races.json` | chiuso prima del blocco seguente | 3 |
| `data/races.json` | chiusura di troppo (tolta) | 73 |
| `data/skills.json` | ? riempito dalla fonte | 64 |
| `data/skills.json` | chiuso prima del blocco seguente | 33 |
| `data/skills.json` | chiusura di troppo (tolta) | 4 |
| `data/skills.json` | mai chiuso (chiuso alla fine) | 38 |
| `data/skills.json` | tag senza ">" completato | 62 |
| `data/spells.json` | chiuso prima del blocco seguente | 29 |
| `data/spells.json` | chiusura di troppo (tolta) | 29 |

### Valori presi dalle fonti

Una riga per valore diverso; «×N» quando lo stesso valore è stato scritto più volte nello stesso campo.

| File | Voce | Campo | Correzione | Valore e fonte |
|---|---|---|---|---|
| `data/classes.json` | bladesinger | table_html | ? riempito dalla fonte | ? -> — (data/text-en/CW/p018.md) ×9 |
| `data/classes.json` | duskblade | table_html | ? riempito dalla fonte | ? -> — (data/text-en/PH2/p021.md) ×38 |
| `data/classes.json` | duskblade | table_html | colspan dell'intestazione dalla fonte | Spells per Day: 10 -> 6 (data/text-en/PH2/p021.md) |
| `data/classes.json` | duskblade | table_html | riga completata dalla fonte | 20th: + 6 (data/text-en/PH2/p021.md) |
| `data/classes.json` | fortunes-friend | table_html | ? riempito dalla fonte | Extra fortune, fortune?s favorite -> Extra fortune, fortune's favorite (data/text-en/CS/p039.md) |
| `data/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 11th?14th -> 11th–14th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 15th?20th -> 15th–20th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 5th?7th -> 5th–7th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 8th?10th -> 8th–10th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/classes.json` | psychic-warrior | table_html | ? riempito dalla fonte | ? -> — (sources/srd/psionics/psionic-classes.html) ×12 |
| `data/classes.json` | void-disciple | desc_html | ? riempito dalla fonte | Up to 1,000 miles (another clan?s territory) -> Up to 1,000 miles (another clan's territory) (data/text-en/CD/p073.md) |
| `data/classes.json` | void-disciple | desc_html | ? riempito dalla fonte | Up to 100 miles (same clan?s territory) -> Up to 100 miles (same clan's territory) (data/text-en/CD/p073.md) |
| `data/i18n/it/classes.json` | bladesinger | table_html | ? riempito dalla fonte | ? -> — (data/text-en/CW/p018.md) ×9 |
| `data/i18n/it/classes.json` | duskblade | table_html | ? riempito dalla fonte | ? -> — (data/text-en/PH2/p021.md) ×38 |
| `data/i18n/it/classes.json` | duskblade | table_html | colspan dell'intestazione dalla fonte | Spells per Day: 10 -> 6 (data/text-en/PH2/p021.md) |
| `data/i18n/it/classes.json` | duskblade | table_html | riga completata dalla fonte | 20th: + 6 (data/text-en/PH2/p021.md) |
| `data/i18n/it/classes.json` | fortunes-friend | table_html | ? riempito dalla fonte | Extra fortune, fortune?s favorite -> Extra fortune, fortune's favorite (data/text-en/CS/p039.md) |
| `data/i18n/it/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 11th?14th -> 11th–14th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/i18n/it/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 15th?20th -> 15th–20th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/i18n/it/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 5th?7th -> 5th–7th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/i18n/it/classes.json` | paladin | desc_html_dndtools | ? riempito dalla fonte | 8th?10th -> 8th–10th (sources/srd/basic-rules-and-legal/character-classes-ii.html) |
| `data/i18n/it/classes.json` | psychic-warrior | table_html | ? riempito dalla fonte | ? -> — (sources/srd/psionics/psionic-classes.html) ×12 |
| `data/i18n/it/classes.json` | void-disciple | desc_html | ? riempito dalla fonte | Up to 1,000 miles (another clan?s territory) -> Up to 1,000 miles (another clan's territory) (data/text-en/CD/p073.md) |
| `data/i18n/it/classes.json` | void-disciple | desc_html | ? riempito dalla fonte | Up to 100 miles (same clan?s territory) -> Up to 100 miles (same clan's territory) (data/text-en/CD/p073.md) |
| `data/i18n/it/skills.json` | balance | check | tabella dal manuale italiano letto | PH/p075 |
| `data/i18n/it/skills.json` | balance | check | tabella dal manuale italiano letto | PH/p075+075 |
| `data/i18n/it/skills.json` | balance | desc_html | ? riempito dalla fonte | 2?6 inches wide -> 2–6 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | balance | desc_html | ? riempito dalla fonte | 7?12 inches wide -> 7–12 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | climb | desc_html | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | climb | desc_html | ? riempito dalla fonte | ?10 -> –10 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | climb | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | climb | desc_html | ? riempito dalla fonte | A surface with ledges to hold on to and stand on, such as a very rough wall or a ship?s rigging. -> A surface with ledges to hold on to and stand on, such as a very rough wall or a ship’s rigging. (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | concentration | desc_html | ? riempito dalla fonte | Distracting spell?s save DC -> Distracting spell’s save DC (sources/srd/basic-rules-and-legal/skills-i.html) ×2 |
| `data/i18n/it/skills.json` | craft | check | tabella dal manuale italiano letto | PH/p069 |
| `data/i18n/it/skills.json` | craft | desc_html | ? riempito dalla fonte | Alchemist?s fire, smokestick, or tindertwig -> Alchemist’s fire, smokestick, or tindertwig (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | diplomacy | desc_html | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) ×6 |
| `data/i18n/it/skills.json` | disguise | check | tabella dal manuale italiano letto | PH/p071 ×2 |
| `data/i18n/it/skills.json` | disguise | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/i18n/it/skills.json` | disguise | desc_html | ? riempito dalla fonte | Viewer?s Spot Check Bonus -> Viewer’s Spot Check Bonus (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | escape-artist | check | tabella dal manuale italiano letto | PH/p070 |
| `data/i18n/it/skills.json` | escape-artist | desc_html | ? riempito dalla fonte | Grappler?s grapple check result -> Grappler’s grapple check result (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | forgery | check | tabella dal manuale italiano letto | PH/p076 |
| `data/i18n/it/skills.json` | forgery | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/i18n/it/skills.json` | handle-animal | check | tabella dal manuale italiano letto | PH/p067 |
| `data/i18n/it/skills.json` | handle-animal | desc_html | ? riempito dalla fonte | ?Push? an animal -> “Push” an animal (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/i18n/it/skills.json` | heal | check | tabella dal manuale italiano letto | PH/p076 |
| `data/i18n/it/skills.json` | heal | desc_html | ? riempito dalla fonte | Disease?s save DC -> Disease’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | heal | desc_html | ? riempito dalla fonte | Poison?s save DC -> Poison’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | jump | check | tabella dal manuale italiano letto | PH/p081 |
| `data/i18n/it/skills.json` | jump | check | tabella dal manuale italiano letto | PH/p082 ×2 |
| `data/i18n/it/skills.json` | listen | check | tabella dal manuale italiano letto | PH/p070 |
| `data/i18n/it/skills.json` | listen | check | tabella dal manuale italiano letto | PH/p070+070 |
| `data/i18n/it/skills.json` | move-silently | check | tabella dal manuale italiano letto | PH/p077 |
| `data/i18n/it/skills.json` | move-silently | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | move-silently | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | open-lock | check | tabella dal manuale italiano letto | PH/p084 |
| `data/i18n/it/skills.json` | perform | check | tabella dal manuale italiano letto | PH/p077 |
| `data/i18n/it/skills.json` | search | check | tabella dal manuale italiano letto | PH/p072 |
| `data/i18n/it/skills.json` | sense-motive | check | tabella dal manuale italiano letto | PH/p079 |
| `data/i18n/it/skills.json` | spot | check | tabella dal manuale italiano letto | PH/p078 |
| `data/i18n/it/skills.json` | spot | desc_html | ? riempito dalla fonte | ?1 -> –1 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | spot | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | swim | check | tabella dal manuale italiano letto | PH/p078 |
| `data/i18n/it/skills.json` | tumble | check | tabella dal manuale italiano letto | PH/p067 |
| `data/i18n/it/skills.json` | tumble | desc_html | ? riempito dalla fonte | Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player?s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. -> Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player’s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/i18n/it/skills.json` | use-magic-device | check | tabella dal manuale italiano letto | PH/p085 |
| `data/i18n/it/skills.json` | use-rope | check | tabella dal manuale italiano letto | PH/p084 |
| `data/skills.json` | balance | check | ? riempito dalla fonte | 2?6 inches wide -> 2–6 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | balance | check | ? riempito dalla fonte | 7?12 inches wide -> 7–12 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | balance | desc_html | ? riempito dalla fonte | 2?6 inches wide -> 2–6 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | balance | desc_html | ? riempito dalla fonte | 7?12 inches wide -> 7–12 inches wide (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | check | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | check | ? riempito dalla fonte | ?10 -> –10 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | check | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | check | ? riempito dalla fonte | A surface with ledges to hold on to and stand on, such as a very rough wall or a ship?s rigging. -> A surface with ledges to hold on to and stand on, such as a very rough wall or a ship’s rigging. (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | desc_html | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | desc_html | ? riempito dalla fonte | ?10 -> –10 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | climb | desc_html | ? riempito dalla fonte | A surface with ledges to hold on to and stand on, such as a very rough wall or a ship?s rigging. -> A surface with ledges to hold on to and stand on, such as a very rough wall or a ship’s rigging. (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | concentration | check | ? riempito dalla fonte | Distracting spell?s save DC -> Distracting spell’s save DC (sources/srd/basic-rules-and-legal/skills-i.html) ×2 |
| `data/skills.json` | concentration | desc_html | ? riempito dalla fonte | Distracting spell?s save DC -> Distracting spell’s save DC (sources/srd/basic-rules-and-legal/skills-i.html) ×2 |
| `data/skills.json` | craft | check | ? riempito dalla fonte | Alchemist?s fire, smokestick, or tindertwig -> Alchemist’s fire, smokestick, or tindertwig (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | craft | desc_html | ? riempito dalla fonte | Alchemist?s fire, smokestick, or tindertwig -> Alchemist’s fire, smokestick, or tindertwig (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | diplomacy | check | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) ×6 |
| `data/skills.json` | diplomacy | desc_html | ? riempito dalla fonte | ? -> — (sources/srd/basic-rules-and-legal/skills-i.html) ×6 |
| `data/skills.json` | disguise | check | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/skills.json` | disguise | check | ? riempito dalla fonte | Viewer?s Spot Check Bonus -> Viewer’s Spot Check Bonus (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | disguise | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/skills.json` | disguise | desc_html | ? riempito dalla fonte | Viewer?s Spot Check Bonus -> Viewer’s Spot Check Bonus (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | escape-artist | check | ? riempito dalla fonte | Grappler?s grapple check result -> Grappler’s grapple check result (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | escape-artist | desc_html | ? riempito dalla fonte | Grappler?s grapple check result -> Grappler’s grapple check result (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | forgery | check | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/skills.json` | forgery | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-i.html) ×3 |
| `data/skills.json` | handle-animal | check | ? riempito dalla fonte | ?Push? an animal -> “Push” an animal (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | handle-animal | desc_html | ? riempito dalla fonte | ?Push? an animal -> “Push” an animal (sources/srd/basic-rules-and-legal/skills-i.html) |
| `data/skills.json` | heal | check | ? riempito dalla fonte | Disease?s save DC -> Disease’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | heal | check | ? riempito dalla fonte | Poison?s save DC -> Poison’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | heal | desc_html | ? riempito dalla fonte | Disease?s save DC -> Disease’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | heal | desc_html | ? riempito dalla fonte | Poison?s save DC -> Poison’s save DC (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | listen | check | ? riempito dalla fonte | ?10 -> –10 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | listen | desc_html | ? riempito dalla fonte | ?10 -> –10 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | move-silently | check | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | move-silently | check | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | move-silently | desc_html | ? riempito dalla fonte | ?2 -> –2 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | move-silently | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | spot | check | ? riempito dalla fonte | ?1 -> –1 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | spot | check | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | spot | desc_html | ? riempito dalla fonte | ?1 -> –1 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | spot | desc_html | ? riempito dalla fonte | ?5 -> –5 (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | tumble | check | ? riempito dalla fonte | Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player?s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. -> Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player’s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. (sources/srd/basic-rules-and-legal/skills-ii.html) |
| `data/skills.json` | tumble | desc_html | ? riempito dalla fonte | Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player?s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. -> Tumble at one-half speed as part of normal movement, provoking no attacks of opportunity while doing so. Failure means you provoke attacks of opportunity normally. Check separately for each opponent you move past, in the order in which you pass them (player’s choice of order in case of a tie). Each additional enemy after the first adds +2 to the Tumble DC. (sources/srd/basic-rules-and-legal/skills-ii.html) |

### Letture del manuale italiano corrette prima dell'uso

| Pagina | Prima | Dopo | Motivo |
|---|---|---|---|
| PH/p077 | `### CD di  <table><thead><tr><th>Intrattenere</th>` | `<table><thead><tr><th>CD di Intrattenere</th>` | intestazione su due righe: «CD di» letto come titolo sopra la tabella (SRD: «CD di Intrattenere») |
| PH/p075 | `<th colspan="2">CD' di</th>` | `<th colspan="2">CD<sup>1</sup> di</th>` | esponente 1 letto come apostrofo (SRD: «CD1 di») |
| PH/p075 | `<th>Modificatore CD'</th>` | `<th>Modificatore CD<sup>1</sup></th>` | esponente 1 letto come apostrofo (SRD: «Modificatore CD1») |

## Altre osservazioni (non corrette)

Immagini con percorso di dndtools.net (`/static/...`), che nell'app non esistono (le icone sì/no
delle tabelle «Class skills»):

- `data/classes.json`: 312
- `data/i18n/it/classes.json`: 312

## Casi aperti (nessuna fonte certa: non corretti)

Elenco completo in `tests/fixtures/issue47_casi_aperti.json`.

### cella con ? (47)

| File | Voce | Campo | Dettaglio | Motivo |
|---|---|---|---|---|
| `data/spells.json` | reincarnate | desc_html | ? | anche la fonte ha «?» (sources/srd/spells/spells-p-r.html) |
| `data/feats.json` | superior-unarmed-strike | desc_html | 4th?7th | nessuna riga della stessa tabella nella fonte |
| `data/feats.json` | superior-unarmed-strike | desc_html | 8th?11th | nessuna riga della stessa tabella nella fonte |
| `data/feats.json` | superior-unarmed-strike | desc_html | 12th?15th | nessuna riga della stessa tabella nella fonte |
| `data/feats.json` | superior-unarmed-strike | desc_html | 16th?20th | nessuna riga della stessa tabella nella fonte |
| `data/skills.json` | escape-artist | check | Binder?s Use Rope check at +10 | nessuna riga della stessa tabella nella fonte |
| `data/skills.json` | escape-artist | desc_html | Binder?s Use Rope check at +10 | nessuna riga della stessa tabella nella fonte |
| `data/skills.json` | lucid-dreaming | check | Change one aspect of another?s dreamscape | nessuna riga della stessa tabella nella fonte |
| `data/skills.json` | lucid-dreaming | desc_html | Change one aspect of another?s dreamscape | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | divine-oracle | table_html | Improved uncanny dodge (can?t be flanked) | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | duskblade | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | duskblade | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | ebon-saint | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | moonstar-agent | table_html | Lore, Oghma?s insight | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | moonstar-agent | table_html | Laeral?s intuition | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | moonstar-agent | table_html | Mystra?s boon | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | moonstar-agent | table_html | Khelben?s call | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/spells.json` | reincarnate | desc_html | ? | anche la fonte ha «?» (sources/srd/spells/spells-p-r.html) |
| `data/i18n/it/feats.json` | superior-unarmed-strike | desc_html | 4th?7th | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/feats.json` | superior-unarmed-strike | desc_html | 8th?11th | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/feats.json` | superior-unarmed-strike | desc_html | 12th?15th | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/feats.json` | superior-unarmed-strike | desc_html | 16th?20th | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/skills.json` | escape-artist | desc_html | Binder?s Use Rope check at +10 | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/skills.json` | lucid-dreaming | check | Change one aspect of another?s dreamscape | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/skills.json` | lucid-dreaming | desc_html | Change one aspect of another?s dreamscape | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | divine-oracle | table_html | Improved uncanny dodge (can?t be flanked) | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | duskblade | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | duskblade | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | ebon-saint | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | flayerspawn-psychic | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | maester | table_html | ? | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | moonstar-agent | table_html | Lore, Oghma?s insight | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | moonstar-agent | table_html | Laeral?s intuition | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | moonstar-agent | table_html | Mystra?s boon | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | moonstar-agent | table_html | Khelben?s call | nessuna riga della stessa tabella nella fonte |

### intestazione più larga dei dati (20)

| File | Voce | Campo | Dettaglio | Motivo |
|---|---|---|---|---|
| `data/classes.json` | bardic-sage | table_html |  / Spells per Day /  | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | bloodscaled-fury | table_html | Level / BAB / Fort / Ref / Ref / Will | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | divine-agent | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | drunken-master | desc_html | Base Attack Bonus : Note  | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | ebonmar-infiltrator | table_html |  / Spells per Day | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | jester | table_html |  / Spells per Day /  | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | knight-of-the-chalice | table_html |  / Spells per day | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | knight-weave | table_html |  / Spells per Day and Spells | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | thrall-of-grazzt | table_html |  / Spells per Day/Spells Kno /  | nessuna intestazione della stessa tabella nella fonte |
| `data/classes.json` | thrall-of-orcus | table_html |  / Spells per Day/Spells Kno /  | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | bardic-sage | table_html |  / Spells per Day /  | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | bloodscaled-fury | table_html | Level / BAB / Fort / Ref / Ref / Will | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | divine-agent | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | drunken-master | desc_html | Base Attack Bonus : Note  | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | ebonmar-infiltrator | table_html |  / Spells per Day | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | jester | table_html |  / Spells per Day /  | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | knight-of-the-chalice | table_html |  / Spells per day | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | knight-weave | table_html |  / Spells per Day and Spells | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | thrall-of-grazzt | table_html |  / Spells per Day/Spells Kno /  | nessuna intestazione della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | thrall-of-orcus | table_html |  / Spells per Day/Spells Kno /  | nessuna intestazione della stessa tabella nella fonte |

### riga corta (7)

| File | Voce | Campo | Dettaglio | Motivo |
|---|---|---|---|---|
| `data/classes.json` | fiendbinder | desc_html | Marilith demon / 10th / 49 | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | thrall-of-grazzt | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna riga della stessa tabella nella fonte |
| `data/classes.json` | thrall-of-orcus | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/skills.json` | handle-animal | check | Compito generico CD / Compito generico CD | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | fiendbinder | desc_html | Marilith demon / 10th / 49 | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | thrall-of-grazzt | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna riga della stessa tabella nella fonte |
| `data/i18n/it/classes.json` | thrall-of-orcus | table_html | Level / BAB / Fort / Ref / Will / Special | nessuna riga della stessa tabella nella fonte |

### tabella abilità (9)

| File | Voce | Campo | Dettaglio | Motivo |
|---|---|---|---|---|
| `data/i18n/it/skills.json` | climb | check |  | 0 tabelle in italiano contro 2 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | concentration | check |  | 0 tabelle in italiano contro 1 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | diplomacy | check |  | 2 tabelle in italiano contro 1 in inglese, 0 irregolari, 2 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | disable-device | check |  | 0 tabelle in italiano contro 1 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | handle-animal | check |  | 2 tabelle in italiano contro 2 in inglese, 1 irregolari, 1 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | ride | check |  | 0 tabelle in italiano contro 1 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | sleight-of-hand | check |  | 1 tabelle in italiano contro 1 in inglese, 0 irregolari, 1 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | survival | check |  | 0 tabelle in italiano contro 1 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
| `data/i18n/it/skills.json` | tumble | check |  | 1 tabelle in italiano contro 2 in inglese, 0 irregolari, 0 della vecchia lettura: il testo dell’SRD non coincide con una tabella del manuale letto |
