# Stima della traduzione automatica

File generato da `scripts/mt_prepare.py` il 2026-12-07: non modificarlo a mano.

## In breve

- Voci da tradurre: **8.951**, di cui 8.863 con almeno un testo.
- Testo inglese: **19.067.168 caratteri**, divisi in 11.858 richieste.
- Token da produrre: **circa 6,7 milioni**.
- Tempo: **circa 6,3 ore** su A100 40 GB, cioè **circa 60 unità** di calcolo.

Il tempo è una stima, non una misura. Si basa sulla velocità della prova (298 token al secondo con 16 richieste in parallelo). Il lotto ne usa 32. Non sono contati i nomi (poche parole ciascuno), i secondi tentativi e l'avvio del modello (255 secondi nella prova). Il rapporto tra caratteri e token viene da 100 incantesimi: le tabelle possono costare di più.

## Per categoria

| Categoria | Voci | Nomi | Voci con testo | Caratteri | Richieste | Token (stima) | Manuale in OCR italiano |
|---|---|---|---|---|---|---|---|
| Incantesimi | 3.020 | 2.315 | 3.014 | 2.251.880 | 3.021 | 794.312 | 12 |
| Talenti | 2.861 | 2.199 | 2.860 | 2.038.594 | 2.868 | 719.079 | 276 |
| Abilità | 112 | 53 | 107 | 333.680 | 410 | 117.700 | 0 |
| Classi | 753 | 569 | 753 | 5.409.676 | 2.139 | 1.908.171 | 105 |
| Razze | 35 | 33 | 35 | 150.173 | 74 | 52.971 | 0 |
| Mostri | 2.146 | 1.943 | 2.083 | 8.004.672 | 3.105 | 2.823.511 | 0 |
| Equipaggiamento | 9 | 9 | 0 | 0 | 0 | 0 | 0 |
| Regole | 15 | 15 | 11 | 878.493 | 241 | 309.873 | 0 |
| **Totale** | **8.951** | **7.136** | **8.863** | **19.067.168** | **11.858** | **6.725.617** | **393** |

L'ultima colonna conta le voci di manuali che stiamo già leggendo in italiano con l'OCR (i "Perfetto..."). Per queste arriverà il testo ufficiale: si possono saltare con `--skip-books`.

## Cosa resta fuori, e perché

| Categoria | Testo ufficiale nell'SRD italiano | Testo misto | Revisionate da una persona | Slug doppi |
|---|---|---|---|---|
| Incantesimi | 1 | 0 | 0 | 0 |
| Talenti | 8 | 0 | 0 | 0 |
| Abilità | 0 | 0 | 0 | 0 |
| Classi | 0 | 0 | 0 | 0 |
| Razze | 0 | 0 | 0 | 0 |
| Mostri | 0 | 0 | 0 | 0 |
| Equipaggiamento | 0 | 0 | 0 | 0 |
| Regole | 8 | 0 | 0 | 0 |

- **Testo ufficiale:** l'overlay ha ancora l'inglese, ma l'SRD italiano ha il testo. Va copiato da lì, non tradotto.
- **Testo misto:** l'overlay è diverso dall'inglese ma in gran parte ancora inglese (spesso solo le etichette). In questa stima sono **incluse**.

## Unità di misura da verificare sul manuale

Solo i piedi vengono convertiti (1 piede = 0,3 m). Le altre unità restano come in inglese, con il nome italiano, e il campo riceve un avviso. Numero di campi che le contengono:

| Unità | Campi |
|---|---|
| libbra | 1.288 |
| pollice | 194 |
| miglio | 154 |
| piede cubo | 44 |
| grado Fahrenheit | 26 |
| iarda | 23 |
| oncia | 22 |
| gallone | 11 |
| piede quadrato | 10 |

### Che cosa fa l'SRD italiano

Confronto a mano tra incantesimi inglesi e SRD italiano. Sono **indizi, non regole fissate**: vanno confermati sul Manuale del Giocatore stampato.

| Unità | Esempi nell'SRD italiano | Regola che sembra usata |
|---|---|---|
| libbra | 5 -> 2,5 kg (*Consecrate*); 100 -> 50 kg (*Levitate*); 2.000 -> 1.000 kg (*Interposing Hand*) | 1 libbra = 0,5 kg |
| miglio | 1 -> 1,5 km (*Alarm*); 5 -> 7,5 km (*Helping Hand*); 500 -> 750 km (*Plane Shift*) | 1 miglio = 1,5 km |
| pollice | 1 -> 2,5 cm (*Message*, *Arcane Eye*); 3 -> 7,5 cm (*Repel Wood*) | 1 pollice = 2,5 cm |
| piede cubo | 1 -> 27 dm3 (*Stone Shape*); 10 -> 270 dm3 (*Fabricate*) | 1 piede cubo = 27 dm3 |
| piede quadrato | 5 -> 0,45 m2 (*Web*); 30 -> 2,7 m2 (*Arcane Lock*) | 1 piede quadrato = 0,09 m2 |
| gallone | 1 -> 3,7 litri, ma 8 -> 30 litri e 2 -> 9 litri | non coerente: decidere |
| iarda, oncia, gradi Fahrenheit | nessun esempio sufficiente | da cercare sul manuale |

Quando una regola è confermata si scrive il fattore in `scripts/colab/mt_units.py` e si rilancia `mt_apply.py`. Non serve ritradurre.

Termini passati al modello: 3.222.
