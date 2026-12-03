Filtri: classi doppie (Bard/Bardo), domini tra le classi, manuali senza nome, GS in ordine sbagliato

## Problema

I menu dei filtri sono costruiti leggendo i dati così come sono. Il risultato è disordinato e a volte sbagliato.

1. **Classi in due lingue.** Nel menu «Tutte le classi» degli incantesimi ci sono sia «Bard» sia «Bardo», «Cleric» e «Chierico», «Wizard» e «Mago». Chi sceglie «Chierico» perde in silenzio gli incantesimi dove la classe è scritta «Cleric». Esempio: *Dawn* ha livello `Druid 0, Ranger 1` e non compare filtrando per «Druido».
2. **Domini mescolati alle classi.** Nel menu delle classi finiscono domini italiani che il codice non riconosce, per esempio «Tentazione», «Destino», «Follia», «Celerità», «Tempo Atmosferico».
3. **Manuali senza nome.** Nel menu «Tutti i manuali», molte voci mostrano lo slug grezzo due volte, come `book-of-vile-darkness — book-of-vile-darkness`. Sul telefono la voce più lunga allargava la pagina fino a 861 px; il restyling ha limitato la larghezza del menu, ma i nomi restano sbagliati.
4. **Scuole miste.** Il menu delle scuole mescola nomi italiani, scuole composte in inglese e discipline del Tome of Battle.
5. **GS in ordine sbagliato.** Il codice ordina con `parseFloat`, quindi `1/6`, `1/2` e `1/10` valgono tutti 1, e «Varies» finisce mescolato.
6. **Tipi di mostro strani**, per esempio «Aasimar, 1st-Level Warrior» o «Baleen Whale» come tipo.

## Numeri misurati (2026-12-03, dati con l'overlay italiano)

- **Classi:**
  - 87 voci nel menu delle classi e 22 domini;
  - coppie in due lingue (numero di incantesimi per nome): Bard 224 / Bardo 316, Cleric 336 / Chierico 751, Druid 337 / Druido 465, Wizard 572 / Mago 1.306, Sorcerer 588 / Stregone 1.311, Paladin 82 / Paladino 128;
  - 932 incantesimi hanno ancora almeno una classe base scritta in inglese.
- **Manuali:** 77 nel menu, 60 senza voce in `data/sources.json`. Gli incantesimi con una fonte fuori catalogo sono 1.621: Tome of Battle 203, Complete Mage 131, Book of Vile Darkness 114… A queste si aggiungono 1.856 mostri con fonte `complete-reference.com`, che compare anche come etichetta del manuale nella riga.
- **Scuole:** 27 voci, tra cui `Abjuration/Evocation`, `Cuore di Ferro`, `Desert Wind`, `Invocazione Minima`.
- **GS:** 50 valori distinti, compreso «Varies».
- **Tipi di mostro:** 27, di cui 7 compaiono una volta sola.

## Dove sta

- `frontend/app.js`:
  - `populateSpellFilters` (classi, domini, manuali, scuole) e l'elenco `SPELL_DOMAINS`, che conosce solo i 22 domini standard;
  - `populateMonsterFilters`, che ordina i GS e ricava il tipo base;
  - la funzione di filtro in `renderResults`, che confronta `l.cls === filterCls` come stringa.
- Dati: il campo `level` degli incantesimi (classi in lingue diverse), `source` fuori da `data/sources.json`, `type` dei mostri.

## Proposta

1. **Chiave unica per classi e domini.** Tabella `data/class-names.json` (EN → IT, con il tipo: classe base, di prestigio, dominio). I menu mostrano il nome nella lingua scelta; il filtro confronta la chiave, così «Chierico» trova anche «Cleric».
2. **Menu raggruppati** con `optgroup`: classi base, classi di prestigio, domini, discipline.
3. **Catalogo dei manuali completo.** Aggiungere a `data/sources.json` i 60 manuali mancanti, con sigla e nome IT ufficiale dove esiste. complete-reference.com è un sito: va nella citazione in fondo alla carta, non al posto del manuale.
4. **GS ordinati come numeri**, con le frazioni prima di 1 e «Varies» in fondo.
5. **Tipo di mostro ricavato con una regola esplicita**, con un elenco delle eccezioni da correggere nei dati.

## Quando è risolta

- Nel menu delle classi c'è una voce per classe, nella lingua scelta.
- Filtrando «Druido» compare *Dawn*. Un test con dati di prova verifica che filtrare per classe italiana trovi anche i livelli scritti in inglese.
- Nessuna voce del menu manuali è uno slug.
- Il menu dei GS segue l'ordine 1/10, 1/8, 1/6, 1/4, 1/3, 1/2, 1, 2…, con «Varies» in fondo.

Collegata alla #32.
