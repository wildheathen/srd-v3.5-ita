# Pagine degli incantesimi dai manuali letti

Generato da `scripts/build_pagine_incantesimi.py` (rilancio: `python scripts/build_pagine_incantesimi.py`; `--check` conta senza scrivere). Si rilancia dopo ogni nuovo import di pagine in `data/text-en/` o `data/ocr/` e dopo `scripts/fix_books.py`.

Come funziona: per ogni incantesimo si cerca il blocco di definizione (titolo + scuola + `Level:`/`Livello:`, la stessa logica di `scripts/build_glossary_manuali.py`) nel testo del suo manuale; la pagina è quella del titolo. Inglese: libro `book_id`, titolo uguale al nome. Italiano: uno dei libri della voce (`book_id_it`, `book_id`, `source`, libro della citazione), titolo uguale al nome italiano dell'overlay o a quello stampato secondo i glossari. Scuola uguale, una pagina sola, un blocco per voce. Il numero stampato si usa solo se ha lo stesso scarto dall'indice del PDF del resto del libro; altrimenti si scrive solo `page_pdf_en`/`page_pdf_it` (indice da 0 del file `pNNN.json`), e l'app mostra "p. N del PDF" con N = indice + 1.

## Numeri per manuale

I numeri *prima*, *aggiunte*, *confermate*, *sostituite* sono quelli dell'ultimo giro: al primo giro (2026-12-07) i numeri prima/dopo sono nel `CHANGELOG.md`; ai giri successivi, se non arrivano pagine nuove, tutto risulta già confermato. *Provate dal testo dopo* = voci con `page_pdf_*`, cioè con la pagina presa dal blocco di definizione nel manuale letto (le altre pagine vengono da `fix_books.py` per l'inglese e da 5clone.com per l'italiano).

Inglese: voci con `book_id` del manuale. *prima/dopo* = voci con `page_printed_en`; *trovate* = blocco trovato nel testo; *aggiunte* = pagina nuova; *confermate* = uguale a quella che c'era; *solo PDF* = trovata ma senza numero stampato; *conflitti* = pagina diversa da quella che c'era (lasciata). ToB: le manovre del Tome of Battle non hanno la scuola, il blocco non si riconosce (la pagina c'è già, da `fix_books.py`).

| Manuale | Voci | Pag. EN prima | Trovate EN | Aggiunte | Confermate | Solo PDF | Conflitti | Dubbi | Non trovate | Pag. EN dopo | Provate dal testo dopo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BE | 113 | 112 | 112 | 1 | 111 | 0 | 0 | 0 | 1 | 113 | 112 |
| CAd | 50 | 50 | 49 | 0 | 49 | 0 | 0 | 0 | 1 | 50 | 49 |
| CAr | 123 | 120 | 120 | 2 | 118 | 0 | 0 | 0 | 3 | 122 | 120 |
| CC | 52 | 50 | 52 | 2 | 50 | 0 | 0 | 0 | 0 | 52 | 52 |
| CD | 106 | 0 | 106 | 106 | 0 | 0 | 0 | 0 | 0 | 106 | 106 |
| CM | 131 | 128 | 128 | 0 | 128 | 0 | 0 | 0 | 3 | 128 | 128 |
| CP | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CS | 28 | 2 | 28 | 26 | 2 | 0 | 0 | 0 | 0 | 28 | 28 |
| CW | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| DD | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| DM | 42 | 2 | 41 | 39 | 1 | 0 | 1 | 0 | 1 | 41 | 40 |
| DMG | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| Dr | 3 | 3 | 3 | 0 | 3 | 0 | 0 | 0 | 0 | 3 | 3 |
| EA | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| EL | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| FF | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Fr | 96 | 1 | 95 | 94 | 1 | 0 | 0 | 0 | 1 | 95 | 95 |
| HB | 22 | 0 | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 22 | 22 |
| MH | 25 | 23 | 24 | 1 | 23 | 0 | 0 | 0 | 1 | 24 | 24 |
| MIC | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Mag | 38 | 0 | 36 | 34 | 0 | 2 | 0 | 0 | 2 | 34 | 36 |
| MoI | 37 | 37 | 37 | 0 | 37 | 0 | 0 | 0 | 0 | 37 | 37 |
| PH | 605 | 605 | 603 | 0 | 602 | 0 | 1 | 0 | 2 | 605 | 602 |
| PH2 | 122 | 3 | 122 | 114 | 3 | 5 | 0 | 0 | 0 | 117 | 122 |
| PsiHB | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| SS | 10 | 8 | 7 | 0 | 7 | 0 | 0 | 0 | 3 | 8 | 7 |
| ShS | 30 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0 | 30 | 30 |
| SpC | 752 | 751 | 730 | 0 | 730 | 0 | 0 | 1 | 21 | 751 | 730 |
| ToB | 203 | 203 | 0 | 0 | 0 | 0 | 0 | 0 | 203 | 203 | 0 |
| UA | 2 | 2 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 2 | 2 |
| **Totale** | 2594 | 2131 | 2349 | 443 | 1897 | 7 | 2 | 1 | 244 | 2574 | 2347 |

Italiano: voci il cui libro (vedi sopra) ha l'OCR italiano. *prima/dopo* = voci con `page_printed_it` di quel libro; *sostituite* = la pagina di prima (5clone.com) era diversa, dello stesso libro o di un libro letto dove il titolo non c'è: vince quella trovata; *altro manuale* = la pagina di prima è di un manuale italiano non letto (può essere una ristampa): resta; *solo PDF* = trovata, ma la pagina non ha il numero stampato leggibile; *non confrontabili* = come *solo PDF*, ma la voce aveva già un numero (resta).

| Manuale | Voci | Pag. IT prima | Trovate IT | Aggiunte | Confermate | Sostituite | Altro manuale | Solo PDF | Non confrontabili | Dubbi | Non trovate | Pag. IT dopo | Provate dal testo dopo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BE | 119 | 113 | 109 | 0 | 0 | 0 | 0 | 5 | 104 | 1 | 9 | 113 | 5 |
| CAd | 67 | 65 | 65 | 2 | 63 | 0 | 0 | 0 | 0 | 2 | 0 | 67 | 65 |
| CAr | 145 | 139 | 142 | 3 | 129 | 3 | 1 | 0 | 6 | 0 | 3 | 142 | 135 |
| CD | 110 | 100 | 106 | 4 | 95 | 0 | 5 | 0 | 2 | 0 | 4 | 104 | 99 |
| CW | 7 | 0 | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 6 | 6 |
| PH | 605 | 561 | 597 | 39 | 550 | 8 | 0 | 0 | 0 | 1 | 7 | 602 | 597 |
| **Totale** | 1053 | 978 | 1025 | 54 | 837 | 11 | 6 | 5 | 112 | 4 | 24 | 1034 | 907 |

## Conflitti lasciati (8)

La pagina presente non torna con quella del blocco di definizione trovato nel testo, e resta. Inglese: la pagina viene da `scripts/fix_books.py` (titolo e testo sulla pagina; a volte è la pagina dopo il titolo). Italiano: la pagina è di un altro manuale italiano, non letto (può essere una ristampa vera).

| Voce | Slug | Lingua | Presente | Trovata nel testo |
|---|---|---|---|---|
| Detect Dragonblood | `detect-dragonblood` | EN | DM p. 66 | DM p. 65 |
| Detect Evil | `detect-evil` | EN | PH p. 219 | PH p. 218 |
| Dominazione Vera | `true-domination` | IT | Dr pag. 111 | CD pag. 161 |
| Fulmine di Gloria | `bolt-of-glory` | IT | Dr pag. 112 | CD pag. 164 |
| Servitore Mostruoso | `monstrous-thrall` | IT | Dr pag. 114 | CD pag. 179 |
| Soffio del Drago | `dragon-breath` | IT | Dr pag. 114 | CD pag. 180 |
| Forma del Fantasma | `ghostform` | IT | LM pag. 65 | CAr pag. 106 |
| Preavviso di Pericolo | `omen-of-peril` | IT | RD pag. 166 | CD pag. 174 |

## Pagine italiane sostituite (11)

La pagina di prima (5clone.com, non verificata) era diversa da quella trovata nell'OCR: vince quella trovata. Elenco cumulativo di tutti i giri in `docs/pagine-incantesimi-sostituite.csv` (i dati non hanno più il valore di prima).

| Voce | Slug | Prima | Trovata nel testo |
|---|---|---|---|
| Evoca Sciame | `summon-swarm` | CAr pag. 134 | PH pag. 233 |
| Muro di Mestizia | `wall-of-gloom` | CAr pag. 135 | CAr pag. 114 |
| Oscurità | `darkness` | CAr pag. 135 | PH pag. 265 |
| Stretta di Terra | `earthen-grasp` | CAr pag. 136 | CAr pag. 126 |
| Tramutare Roccia in Lava | `transmute-rock-to-lava` | CAr pag. 128 | CAr pag. 129 |
| Benedire un'Arma | `bless-weapon` | PH pag. 207 | PH pag. 208 |
| Esplosione Solare | `sunburst` | PH pag. 228 | PH pag. 229 |
| Fatale | `weird` | PH pag. 235 | PH pag. 234 |
| Muro di Vento | `wind-wall` | PH pag. 264 | PH pag. 262 |
| Serratura Dimensionale | `dimensional-lock` | PH pag. 390 | PH pag. 290 |
| Velocità | `haste` | PH pag. 307 | PH pag. 306 |

## Non confrontabili (112)

Trovate nel testo ma su una pagina senza numero stampato, mentre la voce ha già un numero (per l'italiano da 5clone.com): si lascia com'è e non si scrive `page_pdf_*`. *Scarto tipico* dice se la pagina presente ha, rispetto all'indice del PDF trovato, lo stesso scarto delle pagine del libro con il numero letto: è un indizio, non una prova.

| Voce | Slug | Lingua | Pagina presente | Trovata | Scarto tipico |
|---|---|---|---|---|---|
| Giusta Punizione | `righteous-smite` | IT | BE pag. 100 | BE pdf 99 | sì |
| Giusto Sguardo | `righteous-glare` | IT | BE pag. 100 | BE pdf 99 | sì |
| Gloria Accecante | `blinding-glory` | IT | BE pag. 100 | BE pdf 99 | sì |
| Gloria del Martire | `glory-of-the-martyr` | IT | BE pag. 100 | BE pdf 99 | sì |
| Guardiano Sacro | `sacred-guardian` | IT | BE pag. 100 | BE pdf 99 | sì |
| Guarigione Energetica | `energetic-healing` | IT | BE pag. 101 | BE pdf 100 | sì |
| Incanalare Celestiale | `channel-celestial` | IT | BE pag. 101 | BE pdf 100 | sì |
| Incanalare Celestiale Superiore | `channel-greater-celestial` | IT | BE pag. 101 | BE pdf 100 | sì |
| Inquisizione | `inquisition` | IT | BE pag. 101 | BE pdf 100 | sì |
| Ispirazione Divina | `divine-inspiration` | IT | BE pag. 101 | BE pdf 100 | sì |
| Lancia di Valarian | `spear-of-valarian` | IT | BE pag. 102 | BE pdf 101 | sì |
| Legame Mentale | `mind-bond` | IT | BE pag. 102 | BE pdf 101 | sì |
| Lenire Dolore | `ease-pain` | IT | BE pag. 102 | BE pdf 101 | sì |
| Luce della Lanterna | `lantern-light` | IT | BE pag. 102 | BE pdf 101 | sì |
| Luminosità Celestiale | `celestial-brilliance` | IT | BE pag. 102 | BE pdf 101 | sì |
| Malvagi Infermi | `sicken-evil` | IT | BE pag. 102 | BE pdf 101 | sì |
| Manto Solare | `sunmantle` | IT | BE pag. 102 | BE pdf 101 | sì |
| Mantello Stellare | `starmantle` | IT | BE pag. 103 | BE pdf 102 | sì |
| Martello della Giustizia | `hammer-of-righteousness` | IT | BE pag. 103 | BE pdf 102 | sì |
| Momento di Purezza | `moment-of-clarity` | IT | BE pag. 103 | BE pdf 102 | sì |
| Nebbia Radiosa | `radiant-fog` | IT | BE pag. 103 | BE pdf 102 | sì |
| Nube del Drago | `dragon-cloud` | IT | BE pag. 103 | BE pdf 102 | sì |
| Occhi dell'Avoral | `eyes-of-the-avoral` | IT | BE pag. 104 | BE pdf 103 | sì |
| Pagliuzze Dolorose | `dolorous-motes` | IT | BE pag. 104 | BE pdf 103 | sì |
| Pioggia di Brace | `rain-of-embers` | IT | BE pag. 104 | BE pdf 103 | sì |
| Pioggia di Rose | `rain-of-roses` | IT | BE pag. 104 | BE pdf 103 | sì |
| Pioggia di Tulipani Neri | `rain-of-black-tulips` | IT | BE pag. 104 | BE pdf 103 | sì |
| Punire gli Eretici | `smite-heretic` | IT | BE pag. 105 | BE pdf 104 | sì |
| Raggio di Speranza | `ray-of-hope` | IT | BE pag. 105 | BE pdf 104 | sì |
| Ragnatela Danzante | `dancing-web` | IT | BE pag. 105 | BE pdf 104 | sì |
| Richiamare Cavalcatura | `call-mount` | IT | BE pag. 105 | BE pdf 104 | sì |
| Richiamare Servitori Fedeli | `call-faithful-servants` | IT | BE pag. 105 | BE pdf 104 | sì |
| Riflessi del Peccato | `wages-of-sin` | IT | BE pag. 106 | BE pdf 105 | sì |
| Rifugio Sacro | `sacred-haven` | IT | BE pag. 106 | BE pdf 105 | sì |
| Rimuovi Affaticamento | `remove-fatigue` | IT | BE pag. 106 | BE pdf 105 | sì |
| Rimuovi Dipendenza | `remove-addiction` | IT | BE pag. 106 | BE pdf 105 | sì |
| Rimuovi Nausea | `remove-nausea` | IT | BE pag. 106 | BE pdf 105 | sì |
| Rinfrescare | `refreshment` | IT | BE pag. 106 | BE pdf 105 | sì |
| Ripristinare il Tesoro dell'Anima | `restore-soul-s-treasure` | IT | BE pag. 106 | BE pdf 105 | sì |
| Risata di Chaav | `chaav-s-laugh` | IT | BE pag. 106 | BE pdf 105 | sì |
| Risolutezza di Phirean | `phieran-s-resolve` | IT | BE pag. 107 | BE pdf 106 | sì |
| Santificare i Perversi | `sanctify-the-wicked` | IT | BE pag. 107 | BE pdf 106 | sì |
| Sarcofago d'Ambra | `amber-sarcophagus` | IT | BE pag. 108 | BE pdf 107 | sì |
| Scudo Radioso | `radiant-shield` | IT | BE pag. 108 | BE pdf 107 | sì |
| Scudo degli Arconti | `shield-of-the-archons` | IT | BE pag. 108 | BE pdf 107 | sì |
| Sentiero degli Eroi | `path-of-the-exalted` | IT | BE pag. 108 | BE pdf 107 | sì |
| Sollievo | `elation` | IT | BE pag. 108 | BE pdf 107 | sì |
| Sostentare | `sustain` | IT | BE pag. 108 | BE pdf 107 | sì |
| Spada della Coscienza | `sword-of-conscience` | IT | BE pag. 109 | BE pdf 108 | sì |
| Spostamento Rapido | `quickshift` | IT | BE pag. 109 | BE pdf 108 | sì |
| Spruzzo di Diamante | `diamond-spray` | IT | BE pag. 109 | BE pdf 108 | sì |
| Stelle di Arvandor | `stars-of-arvandor` | IT | BE pag. 109 | BE pdf 108 | sì |
| Stufato di Estanna | `estanna-s-stew` | IT | BE pag. 110 | BE pdf 109 | sì |
| Tempesta di Fulmini Celesti | `heavenly-lightning-storm` | IT | BE pag. 110 | BE pdf 109 | sì |
| Tempesta di Schegge | `storm-of-shards` | IT | BE pag. 110 | BE pdf 109 | sì |
| Tocco Adamantino | `touch-of-adamantine` | IT | BE pag. 111 | BE pdf 110 | sì |
| Tocco di Guarigione | `healing-touch` | IT | BE pag. 111 | BE pdf 110 | sì |
| Tomba di Luce | `tomb-of-light` | IT | BE pag. 111 | BE pdf 110 | sì |
| Tromba del Paradiso | `heaven-s-trumpet` | IT | BE pag. 111 | BE pdf 110 | sì |
| Urlo di Ysgard | `cry-of-ysgard` | IT | BE pag. 111 | BE pdf 110 | sì |
| Veste Eroica | `exalted-raiment` | IT | BE pag. 112 | BE pdf 111 | sì |
| Veste Gloriosa | `glorious-raiment` | IT | BE pag. 112 | BE pdf 111 | sì |
| Vista Benedetta | `blessed-sight` | IT | BE pag. 112 | BE pdf 111 | sì |
| Afflizione | `affliction` | IT | BE pag. 90 | BE pdf 89 | sì |
| Arma Argentea | `silvered-weapon` | IT | BE pag. 90 | BE pdf 89 | sì |
| Arma Svanente | `vanishing-weapon` | IT | BE pag. 90 | BE pdf 89 | sì |
| Armatura Luminosa | `luminous-armor` | IT | BE pag. 91 | BE pdf 90 | sì |
| Armatura Luminosa Superiore | `luminous-armor-greater` | IT | BE pag. 91 | BE pdf 90 | sì |
| Artigli Argentei | `silvered-claws` | IT | BE pag. 91 | BE pdf 90 | sì |
| Aspetto Celestiale | `celestial-aspect` | IT | BE pag. 91 | BE pdf 90 | sì |
| Aspetto della Divinità | `aspect-of-the-deity` | IT | BE pag. 92 | BE pdf 91 | sì |
| Aspetto della Divinità Inferiore | `aspect-of-the-deity-lesser` | IT | BE pag. 92 | BE pdf 91 | sì |
| Aspetto della Divinità Superiore | `aspect-of-the-deity-greater` | IT | BE pag. 92 | BE pdf 91 | sì |
| Assecondare il Vento | `second-wind` | IT | BE pag. 92 | BE pdf 91 | sì |
| Aureola di Vendetta | `vengeance-halo` | IT | BE pag. 92 | BE pdf 91 | sì |
| Bastione del Bene | `bastion-of-good` | IT | BE pag. 93 | BE pdf 92 | sì |
| Bellezza Accecante | `blinding-beauty` | IT | BE pag. 93 | BE pdf 92 | sì |
| Bellezza Ultraterrena | `unearthly-beauty` | IT | BE pag. 93 | BE pdf 92 | sì |
| Blocco Telepatico | `telepathy-block` | IT | BE pag. 93 | BE pdf 92 | sì |
| Cadavere Sicuro | `secure-corpse` | IT | BE pag. 93 | BE pdf 92 | sì |
| Catene Stritolanti | `constricting-chains` | IT | BE pag. 94 | BE pdf 93 | sì |
| Cavalcatura Alata | `winged-mount` | IT | BE pag. 94 | BE pdf 93 | sì |
| Conforto del Cuore | `heart-s-ease` | IT | BE pag. 94 | BE pdf 93 | sì |
| Convertire Bacchetta | `convert-wand` | IT | BE pag. 94 | BE pdf 93 | sì |
| Corona di Fiamma | `crown-of-flame` | IT | BE pag. 94 | BE pdf 93 | sì |
| Corona di Lucentezza | `crown-of-brilliance` | IT | BE pag. 95 | BE pdf 94 | sì |
| Cortina di Luce | `curtain-of-light` | IT | BE pag. 95 | BE pdf 94 | sì |
| Creatura Assiomatica | `axiomatic-creature` | IT | BE pag. 95 | BE pdf 94 | sì |
| Destriero Valoroso | `valiant-steed` | IT | BE pag. 95 | BE pdf 94 | sì |
| Emanazione Luminosa | `brilliant-emanation` | IT | BE pag. 96 | BE pdf 95 | sì |
| Energizzare Pozione | `energize-potion` | IT | BE pag. 96 | BE pdf 95 | sì |
| Esplosione Radiosa di Ayailla | `ayailla-s-radiant-burst` | IT | BE pag. 96 | BE pdf 95 | sì |
| Esplosione di Smeraldo | `emerald-burst` | IT | BE pag. 96 | BE pdf 95 | sì |
| Estasi Empirea | `empyreal-ecstasy` | IT | BE pag. 96 | BE pdf 95 | sì |
| Euforia Sublime | `sublime-revelry` | IT | BE pag. 96 | BE pdf 95 | sì |
| Fine delle Sofferenze | `end-to-strife` | IT | BE pag. 97 | BE pdf 96 | sì |
| Fortuna del Crepuscolo | `twilight-luck` | IT | BE pag. 97 | BE pdf 96 | sì |
| Fulmine Celeste | `heavenly-lightning` | IT | BE pag. 97 | BE pdf 96 | sì |
| Fuoco della Fenice | `phoenix-fire` | IT | BE pag. 98 | BE pdf 97 | sì |
| Furia Eroica | `exalted-fury` | IT | BE pag. 98 | BE pdf 97 | sì |
| Gemme dell'Interdizione | `warding-gems` | IT | BE pag. 98 | BE pdf 97 | sì |
| Giogo della Pietà | `yoke-of-mercy` | IT | BE pag. 99 | BE pdf 98 | sì |
| Gioia Distillata | `distilled-joy` | IT | BE pag. 99 | BE pdf 98 | sì |
| Giudizio Finale | `last-judgment` | IT | BE pag. 99 | BE pdf 98 | sì |
| Interdizione al Duello | `duelward` | IT | CAr pag. 103 | CAr pdf 112 | no (-9, tipico -1) |
| Discernere Mutaforma | `discern-shapechanger` | IT | CAr pag. 104 | CAr pdf 105 | sì |
| Dissoluzione Privante | `reaving-dispel` | IT | CAr pag. 104 | CAr pdf 105 | sì |
| Immobilizzare | `transfix` | IT | CAr pag. 111 | CAr pdf 112 | sì |
| Infondere Capacità Magiche in un Famiglio | `imbue-familiar-with-spell-ability` | IT | CAr pag. 111 | CAr pdf 112 | sì |
| Cometa Cadente | `cometfall` | IT | CD pag. 157 | CD pdf 156 | sì |
| Corona di Gloria | `crown-of-glory` | IT | Dr pag. 111 | CD pdf 156 |  |
| Immunità Energetica | `energy-immunity` | IT | Dr pag. 112 | CAr pdf 112 |  |

## Dubbi, non scritti (5)

| Slug | Lingua | Manuale | Motivo |
|---|---|---|---|
| `murderous-mist` | EN | SpC | scuola diversa: CON nel manuale, EVO nei dati |
| `divine-sacrifice` | IT | BE | scuola diversa: NEC nel manuale, EVO nei dati |
| `arrow-storm` | IT | CAd | stesso blocco (pdf 156) per più voci: arrow-storm, blade-storm |
| `blade-storm` | IT | CAd | stesso blocco (pdf 156) per più voci: arrow-storm, blade-storm |
| `transport-via-plants` | IT | PH | scuola diversa: TRS nel manuale, CON nei dati |

## Numeri stampati scartati (71)

Pagine con un numero stampato che non ha lo scarto del resto del libro (lettura sbagliata del piè di pagina, copertine, indici): per queste si usa solo l'indice del PDF.

- BE (EN): pdf 193 = 1, pdf 194 = 2, pdf 195 = 3, pdf 196 = 4, pdf 197 = 5
- BE (IT): pdf 39 = 46, pdf 46 = 172, pdf 52 = 13, pdf 68 = 39, pdf 178 = 75
- CAd (EN): pdf 205 = 1
- CAr (EN): pdf 205 = 1
- CAr (IT): pdf 13 = 2, pdf 105 = 4, pdf 136 = 13, pdf 153 = 52, pdf 167 = 66, pdf 171 = 70, pdf 179 = 78, pdf 185 = 84, pdf 189 = 88
- CD (EN): pdf 195 = 2, pdf 196 = 3, pdf 197 = 4, pdf 198 = 5, pdf 199 = 6, pdf 200 = 7, pdf 201 = 8, pdf 202 = 9, pdf 203 = 10
- CD (IT): pdf 36 = 35
- DD (EN): pdf 197 = 501, pdf 225 = 1, pdf 226 = 2, pdf 227 = 3, pdf 228 = 4, pdf 229 = 5, pdf 230 = 6, pdf 231 = 7, pdf 232 = 8, pdf 233 = 9, pdf 234 = 10, pdf 236 = 12
- EL (EN): pdf 37 = 11, pdf 192 = 2
- Fr (EN): pdf 231 = 2, pdf 232 = 3, pdf 233 = 4, pdf 234 = 5, pdf 235 = 6, pdf 236 = 7
- Mag (EN): pdf 144 = 145, pdf 145 = 144
- MoI (EN): pdf 219 = 6, pdf 221 = 1, pdf 222 = 2, pdf 223 = 3, pdf 224 = 4, pdf 225 = 5
- PsiHB (EN): pdf 157 = 1, pdf 158 = 2, pdf 159 = 3, pdf 160 = 4, pdf 161 = 5, pdf 162 = 6, pdf 163 = 7, pdf 164 = 8, pdf 165 = 9, pdf 166 = 10
- UA (EN): pdf 221 = 223, pdf 222 = 224

## Manuale italiano dell'overlay non coerente con la voce (697)

Voci che l'overlay italiano (Crowdin) attribuisce a un manuale italiano letto, ma che non vengono da quel libro (né `book_id`, né `source`, né `book_id_it`) e il cui titolo lì non c'è. È l'errore noto della memoria di traduzione di Crowdin ("Oriental Adventures" diventato "Perfetto Arcanista", vedi `docs/crowdin-da-correggere.csv`): l'app le mostra con quel manuale e senza pagina. Non corrette qui.

- overlay BE, voce di DF (citazione inglese *Defenders of the Faith: A Guidebook to Clerics and Paladins*): 13
- overlay CAd, voce di SaS (citazione inglese *Song and Silence: A Guidebook to Bards and Rogues*): 14
- overlay CAd, voce di SpC (citazione inglese *Spell Compendium*): 556
- overlay CAr, voce di OA (citazione inglese *Oriental Adventures*): 43
- overlay CAr, voce di TB (citazione inglese *Tome and Blood: A Guidebook to Wizards and Sorcerers*): 19
- overlay CD, voce di SpC (citazione inglese *Spell Compendium*): 1
- overlay CD, voce di Und (citazione inglese *Underdark*): 13
- overlay PH, voce di Mag (citazione inglese *Magic of Faerun*): 38

## Non trovate

Il manuale è letto ma il blocco di definizione con quel titolo non c'è (titolo letto male dall'OCR, titolo diverso nel manuale, blocco spezzato tra due pagine, voce di un'altra stampa).

- **BE EN** (1): Inspired Aim
- **CAd EN** (1): Harmonic Chorus
- **CAr EN** (3): Acid Orb, Lesser, Ring of Blades, Sign of Sealing, Greater
- **CM EN** (3): Karmic Backlash, Lightning Leap, Otiluke's Supressing Field
- **DM EN** (1): Firestride Exhalation
- **DMG EN** (1): Corrupt Weapon
- **Fr EN** (1): Icicle
- **MH EN** (1): Fire Shield, Mass
- **Mag EN** (2): Alamanther's Return, Tirumael's Energy Spheres
- **PH EN** (2): Heroism, Greater, Symbol of Stunning
- **PsiHB EN** (1): Resist Elements
- **SS EN** (3): Improved Blindsight, Improved Enlarge, Improved Reduce
- **SpC EN** (21): Blade of Pain and Fear, Burning Blood, Climb Walls, Dream Casting, Earth Reaver, Expose the Dead, Fangs of the Vampire King, Force Ladder, Force Missile, Icelance, Inky Cloud, Iron Bones, Otiluke's Dispelling Screen, Planar Bubble, Planar Tolerance, Solipism, Summon Undead IV, Transfix, Veil of Shadow, Vile Death, Xorn Movement
- **ToB EN** (203): Absolute Steel, Action Before Thought, Adamantine Bones, Adamantine Hurricane, Ancient Mountain Hammer, Assassin's Stance, Aura of Chaos, Aura of Perfect Order, Aura of Triumph, Aura of Tyranny, Avalanche of Blades, Baffling Defense, Balance on the Sky, Ballista Throw, Battle Leader's Charge, Blistering Flourish, Blood in the Water, Bloodletting Strike, Bolstering Voice, Bonecrusher, Bonesplitting Strike, Boulder Roll, Bounding Assault, Burning Blade, Burning Brand, Castigating Strike, Charging Minotaur, Child of Shadow, Clarion Call, Claw at the Moon, Clever Positioning, Clinging Shadow Strike, Cloak of Deception, Colossus Strike, Comet Throw, Counter Charge, Covering Strike, Crusader's Strike, Crushing Vise, Crushing Weight of the Mountain, Dance of the Spider, Dancing Blade Form, Dancing Mongoose, Daunting Strike, Dazing Strike, Death Mark, Death from Above, Death in the Dark, Defensive Rebuke, Desert Tempest, Devastating Throw, Diamond Defense, Diamond Nightmare Blade, Disarming Strike, Disrupting Blow, Distracting Ember, Divine Surge, Divine Surge, Greater, Doom Charge, Douse the Flames, Dragon's Flame, Drain Vitality, Earthstrike Quake, Elder Mountain Hammer, Emerald Razor, Enervating Shadow Strike, Entangling Blade, Exorcism of Steel, Fan the Flames, Feigned Opening, Feral Death Blow, Finishing Move, Fire Riposte, Firesnake, Five-Shadow Creeping Ice Enervating Strike, Flame's Blessing, Flanking Maneuver, Flashing Sun, Flesh Ripper, Foehammer, Fool's Strike, Fountain of Blood, Ghost Blade, Ghostly Defense, Giant Killing Style, Giant's Stance, Girallon Windmill Flesh Rip, Hamstring Attack, Hand of Death, Hatchling's Flame, Hearing the Air, Holocaust Cloak, Hunter's Sense, Hydra Slaying Strike, Immortal Fortitude, Inferno Blade, Inferno Blast, Insightful Strike, Insightful Strike, Greater, Iron Guard's Glare, Iron Heart Endurance, Iron Heart Focus, Iron Heart Surge, Irresistible Mountain Strike, Island of Blades, Law Bearer, Leading the Attack, Leading the Charge, Leaping Dragon Stance, Leaping Flame, Lightning Recovery, Lightning Throw, Lingering Inferno, Manticore Parry, Martial Spirit, Mighty Throw, Mind Over Body, Mind Strike, Mirrored Pursuit, Mithral Tornado, Moment of Alacrity, Moment of Perfect Mind, Mountain Avalanche, Mountain Hammer, Mountain Tombstone Strike, Obscuring Shadow Veil, One with Shadow, Order Forged from Chaos, Overwhelming Mountain Strike, Pearl of Black Doubt, Pouncing Charge, Press the Advantage, Prey on the Weak, Punishing Stance, Quicksilver Motion, Rabid Bear Strike, Rabid Wolf Strike, Radiant Charge, Raging Mongoose, Rallying Strike, Rapid Counter, Revitalizing Strike, Ring of Fire, Rising Phoenix, Roots of the Mountain, Ruby Nightmare Blade, Salamander Charge, Sapphire Nightmare Blade, Scorpion Parry, Scything Blade, Searing Blade, Searing Charge, Shadow Blade Technique, Shadow Blink, Shadow Garrote, Shadow Jaunt, Shadow Noose, Shadow Stride, Shield Block, Shield Counter, Shifting Defense, Soaring Raptor Strike, Soaring Throw, Stalker in the Night, Stalking Shadow, Stance of Alacrity, Stance of Clarity, Steel Wind, Steely Strike, Step of the Dancing Moth, Step of the Wind, Stone Dragon's Fury, Stone Vise, Stonefoot Stance, Strength Draining Strike, Strike of Perfect Clarity, Strike of Righteous Vitality, Strike of the Broke Shield, Sudden Leap, Supreme Blade Parry, Swarm Tactics, Swarming Assault, Swooping Dragon Strike, Tactical Strike, Tactics of the Wolf, Thicket of Blades, Tide of Chaos, Time Stands Still, Tornado Throw, Vanguard Strike, Wall of Blades, War Leader's Charge, War Master's Charge, White Raven Hammer, White Raven Strike, White Raven Tactics, Wind Stride, Wolf Climbs the Mountain, Wolf Fang Strike, Wolf Pack Tactics, Wolverine Stance, Wyrm's Flame, Zephyr Dance
- **BE IT** (9): Blood of the Martyr (Sangue del Martire), Celestial Blood (Sangue Celestiale), Eladrin Form (Forma Eladrin), Faerinaal's Hymn (Inno di Faerinaal), Inspired Aim (Mira Ispirata), Lastai's Caress (Carezza di Lastai), Leonal's Roar (Ruggito del Leonal), Spread of Contentment (Propagazione di Cordialità), Status, Greater (Status, Greater)
- **CAr IT** (3): Acid Orb, Lesser (Acid Orb, Lesser), Fiery Eyes (Occhi Infuocati), Stony Grasp (Stretta di Pietra)
- **CD IT** (4): Beget Bogun (Creare Bogun), Body of the Sun (Corpo del Sole), Fires of Purity (Fiamme della Purezza), Obedient Avalanche (Valanga Obbediente)
- **CW IT** (1): Hound of Doom (Segugio Devastante)
- **PH IT** (7): Cause Fear (Incuti Paura), Chaos Hammer (Martello del Caos), Hideous Laughter (Risata Incantenibile di Tasha), Secret Chest (Scrigno Segreto di Leomund), Suggestion (Suggestione), Suggestion, Mass (Suggestione di Massa), Summon Monster III (Evoca Mostri III)
