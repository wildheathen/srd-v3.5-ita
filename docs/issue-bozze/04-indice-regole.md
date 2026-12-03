Regole: indice delle pagine e ricerca dentro la pagina

## Problema

Le 19 pagine della sezione Regole sono lunghissime e non hanno un indice. Al tavolo, trovare «Lottare» o «Colpo di grazia» vuol dire scorrere a mano decine di schermate. Sul telefono una pagina arrivava a circa 40.000 px di altezza.

## Numeri misurati (2026-12-03, testo dell'overlay italiano dove c'è)

| Pagina | Parole | Titoli interni (h2-h4) | Tabelle |
|---|---|---|---|
| Oggetti Magici — Oggetti Meravigliosi | 25.891 | 2 | 17 |
| Natura, Clima e Ambiente | 22.710 | 66 | 16 |
| Oggetti Magici — Armature e Armi | 13.668 | 7 | 18 |
| Abilità Speciali e Condizioni | 12.080 | 41 | 4 |
| Oggetti Magici — Intelligenti, Maledetti e Artefatti | 12.070 | 16 | 13 |
| Abilità I | 11.106 | 33 | 18 |
| Abilità II | 10.559 | 22 | 22 |
| Combattimento II — Movimento e Azioni Speciali | 10.324 | 45 | 8 |

In tutto le 19 pagine contano circa 181.000 parole. Alcune pagine non hanno quasi titoli: *Oggetti Meravigliosi* ne ha 2 su quasi 26.000 parole, perché gli oggetti sono scritti come paragrafi con il nome in grassetto.

## Dove sta

- `frontend/app.js`: `renderRules`, che mostra titolo e `desc_html` interi.
- `data/rules.json` e `data/i18n/it/rules.json`: la struttura dei titoli dipende dal parser (`scripts/parse_srd.py`).

## Proposta

1. **Indice generato** dai titoli h2-h4 della pagina, con un link per titolo:
   - sul desktop fisso a sinistra del testo, nello spazio della carta su due colonne;
   - sul telefono in un pulsante «Indice» nella testata.
2. Dove mancano i titoli (oggetti meravigliosi), usare i nomi in grassetto a inizio paragrafo come voci dell'indice. In alternativa, correggere il parser perché diventino titoli.
3. **«Cerca nella pagina»:** campo nella testata che evidenzia e scorre alle occorrenze; l'evidenziazione esiste già (`highlightHtml`).
4. Ogni voce dell'indice ha un'ancora, così da combinarsi con i link diretti (bozza 03), per esempio `#/regole/combattimento-ii/lottare`.

## Quando è risolta

- Ogni pagina delle Regole con almeno 3 titoli (o nomi in grassetto) mostra l'indice.
- Da «Combattimento II», toccando «Lottare» nell'indice, si arriva alla sezione in un tocco, su telefono e desktop.
- Su *Oggetti Meravigliosi* l'indice elenca gli oggetti.
- La ricerca nella pagina trova «colpo di grazia» in «Combattimento» ed evidenzia il punto.
