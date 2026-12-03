App: rimandi cliccabili tra incantesimi («funziona come cura ferite leggere»)

## Problema

Le descrizioni citano spesso altri incantesimi in corsivo, per esempio «come *cura ferite leggere*» o «vedi *dissolvi magie*». Per leggere l'incantesimo citato bisogna:
1. tornare alla lista;
2. cancellare la ricerca;
3. scrivere il nome;
4. aprirlo;
5. poi ritrovare il primo.

Al tavolo è un percorso troppo lungo.

## Numeri misurati (2026-12-03)

- 397 incantesimi hanno almeno un nome in corsivo nella descrizione.
- I corsivi brevi (3-40 caratteri) sono 990 in tutto; 611 corrispondono esattamente al nome di un incantesimo, in italiano dove c'è l'overlay.

## Dove sta

- `frontend/app.js`: `renderDesc` mostra `desc_html` così com'è; nessun collegamento.
- Dati: i nomi sono in `<i>…</i>` dentro `desc_html`. Funziona solo il confronto con il nome nella lingua mostrata.

## Proposta

1. Dopo aver mostrato la carta, trasformare in link i corsivi che corrispondono esattamente al nome di un incantesimo, nella lingua corrente, senza distinguere maiuscole e minuscole. Il controllo va fatto sul nome, mai sul testo libero.
2. Il link apre la voce nel dettaglio. Con i link diretti (bozza 03) ha anche un indirizzo, quindi «Indietro» riporta all'incantesimo di prima.
3. Facoltativo: lo stesso per talenti e condizioni (sezione Regole).

## Quando è risolta

- In *Cura Ferite Minori* il nome *cura ferite leggere* è un link e apre la sua carta.
- Indietro riporta a *Cura Ferite Minori*.
- I corsivi che non sono nomi di incantesimi restano testo normale. Un test con dati di prova verifica che solo i nomi esatti diventino link.
- I test esistenti sul pannello di dettaglio (`tests/test_data_schema.py`) restano verdi.
