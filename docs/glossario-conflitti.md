# Conflitti tra il glossario Crowdin e l'SRD italiano

File generato da `scripts/build_official_glossary.py`: non modificarlo a mano.

Confronto tra `data/glossary_crowdin.csv` (mai modificato) e il testo dell'SRD italiano in `sources/pdf-ita/`. Nella traduzione automatica vale la colonna **SRD italiano**. Davide può confermare o correggere ogni riga.

Le colonne **volte** dicono quante volte la forma esatta compare nel testo dell'SRD italiano.

## In breve

| Gruppo | Righe | Cosa fare |
|---|---|---|
| Termini di gioco | 19 | Confermare: cambiano il testo delle traduzioni |
| Nomi dei talenti | 21 | Confermare il nome ufficiale |
| Nomi degli incantesimi | 32 | Scegliere se tenere il nome del mago (Melf, Bigby...) |
| Accenti mancanti nel glossario Crowdin | 19 | Niente: sono errori di scrittura |
| **Totale conflitti** | **91** | su 3185 termini |
| Da decidere (non applicati) | 5 | La scelta dipende dal contesto |
| Termini aggiunti dall'SRD | 30 | Mancavano in Crowdin |
| Termini non trovati nell'SRD | 17 | Verificare sui manuali |
| Termini con due traduzioni | 0 | Sceglierne una |

## Termini di gioco

| Inglese | Crowdin | volte | SRD italiano | volte |
|---|---|---|---|---|
| Animal Domain | Dominio degli Animali | 0 | **Dominio Animale** | 6 |
| Arcane Spell Failure | Fallimento Incantesimo Arcano | 0 | **Fallimento degli incantesimi arcani** | 32 |
| Armor Check Penalty | Penalita di Armatura | 0 | **Penalità di armatura alla prova** | 34 |
| Caster Level | Livello Incantatore | 0 | **Livello dell'incantatore** | 504 |
| Cowering | Atterrito | 0 | **Tremante** | 20 |
| Cross-Class Skill | Abilita Fuori Classe | 0 | **Abilità di classe incrociata** | 17 |
| Improved Uncanny Dodge | Schivata Prodigiosa Migliorata | 0 | **Schivare prodigioso migliorato** | 26 |
| Knowledge (dungeoneering) | Conoscenze (Sotterranei) | 0 | **Conoscenze (dungeon)** | 7 |
| Knowledge (religion) | Conoscenze (Religione) | 0 | **Conoscenze (religioni)** | 14 |
| Language-Dependent | Extralinguistico | 0 | **Dipendente dal linguaggio** | 32 |
| Panicked | In Panico | 0 | **In preda al panico** | 34 |
| Phantasm | Fantasma | 79 | **Allucinazione** | 21 |
| Plant Domain | Dominio delle Piante | 0 | **Dominio Vegetale** | 2 |
| Range | Gittata | 45 | **Raggio di azione** | 633 |
| Spell Failure | Fallimento Incantesimo | 0 | **Fallimento degli incantesimi** | 39 |
| Spell Level | Livello Incantesimo | 11 | **Livello dell'incantesimo** | 182 |
| Trained Only | Solo Addestrata | 0 | **Solo con addestramento** | 13 |
| Tremorsense | Percezione delle Vibrazioni | 0 | **Percezione tellurica** | 2 |
| Uncanny Dodge | Schivata Prodigiosa | 0 | **Schivare prodigioso** | 73 |

## Nomi dei talenti

| Inglese | Crowdin | volte | SRD italiano | volte |
|---|---|---|---|---|
| Armor Proficiency (Heavy) | Competenza nelle Armature Pesanti | 0 | **Competenza nelle Armature (Pesanti)** | 2 |
| Armor Proficiency (Light) | Competenza nelle Armature Leggere | 0 | **Competenza nelle Armature (Leggere)** | 8 |
| Armor Proficiency (Medium) | Competenza nelle Armature Medie | 0 | **Competenza nelle Armature (Medie)** | 3 |
| Augment Summoning | Evocazione Potenziata | 0 | **Aumentare Evocazione** | 3 |
| Cleave | Fendente | 0 | **Incalzare** | 12 |
| Craft Construct | Creare Costrutti | 0 | **Creare Costrutto** | 3 |
| Deft Hands | Mani Abili | 0 | **Manolesta** | 3 |
| Enlarge Spell | Incantesimi Estesi | 4 | **Incantesimi Ingranditi** | 10 |
| Great Cleave | Grande Fendente | 0 | **Incalzare Potenziato** | 3 |
| Great Fortitude | Grande Tempra | 0 | **Tempra Possente** | 4 |
| Greater Spell Penetration | Penetrazione Magica Superiore | 0 | **Incantesimi Inarrestabili Superiore** | 1 |
| Greater Weapon Focus | Focalizzazione sull'Arma Superiore | 0 | **Arma Focalizzata Superiore** | 8 |
| Greater Weapon Specialization | Specializzazione sull'Arma Superiore | 0 | **Arma Specializzata Superiore** | 6 |
| Investigator | Investigatore | 0 | **Indagatore** | 3 |
| Magical Aptitude | Attitudine Magica | 0 | **Vocazione Magica** | 3 |
| Skill Focus | Focalizzazione sull'Abilità | 0 | **Abilità Focalizzata** | 6 |
| Spell Mastery | Padronanza Magica | 0 | **Padronanza degli Incantesimi** | 11 |
| Spell Penetration | Penetrazione Magica | 0 | **Incantesimi Inarrestabili** | 5 |
| Urban Tracking | Seguire Tracce in Città | 0 | **Seguire Tracce Urbane** | 6 |
| Weapon Focus | Focalizzazione sull'Arma | 0 | **Arma Focalizzata** | 34 |
| Weapon Specialization | Specializzazione sull'Arma | 0 | **Arma Specializzata** | 21 |

## Nomi degli incantesimi

L'SRD toglie i nomi propri dei maghi (per esempio "di Melf") anche dal nome inglese. Il Manuale del Giocatore stampato li mantiene.

| Inglese | Crowdin | volte | SRD italiano | volte |
|---|---|---|---|---|
| Acid Arrow | Freccia Acida di Melf | 0 | **Freccia Acida** | 6 |
| Analyze Dweomer | Analizzatore Dweomer | 0 | **Analizzare Dweomer** | 3 |
| Animal Messenger | Messaggero Animale | 0 | **Animale Messaggero** | 7 |
| Bear’s Endurance, Mass | Resistenza dell'Orso di Mass | 0 | **Resistenza dell'Orso di Massa** | 6 |
| Black Tentacles | Tentacoli Neri di Evard | 0 | **Tentacoli Neri** | 5 |
| Clenched Fist | Pugno Serrato di Bigby | 0 | **Pugno Serrato** | 6 |
| Crushing Hand | Mano Stritolatrice di Bigby | 0 | **Mano Stritolatrice** | 7 |
| Disguise Self | Camuffare Se Stessi | 0 | **Camuffare se Stesso** | 11 |
| Floating Disk | Disco Fluttuante di Tenser | 0 | **Disco Fluttuante** | 3 |
| Forceful Hand | Mano Possente di Bigby | 0 | **Mano Possente** | 5 |
| Freezing Sphere | Sfera Congelante di Otiluke | 0 | **Sfera Congelante** | 7 |
| Grasping Hand | Mano Stringente di Bigby | 0 | **Mano Stringente** | 8 |
| Hideous Laughter | Risata Incantenibile di Tasha | 0 | **Risata Incontenibile** | 7 |
| Instant Summons | Evocazioni Istantanee di Drawmij | 0 | **Evocazioni Istantanee** | 3 |
| Interposing Hand | Mano Interposta di Bigby | 0 | **Mano Interposta** | 12 |
| Irresistible Dance | Danza Irresistibile di Otto | 0 | **Danza Irresistibile** | 10 |
| Mage's Disjunction | Disgiunzione di Mordenkainen | 0 | **Disgiunzione** | 10 |
| Mage's Faithful Hound | Segugio Fedele di Mordenkainen | 0 | **Segugio Fedele** | 4 |
| Mage's Lucubration | Elucubrazione di Mordenkainen | 0 | **Elucubrazione** | 3 |
| Mage's Magnificent Mansion | Reggia Meravigliosa di Mordenkainen | 0 | **Reggia Meravigliosa** | 1 |
| Mage's Private Sanctum | Santuario Privato di Mordenkainen | 0 | **Santuario Privato** | 5 |
| Mage's Sword | Spada di Mordenkainen | 0 | **Spada** | 89 |
| Magic Aura | Aura Magica di Nystul | 0 | **Aura Magica** | 21 |
| Mnemonic Enhancer | Potenziatore Mnemonico di Rary | 0 | **Potenziatore Mnemonico** | 4 |
| Resilient Sphere | Sfera Elastica di Otiluke | 0 | **Sfera Elastica** | 6 |
| Secret Chest | Scrigno Segreto di Leomund | 0 | **Scrigno Segreto** | 1 |
| Secure Shelter | Riparo Sicuro di Leomund | 0 | **Riparo Sicuro** | 8 |
| Telekinetic Sphere | Sfera Telecinetica di Otiluke | 0 | **Sfera Telecinetica** | 4 |
| Telepathic Bond | Legame Telepatico di Rary | 0 | **Legame Telepatico** | 9 |
| Tiny Hut | Capanna di Leomund | 0 | **Capanna** | 14 |
| Transformation | Trasformazione di Tenser | 1 | **Trasformazione del Mago** | 1 |
| Transport via Plants | Trasporto tramite Piante | 0 | **Trasporto Vegetale** | 3 |

## Accenti mancanti nel glossario Crowdin

| Inglese | Crowdin | volte | SRD italiano | volte |
|---|---|---|---|---|
| Attack of Opportunity | Attacco di Opportunita | 0 | **Attacco di Opportunità** | 117 |
| Class Skill | Abilita di Classe | 0 | **Abilità di Classe** | 213 |
| Darkness | Oscurita | 0 | **Oscurità** | 88 |
| Deities and Demigods | Divinita e Semidei | 0 | **Divinità e Semidei** | 0 |
| Difficulty Class | Classe Difficolta | 0 | **Classe Difficoltà** | 48 |
| Electricity | Elettricita | 0 | **Elettricità** | 51 |
| Extraordinary Ability | Capacita Straordinaria | 0 | **Capacità Straordinaria** | 8 |
| Immunity | Immunita | 0 | **Immunità** | 86 |
| Skill | Abilita | 2 | **Abilità** | 1213 |
| Skill Points | Punti Abilita | 0 | **Punti Abilità** | 182 |
| Skill Ranks | Gradi di Abilita | 0 | **Gradi di Abilità** | 9 |
| Skills | Abilita | 2 | **Abilità** | 1213 |
| Special Qualities | Qualita Speciali | 0 | **Qualità Speciali** | 30 |
| Speed | Velocita | 0 | **Velocità** | 566 |
| Spell-Like Ability | Capacita Magica | 0 | **Capacità Magica** | 75 |
| Supernatural Ability | Capacita Soprannaturale | 0 | **Capacità Soprannaturale** | 28 |
| Will | Volonta | 0 | **Volontà** | 458 |
| Will negates | Volonta nega | 0 | **Volontà nega** | 176 |
| Yes | Si | 2380 | **Sì** | 372 |

## Da decidere

Qui il glossario ufficiale **tiene ancora** la forma di Crowdin.

| Inglese | Crowdin | volte | SRD italiano | volte | Perché |
|---|---|---|---|---|---|
| Good | Buono | 98 | Bene | 176 | descrittore di incantesimo: l'SRD scrive [Bene]; come allineamento resta "Buono" |
| Evil | Malvagio | 83 | Male | 271 | descrittore di incantesimo: l'SRD scrive [Male]; come allineamento resta "Malvagio" |
| Scrying | Scrutare | 33 | Scrutamento | 61 | sottoscuola: l'SRD scrive (Scrutamento); "Scrutare" è il nome dell'incantesimo |
| Plant | Pianta | 15 | Vegetale | 76 | tipo di creatura: l'SRD scrive "vegetale/vegetali"; la pianta comune resta "pianta" |
| Dismissible | Congedabile | 0 | Interrompere | 32 | l'SRD scrive (I) e il verbo "interrompere", non "congedabile" |

## Termini aggiunti dall'SRD italiano

| Inglese | SRD italiano | volte |
|---|---|---|
| Listen | Ascoltare | 173 |
| Range Increment | Incremento di gittata | 22 |
| Attack Roll | Tiro per colpire | 277 |
| Skill Check | Prova di abilità | 49 |
| Ability Check | Prova di caratteristica | 4 |
| Temporary Hit Points | Punti ferita temporanei | 46 |
| Hardness | Durezza | 39 |
| Line of Sight | Linea di visuale | 30 |
| Line of Effect | Linea di effetto | 21 |
| Coup de Grace | Colpo di grazia | 17 |
| Total Defense | Difesa totale | 11 |
| Fighting Defensively | Combattere sulla difensiva | 9 |
| Threatened Square | Quadretto minacciato | 11 |
| Class Feature | Privilegio di classe | 16 |
| Favored Class | Classe preferita | 136 |
| Total Cover | Copertura totale | 13 |
| Total Concealment | Occultamento totale | 28 |
| Opposed Check | Prova contrapposta | 13 |
| Dodge Bonus | Bonus di schivare | 87 |
| Deflection Bonus | Bonus di deviazione | 30 |
| Natural Armor Bonus | Bonus di armatura naturale | 66 |
| Armor Bonus | Bonus di armatura | 98 |
| Shield Bonus | Bonus di scudo | 22 |
| Luck Bonus | Bonus di fortuna | 5 |
| Circumstance Bonus | Bonus di circostanza | 45 |
| Competence Bonus | Bonus di competenza | 16 |
| Resistance Bonus | Bonus di resistenza | 37 |
| Size Bonus | Bonus di taglia | 89 |
| Improved Grab | Afferrare migliorato | 3 |
| Shadowy Illumination | Illuminazione fioca | 3 |

## Termini di gioco di Crowdin non trovati nell'SRD italiano

Restano come sono. Spesso l'SRD italiano non tratta l'argomento (mostri, psionica, abilità 3.0).

AoO = AdO, Immediate Action = Azione Immediata, Touch AC = CA di Contatto, Dismissible = Congedabile, Animal Empathy = Empatia Animale, Autohypnosis = Autoipnosi, Innuendo = Allusione, Intuit Direction = Senso della Direzione, Lucid Dreaming = Sogno Lucido, Martial Lore = Conoscenze Marziali, Psicraft = Sapienza Psichica, Truespeak = Linguaggio Vero, Wilderness Lore = Conoscenza della Natura, Adept = Adepto, Aristocrat = Aristocratico, Warrior = Guerriero (NPC), Deathless = Non Morto Immortale

## Termini inglesi con due traduzioni nel glossario

Per la traduzione automatica vale la prima riga del glossario.

Nessuno.

## Errori trovati per strada

- `parse_srd_spells_it.py` abbina *Rifugio* a Mage's Private Sanctum: è l'incantesimo Refuge (nell'SRD: Chr 7, Mag/Str 9). Il nome giusto è *Santuario privato* (Mag/Str 5).
- `parse_srd_spells_it.py` abbina *Trasformazione* (Animale 9, Drd 9, Mag/Str 9) a Transformation (Mag/Str 6). Il nome giusto è *Trasformazione del mago*.
- Nel glossario Crowdin il termine inglese *Listen to This* è tradotto "Ascoltare": sembra l'abilità *Listen*.
- Nell'overlay: *Resistenza dell'Orso di Mass* (manca la "a"), *Risata Incantenibile di Tasha* (Incontenibile).
