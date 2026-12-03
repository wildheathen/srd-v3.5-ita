Dati: etichette italiane con valori inglesi («Tiro salvezza: None», «Raggio: Long (400 ft.)»)

## Problema

Con la lingua italiana l'app mostra le etichette dei campi in italiano, ma i valori restano in inglese. Esempi dalla carta di *Palla di Fuoco*:
- «Raggio: Long (400 ft. + 40 ft./level)»;
- «Tempo di lancio: 1 standard action»;
- «Tiro salvezza: Reflex half»;
- «Resistenza incantesimi: Yes».

Il Troll in italiano è un «Large Giant», con «Darkvision 90 ft.», «Claw +9 melee». Al tavolo un giocatore italiano deve tradurre di testa, comprese le unità (piedi invece di metri).

Due casi particolari:
- «None» è un valore vero («Tiro salvezza: Nessuno»), non un dato mancante: va tradotto, non nascosto.
- 146 incantesimi non hanno nessuno dei campi base: componenti, tempo di lancio, raggio, durata e tiro salvezza sono tutti vuoti. Per esempio *Cura Ferite Minori* mostra solo scuola e livello. Sono soprattutto del Manuale del Giocatore (39) e di Frostburn (12).

## Numeri misurati (2026-12-03)

- Incantesimi: tutti i 3.623 hanno l'overlay italiano, ma l'overlay traduce solo `school` tra i campi brevi. `components`, `casting_time`, `range`, `target_area_effect`, `duration`, `saving_throw` e `spell_resistance` sono tradotti in 0 voci.
- Valori «None» dopo l'overlay: `saving_throw` 1.008, `spell_resistance` 139, `casting_time` 88, `duration` 80, `range` 74, `components` 73, `target_area_effect` 60. In tutto 1.025 incantesimi.
- Incantesimi senza nessun campo base: 146.

## Dove sta

- Dati: i campi brevi in `data/spells.json` e `data/monsters.json`; gli overlay in `data/i18n/it/` non li contengono.
- `frontend/app.js`: `renderSpell` e `renderMonster` mostrano i valori così come sono.

## Proposta

1. **Traduzione dei campi brevi con un glossario**, non frase per frase:
   - i valori si ripetono moltissimo («Reflex half», «1 standard action», «Instantaneous», «Yes», «None»…);
   - una tabella `data/glossary_fields.csv` (EN → IT, con la terminologia del glossario ufficiale `data/glossary_official.csv`) copre la gran parte;
   - le misure in piedi si convertono con la regola dell'SRD italiano (5 ft = 1,5 m), come già fa la traduzione automatica.
2. I valori tradotti vanno nell'overlay con la provenienza (`text_origin`), secondo le regole della #32.
3. Per i 146 incantesimi senza campi, recuperare i valori dalla fonte (dndtools o manuale) o segnarli come mancanti nello stato traduzioni.
4. Finché un valore resta in inglese, l'app lo può segnare con `lang="en"`. Il restyling lo fa già per le descrizioni.

## Quando è risolta

- La carta italiana di *Palla di Fuoco* mostra «Lungo (120 m + 12 m/livello)», «1 azione standard», «Riflessi dimezza», «Sì».
- «None» diventa «Nessuno».
- Il conteggio dei campi brevi tradotti negli incantesimi passa da 0 ad almeno il 90%.
- *Cura Ferite Minori* ha componenti, tempo di lancio, raggio, durata e tiro salvezza.

Collegata alla #32 (traduzione e provenienza).
