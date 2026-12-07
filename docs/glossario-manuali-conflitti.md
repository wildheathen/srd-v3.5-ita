# Glossario dai manuali: confronto con il glossario ufficiale

File generato da `scripts/build_glossary_manuali.py`: non modificarlo a mano.

Le coppie EN->IT vengono dall'edizione inglese e da quella italiana dello stesso manuale (`data/text-en/` e `data/ocr/`), abbinate per contenuto; ogni riga di `data/glossary_manuali.csv` ha libro, pagine e prova. Il glossario usato dalla traduzione (`data/glossary_official.csv`) **non cambia** finché Davide non decide i conflitti qui sotto.

Pagine: numero stampato se il manuale lo mostra, altrimenti `pdf N` = file `pNNN.json`.

## In breve

| Misura | Valore |
|---|---|
| Coppie accettate | 1182 |
| Confermate dal glossario ufficiale | 1094 |
| Nuove (il termine inglese non c'è nel glossario) | 71 |
| In conflitto con il glossario ufficiale | 17 |
| Stesso termine inglese tradotto diversamente in due manuali | 0 |
| Scartate per probabile errore di OCR | 15 |

Confidenza: **alta** se l'impronta è simile almeno al 55% e staccata di almeno 0,20 dal secondo candidato; **media** le altre coppie accettate e tutti i privilegi di classe (abbinati per posizione).

Limiti: si abbina solo ciò che ha un blocco di definizione riconoscibile in entrambe le edizioni. I talenti con impronta povera ("+2 a due abilità") restano spesso fuori; oggetti magici, condizioni e termini di regola non sono ancora coperti. Gli errori di OCR che danno parole vere ("Più Veloce" per "Piè Veloce") non si riconoscono da soli: se il glossario ha un'altra forma finiscono tra i conflitti.

### Blocchi trovati e abbinati, per manuale

Coppie prima di togliere gli errori di OCR e i doppioni; per i privilegi: etichette EN, etichette IT, coppie.

| Manuale | Tipo | Blocchi EN | Blocchi IT | Coppie |
|---|---|---|---|---|
| Player's Handbook | incantesimo | 536 | 585 | 474 |
| Player's Handbook | talento | 106 | 110 | 60 |
| Player's Handbook | abilità | 41 | 41 | 39 |
| Player's Handbook | classe | 10 | 11 | 8 |
| Player's Handbook | privilegio | 53 | 53 | 10 |
| Complete Arcane | incantesimo | 137 | 148 | 116 |
| Complete Arcane | talento | 66 | 76 | 38 |
| Complete Arcane | abilità | 0 | 0 | 0 |
| Complete Arcane | classe | 18 | 22 | 7 |
| Complete Arcane | privilegio | 94 | 53 | 0 |
| Complete Adventurer | incantesimo | 65 | 70 | 59 |
| Complete Adventurer | talento | 65 | 65 | 31 |
| Complete Adventurer | abilità | 18 | 16 | 9 |
| Complete Adventurer | classe | 25 | 27 | 12 |
| Complete Adventurer | privilegio | 167 | 158 | 0 |
| Complete Divine | incantesimo | 128 | 125 | 110 |
| Complete Divine | talento | 52 | 53 | 23 |
| Complete Divine | abilità | 0 | 0 | 0 |
| Complete Divine | classe | 28 | 26 | 14 |
| Complete Divine | privilegio | 50 | 71 | 10 |
| Complete Warrior | incantesimo | 8 | 8 | 6 |
| Complete Warrior | talento | 93 | 93 | 33 |
| Complete Warrior | abilità | 0 | 1 | 0 |
| Complete Warrior | classe | 32 | 38 | 17 |
| Complete Warrior | privilegio | 80 | 96 | 9 |
| Book of Exalted Deeds | incantesimo | 107 | 109 | 93 |
| Book of Exalted Deeds | talento | 50 | 51 | 7 |
| Book of Exalted Deeds | abilità | 0 | 0 | 0 |
| Book of Exalted Deeds | classe | 22 | 22 | 12 |
| Book of Exalted Deeds | privilegio | 89 | 29 | 0 |

### Coppie per tipo

| Tipo | Coppie | Confermate | Nuove | Conflitti |
|---|---|---|---|---|
| incantesimo | 848 | 820 | 16 | 12 |
| talento | 188 | 181 | 4 | 3 |
| classe di prestigio | 57 | 33 | 22 | 2 |
| abilità | 42 | 42 | 0 | 0 |
| privilegio di classe | 29 | 5 | 24 | 0 |
| classe base | 13 | 8 | 5 | 0 |
| caratteristica | 5 | 5 | 0 | 0 |

## Conflitti con il glossario ufficiale

Il manuale stampa un nome diverso da quello del glossario usato oggi. Colonna **Origine**: da dove viene la forma del glossario (`crowdin` o `srd_it`). Davide sceglie riga per riga; finché non decide, la traduzione usa il glossario ufficiale.

Colonna **volte**: quante volte la forma del manuale e quella del glossario compaiono nel testo italiano dello stesso manuale.

| Inglese | Manuale | Glossario | Origine | volte | Tipo | Libro | Pagina EN | Pagina IT | Prova |
|---|---|---|---|---|---|---|---|---|---|
| Initiate of Pistis Sophia | **Iniziato di Pistis Sophia** | Iniziato di Pistis Sofia | crowdin | 17 / 0 | classe di prestigio | BE | 64 | pdf 62 | Dado Vita d8, punti abilità 4; impronta 0.44, distacco 0.20; nome italiano 17 volte nel manuale |
| Temple Raider of Olidammara | **Predatore di Templi di Olidammarà** | Predatore dei Templi di Olidammara | crowdin | 11 / 0 | classe di prestigio | CD | 67 | 52 | Dado Vita d6, punti abilità 4; impronta 0.46, distacco 0.23; nome italiano 11 volte nel manuale |
| Augment Familiar | **Aumentare famiglia** | Aumentare Famiglio | crowdin | 4 / 0 | incantesimo | CW | 116 | 116 | Sor/Wiz 2, Hexblade 1 = Lama iettatrice 1, Mag/Str 2; impronta 0.93, distacco 0.93; nome italiano 4 volte nel manuale |
| Blade Storm | **Tempesta di Lame** | Tempesta di Frecce | crowdin | 4 / 5 | incantesimo | CAd | 144 | 156 | Ranger 3 = Ranger 3; impronta 1.00, distacco 0.89; nome italiano 4 volte nel manuale |
| Blades of Fire | **Lame di Fuoco** | Lama di Fuoco | crowdin | 5 / 0 | incantesimo | CAr | 99 | 113 | Ranger 2, sorcerer/wizard 2, warmage 2 = Mago/stregone 2, mago combattente 2, ranger 2; impronta 1.00, distacco 1.00; nome italiano 5 volte nel manuale |
| Leomund's Hidden Lodge | **Dimora Nascosta di Leomund** | Dimora Nascosa di Leomund | crowdin | 3 / 0 | incantesimo | CAr | 113 | 103 | Bard 5, sorcerer/wizard 5 = Bardo 5, mago/stregone 5; impronta 0.93, distacco 0.70; nome italiano 3 volte nel manuale |
| Obscure Object | **Occulta oggetto** | Occultare Oggetto | crowdin | 4 / 0 | incantesimo | PH | 258 | 264 | Brd 1, Clr 3, Sor/Wiz 2 = Brd 1, Chr 3, Mag/Str 2; impronta 0.93, distacco 0.93; nome italiano 4 volte nel manuale |
| Phieran's Resolve | **Risolutezza di Pheran** | Risolutezza di Phirean | crowdin | 2 / 0 | incantesimo | BE | 103 | pdf 106 | Sanctified 3 = Santificato 3; impronta 1.00, distacco 1.00; nome italiano 2 volte nel manuale |
| Silvered Claws | **Artigli argentati** | Artigli Argentei | crowdin | 6 / 0 | incantesimo | BE | 107 | pdf 90 | Druid 1, ranger 1 = Druido 1, ranger 1; impronta 1.00, distacco 1.00; nome italiano 6 volte nel manuale |
| Silvered Weapon | **Arma argentata** | Arma Argentea | crowdin | 7 / 0 | incantesimo | BE | 107 | pdf 89 | Paladin 1, ranger 2 = Paladino 1, ranger 2; impronta 1.00, distacco 1.00; nome italiano 7 volte nel manuale |
| Starmantle | **Manto stellare** | Mantello Stellare | crowdin | 12 / 4 | incantesimo | BE | 108 | pdf 102 | Joy 7, sorcerer/wizard 6 = Gioia 7, mago/stregone 6; impronta 1.00, distacco 0.61; nome italiano 12 volte nel manuale |
| Tenser's Transformation | **Trasformazione di Tenser** | Trasformazione del Mago | srd_it | 4 / 0 | incantesimo | PH | 294 | 304 | Sor/Wiz 6 = Mag/Str 6; impronta 0.93, distacco 0.51; nome italiano 4 volte nel manuale |
| Transmute Rock to Lava | **Trasmutare Roccia in Lava** | Tramutare Roccia in Lava | crowdin | 6 / 0 | incantesimo | CAr | 127 | 129 | Druid 9, sorcerer/wizard 9, wu jen 9 = Druido 9, mago/stregone 9, wu jen 9; impronta 0.97, distacco 0.97; nome italiano 6 volte nel manuale |
| Ventriloquism | **Ventriloco** | Ventriloquio | crowdin | 2 / 1 | incantesimo | PH | 298 | 307 | Brd 1, Sor/Wiz 1 = Brd 1, Mag/Str 1; impronta 0.93, distacco 0.28; nome italiano 2 volte nel manuale |
| Draconic Heritage | **Retaggio Draconico** | Eredità Draconico | crowdin | 29 / 0 | talento | CAr | 77 | 83 | tipo DRAC; prerequisiti "Sorcerer level 1st." = "Stregone di 1° livello."; impronta 1.00, distacco 0.78; nome italiano 29 volte nel manuale |
| Ironskin Chant | **Canto della Pelle Ferrea** | Canto della Pelle di Ferro | crowdin | 4 / 0 | talento | CAd | 113 | 113 | tipo BARD; prerequisiti "Bardic music, Concentration 12 ranks, Perform 12 ranks." = "Musica bardica, Concentrazione 12 gradi, Intrattenere 12 gra"; impronta 0.79, distacco 0.67; nome italiano 4 volte nel manuale |
| Practiced Spellcaster | **Incantatore Esperto** | Incantatore Provetto | crowdin | 2 / 0 | talento | CAr | 82 | 77 | tipo -; prerequisiti "Spellcraft 4 ranks." = "Sapienza Magica 4 gradi."; impronta 1.00, distacco 0.81; nome italiano 2 volte nel manuale |

## Stesso termine, due traduzioni in due manuali

Ristampe tradotte in modo diverso (o un abbinamento sbagliato): vanno viste a mano.

| Inglese | Traduzioni (manuale) |
|---|---|

## Nomi italiani scartati per probabile errore di OCR

Non sono nel glossario. Da controllare sulla pagina italiana.

| Inglese | Testo OCR | Motivo | Libro | Pagina EN | Pagina IT |
|---|---|---|---|---|---|
| Blood of the Martyr | Sanque del martire | il nome compare solo nel titolo; "Sangue del Martire" (glossario) compare 14 volte nel manuale | BE | 92 | pdf 106 |
| Celestial Blood | Sanque celestiale | il nome compare solo nel titolo; "Sangue Celestiale" (glossario) compare 3 volte nel manuale | BE | 94 | pdf 106 |
| Instant Locksmith | Fabbrò Istantaneo | "Fabbrò" compare 1 volte, "fabbro" 6 | CAd | 153 | 148 |
| Razing Strike | Colpo Dirompende | "Dirompende" compare 1 volte, "dirompente" 22 | CAd | 112 | 106 |
| Sense Motive | Percepire Intenzioni | titolo ripetuto due volte nello stesso manuale | CAd | 102 | 102 |
| Automatic Quicken Spell | Incantesimi Rapid Automatici | il nome compare solo nel titolo; "Incantesimi Rapidi Automatici" (glossario) compare 1 volte nel manuale | CAr | 191 | 191 |
| Blackfire | Fuoconero | "Fuoconero" compare 1 volte, "fuocnero" 5 | CAr | 99 | 109 |
| Fiery Eyes | Occchi Infuocati | "Occchi" compare 1 volte, "occhi" 259 | CAr | 106 | 116 |
| Stony Grasp | Stretta di Piedra | "Piedra" compare 1 volte, "pietra" 598 | CAr | 124 | 126 |
| Obedient Avalanche | Valanga Obbiediente | "Obbiediente" compare 1 volte, "obbediente" 8 | CD | 170 | 185 |
| Reach Spell | Incantesimo Lontani | il nome compare solo nel titolo; "Incantesimi Lontani" (glossario) compare 1 volte nel manuale | CD | 84 | 82 |
| Improved Toughness | Robustesza Migliorata | il nome compare solo nel titolo; "Robustezza Migliorata" (glossario) compare 2 volte nel manuale | CW | 101 | 105 |
| Chaos Hammer | Mantello del caos | titolo ripetuto due volte nello stesso manuale | PH | 208 | 256 |
| Cloak of Chaos | Mantello del caos | titolo ripetuto due volte nello stesso manuale | PH | 210 | 256 |
| Leomund's Secret Chest | Scugno segreto di Leomund | il nome compare solo nel titolo; "Scrigno Segreto" (glossario) compare 1 volte nel manuale | PH | 247 | 287 |
