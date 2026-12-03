# Valori brevi dei campi in italiano: copertura (issue #39)

Generato da `scripts/translate_short_fields.py`. Regole in `scripts/short_fields.py`.

- **ufficiali**: valore preso dall'SRD italiano (`sources/pdf-ita`) sotto il titolo dell'incantesimo, dopo i controlli (stessi numeri e stesse parole chiave del valore inglese); `field_origin` = `official_it`.
- **regole**: traduzione con le regole fisse, non ufficiale; `field_origin` = `deterministic_from_en`.
- **neutri**: valori senza parole da tradurre ("+2", "1/2", "—"): non contano nella copertura.
- **prima**: valori già tradotti nell'overlay prima di questo script (campi senza `field_origin`).

## spells

| campo | valori | neutri | da tradurre | prima | ufficiali | regole | non coperti | copertura prima | copertura dopo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `components` | 3191 | 2026 | 1165 | 0 | 158 | 965 | 42 | 0.0% | 96.4% |
| `casting_time` | 3364 | 2 | 3362 | 0 | 464 | 2889 | 9 | 0.0% | 99.7% |
| `range` | 3394 | 0 | 3394 | 0 | 450 | 2927 | 17 | 0.0% | 99.5% |
| `target_area_effect` | 3434 | 0 | 3434 | 0 | 372 | 2256 | 806 | 0.0% | 76.5% |
| `duration` | 3276 | 0 | 3276 | 0 | 469 | 2738 | 69 | 0.0% | 97.9% |
| `saving_throw` | 2720 | 0 | 2720 | 0 | 432 | 2276 | 12 | 0.0% | 99.6% |
| `spell_resistance` | 2659 | 0 | 2659 | 0 | 385 | 2267 | 7 | 0.0% | 99.7% |
| **totale** | 22038 | 2028 | 20010 | 0 | 2730 | 16318 | 962 | 0.0% | 95.2% |

Valori ufficiali:

- `components`: 161 trovati nell'SRD italiano, 3 scartati dai controlli, 0 usati anche se diversi dalla regola
- `casting_time`: 473 trovati nell'SRD italiano, 9 scartati dai controlli, 0 usati anche se diversi dalla regola
- `range`: 484 trovati nell'SRD italiano, 34 scartati dai controlli, 1 usati anche se diversi dalla regola
- `target_area_effect`: 502 trovati nell'SRD italiano, 130 scartati dai controlli, 35 usati anche se diversi dalla regola
- `duration`: 484 trovati nell'SRD italiano, 15 scartati dai controlli, 4 usati anche se diversi dalla regola
- `saving_throw`: 434 trovati nell'SRD italiano, 2 scartati dai controlli, 7 usati anche se diversi dalla regola
- `spell_resistance`: 408 trovati nell'SRD italiano, 23 scartati dai controlli, 1 usati anche se diversi dalla regola

Valori non coperti più frequenti:

- `components` (16 valori diversi): «V, S, TN» ×10; «V, S, Coldfire» ×5; «V, S, XP, TN» ×5; «V, S, DF, Frostfell» ×3; «V, S, Soul» ×3; «V, S, Shifter» ×2; «V, S, Frostfell» ×2; «V, S, DF, Gatekeeper» ×2
- `casting_time` (9 valori diversi): «I standard action» ×1; «10 minutes, +1 action per bolt called» ×1; «1 swift or immediate action; see text» ×1; «1 week (8 hours/day)» ×1; «1 minute/lb. created» ×1; «1 tenday (8 hours/day)» ×1; «1 minute (and 1 swift action to invoke afterward; see text)» ×1; «1 standard» ×1
- `range` (13 valori diversi): «Close (25 ft. + 5 ft./2 levels); see lesser planar binding text» ×3; «Short (25 ft. + 5 ft./2 levels)» ×2; «Medium (100 ft. + 10.» ×2; «40-ft. radius emanation centered on your, with 10-ft.-radius quiet are» ×1; «Anywhere within the area to be warded» ×1; «Anywhere in the area to be warded» ×1; «20 ft. Area: 20-ft.-radius burst centered on you» ×1; «Close (25 ft. + 5 ft./level)» ×1
- `target_area_effect` (711 valori diversi): «One or more conjured ice creatures, no two of which can be more than 3» ×8; «One masterwork arrow or bolt» ×7; «Flask of water touched» ×5; «One dragonmarked creature» ×5; «Living creature with necrotic cyst» ×5; «One interplanar gate or portal» ×5; «A straight wall whose area is up to one 10-ft. square/level or a spher» ×5; «Quarter circle emanating from you to the extreme of the range» ×4
- `duration` (25 valori diversi): «Stance» ×43; «One attack» ×3; «I minute/level» ×1; «1 day/5 caster levels from the day touched (see text)» ×1; «1 minute/level (D) (fire source) or Instantaneous (creature)» ×1; «1 round/level or until you are killed» ×1; «Instantaueous/1d4 rounds; see text» ×1; «3 rounds + the subject's Constitution modifier» ×1
- `saving_throw` (12 valori diversi): «Fortitude negates (blindness) and Reflex half (shards)» ×1; «None (Will negates for undead)» ×1; «No (fire source) or Fortitude half (creature)» ×1; «Will negates (harmless, object) or Will disbelief (if interacted with,» ×1; «Will negates (harmless, target) or Will disbelief (if interacted with,» ×1; «Re?ex partial» ×1; «Re?ex half» ×1; «Fortitude negates and Re?ex partial; see text» ×1
- `spell_resistance` (5 valori diversi): «No and yes; see lesser planar binding text» ×3; «No You can tell whether an area contains a planar touchstone.» ×1; «No (Yes for undead)» ×1; «No (fire source) or Yes (creature)» ×1; «Yes (creature only)» ×1

## monsters

| campo | valori | neutri | da tradurre | prima | ufficiali | regole | non coperti | copertura prima | copertura dopo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `type` | 2152 | 0 | 2152 | 0 | 0 | 2143 | 9 | 0.0% | 99.6% |
| `hit_dice` | 1831 | 79 | 1752 | 0 | 0 | 1702 | 50 | 0.0% | 97.1% |
| `initiative` | 1803 | 1656 | 147 | 0 | 0 | 147 | 0 | 0.0% | 100.0% |
| `speed` | 1821 | 0 | 1821 | 0 | 0 | 1742 | 79 | 0.0% | 95.7% |
| `armor_class` | 1832 | 0 | 1832 | 0 | 0 | 1692 | 140 | 0.0% | 92.4% |
| `base_attack_grapple` | 1649 | 1633 | 16 | 0 | 0 | 1 | 15 | 0.0% | 6.2% |
| `attack` | 1775 | 41 | 1734 | 0 | 0 | 1282 | 452 | 0.0% | 73.9% |
| `full_attack` | 1605 | 41 | 1564 | 0 | 0 | 1102 | 462 | 0.0% | 70.5% |
| `space_reach` | 1802 | 0 | 1802 | 0 | 0 | 1527 | 275 | 0.0% | 84.7% |
| `special_attacks` | 1818 | 205 | 1613 | 0 | 0 | 416 | 1197 | 0.0% | 25.8% |
| `special_qualities` | 1832 | 2 | 1830 | 0 | 0 | 616 | 1214 | 0.0% | 33.7% |
| `saves` | 1814 | 0 | 1814 | 0 | 0 | 1760 | 54 | 0.0% | 97.0% |
| `abilities` | 1844 | 0 | 1844 | 0 | 0 | 1791 | 53 | 0.0% | 97.1% |
| `skills` | 1903 | 91 | 1812 | 0 | 0 | 1164 | 648 | 0.0% | 64.2% |
| `feats` | 1777 | 125 | 1652 | 0 | 0 | 1175 | 477 | 0.0% | 71.1% |
| `environment` | 2144 | 12 | 2132 | 0 | 0 | 1833 | 299 | 0.0% | 86.0% |
| `organization` | 1874 | 0 | 1874 | 0 | 0 | 1249 | 625 | 0.0% | 66.6% |
| `challenge_rating` | 2148 | 2018 | 130 | 0 | 0 | 130 | 0 | 0.0% | 100.0% |
| `treasure` | 1811 | 3 | 1808 | 0 | 0 | 1646 | 162 | 0.0% | 91.0% |
| `alignment` | 2083 | 2 | 2081 | 0 | 0 | 2042 | 39 | 0.0% | 98.1% |
| `advancement` | 1872 | 211 | 1661 | 0 | 0 | 1559 | 102 | 0.0% | 93.9% |
| `level_adjustment` | 1717 | 1568 | 149 | 0 | 0 | 91 | 58 | 0.0% | 61.1% |
| **totale** | 40907 | 7687 | 33220 | 0 | 0 | 26810 | 6410 | 0.0% | 80.7% |

Valori non coperti più frequenti:

- `type` (8 valori diversi): «Tiny or smaller» ×2; «Medium Deathless» ×1; «Goblin, 1st-Level Warrior» ×1; «Horse, Heavy» ×1; «Merfolk, 1st-Level Warrior» ×1; «Orc, 1st-Level Warrior» ×1; «Aasimar, 1st-Level Warrior» ×1; «Baleen Whale» ×1
- `hit_dice` (32 valori diversi): «Increase all current and future Hit Dice to d12s.» ×17; «Â½d8 (2 hp)» ×2; «Increase to d12.» ×2; «Â½d10 (2 hp)» ×1; «Increase by +2 HD» ×1; «Â½d8+1 (3 hp)» ×1; «The base creature gains 3 additional Hit Dice. Modify base attack bonu» ×1; «Drop any Hit Dice gained from class levels and keep only racial Hit Di» ×1
- `speed` (64 valori diversi): «0 ft. (immobile)» ×10; «30 ft. in hide armor (6 squares); base speed 40 ft.» ×4; «30 ft. (6 squares); 40 ft. legs, 50 ft. multiple legs, 70 ft. wheels» ×2; «20 ft. in scale mail (4 squares); base speed 30 ft.» ×2; «30 ft. (in full plate armor) , 40 ft.» ×2; «An air dragon has a fly speed of 200 feet (perfect).» ×1; «Same as the base creature in either form or 30 feet, whichever is high» ×1; «40 ft. (8 squares); 50 ft. legs, 60 ft. multiple legs; 80 ft. wheels» ×1
- `armor_class` (131 valori diversi): «22 (+1 Dex, +5 natural, +6 masterwork banded mail), touch 11, flat-foo» ×4; «17 (-1 size, -1 Dex, +6 natural, +3 hide)» ×2; «16 (+4 scale mail, +2 heavy shield), touch 10, flat-footed 16» ×2; «15 (+1 Dex, +3 studded leather, +1 light shield), touch 11, flat-foote» ×2; «The base creatureÂs natural armor bonus improves by +6.» ×2; «15 (+1 size, +1 Dex, +1 natural, +2 leather), touch 12, flat-footed 14» ×2; «16 (-1 size, -1 Dex, +5 natural, +3 hide armor), touch 8, flat-footed » ×2; «An air dragon loses any natural armor bonus it possessed, but gains a » ×1
- `base_attack_grapple` (15 valori diversi): «+10/+26 Attack:Morningstar +16 melee (3d6+8) or rock +9 ranged (2d6+8)» ×1; «A bole-undead has a base attack bonus equal to 1/2 its total Hit Dice » ×1; «+6/-15* (+15 with swallow whole)» ×1; «Add the base attack bonus for the base animal to the base attack bonus» ×1; «+3/+0 (+4 when attached)» ×1; «+3/+5 (+9 opposed)» ×1; «Add the base attack bonus for the base animal to the base attack bonus» ×1; «A Mystaran gargantua's Base Attack Bonus and Grapple checks are recalc» ×1
- `attack` (444 valori diversi): «Horn +11 melee (1d8+8)» ×4; «Slam +15 melee (1d8+7 plus mummy scourge) or» ×2; «Touch +5 melee (attach)» ×2; «Incorporeal touch +5 melee (1d4 plus 1d6 Constitution drain)» ×2; «Horn +11 melee (1d6+8)» ×2; «Horn +10 melee (1d6+8)» ×2; «Slam +2 melee or tongue +2 melee, spit +1 ranged» ×1; «Tentacle +12 melee (1d6+8 plus slime)» ×1
- `full_attack` (454 valori diversi): «Horn +11 melee (1d8+8) and 2 hooves +3 melee (1d4+2)» ×4; «2 slams +15 melee (1d8+7 plus mummy scourge) and bite +10 melee (1d8+3» ×2; «Touch +5 melee (attach)» ×2; «Incorporeal touch +5 melee (1d4 plus 1d6 Constitution drain)» ×2; «Horn +11 melee (1d6+8) and 2 hooves +3 melee (1d4+2)» ×2; «Horn +10 melee (1d6+8) and 2 hooves +3 melee (1d4+2)» ×2; «4 tentacles +12 melee (1d6+8 plus slime)» ×1; «4 tentacles +18 melee (1d6+9 plus slime)» ×1
- `space_reach` (133 valori diversi): «5 ft by 5 ft/5 ft» ×41; «5 ft by 5 ft/10 ft» ×14; «2 1/2 ft by 2 1/2 ft/0 ft» ×12; «2Â½ ft./0 ft.» ×10; «30 ft./20 ft. (30 ft. with bite)» ×9; «5 ft by 5 ft/ 5ft» ×8; «5 ft by 10 ft/5 ft» ×7; «2 Â½ ft/0 ft» ×6
- `special_attacks` (1091 valori diversi): «Stampede» ×6; «Expend magic» ×5; «A greater vampire retains all the special attacks of the base creature» ×5; «Electrical discharge» ×5; «Augmented critical» ×4; «Rock throwing» ×4; «Pack overrun» ×4; «Adhesive, crush» ×4
- `special_qualities` (1105 valori diversi): «Dire, low-light vision, scent» ×12; «Blind, blindsight 60 ft., ooze traits» ×6; «Plant, blindsight» ×5; «Vermin» ×5; «Absorb magic, damage reduction 10/cold iron, darkvision 60 ft., expend» ×5; «Clairvoyance, blindsight 60 ft.» ×5; «A greater vampire retains all the special qualities of the base creatu» ×5; «All-around vision, earth glide, damage reduction 5/bludgeoning, darkvi» ×4
- `saves` (52 valori diversi): «Fort +5 (+9 against poison), Ref +0, Will +0» ×2; «Base save bonuses are Fort +1/3 HD, Ref +1/3 HD, and Will +1/2 HD + 2.» ×2; «Fort +14 (+18 against poison), Ref +12, Will +12» ×1; «Fort +6 (+10 against poison), Ref +6, Will +8» ×1; «Fort Fort +13 (+17 against poison), Ref +13, Will +15» ×1; «Fort +10 (+14 against poison), Ref +6, Will +8» ×1; «Fort +13 (+17 against poison), Ref +12, Will +11» ×1; «Fort +6 (+10 against poison), Ref +8, Will +9» ×1
- `abilities` (51 valori diversi): «Increase from the base creature as follows: Str +2, Cha +2.» ×2; «Increase from the base creature as follows: Str +4, Cha +2.» ×2; «Each time the template is applied, an air dragon gains +2 Intelligence» ×1; «Increase from the base creature as follows: Str +4, Dex +2, Con +2, Ch» ×1; «Increase from the base creature as follows: Str -2, Cha +2. Same as th» ×1; «Dire animals gain the following ability score increases: Str +4, Dex +» ×1; «Increase from the base creature as follows: Dex +4, Cha +4. Mindless u» ×1; «Increase from the base creature as follows: Int +4, Wis +4, Cha +4. Be» ×1
- `skills` (643 valori diversi): «Concentration +4, Hide +22, Knowledge (nature) +5, Listen +5, Move Sil» ×2; «Diplomacy +13, Hide +17, Knowledge (any one) +7, Listen +7, Move Silen» ×2; «Diplomacy +3, Hide -9*, Intimidate +6, Knowledge (nature) +6, Listen +» ×2; «Bluff +8, Escape Artist +9, Hide +13, Diplomacy +4, Disguise +2 (+4 ac» ×2; «Bluff +8, Escape Artist +8, Hide +12, Diplomacy +4, Disguise +2 (+4 ac» ×2; «Concentration +16, Knowledge (any one) +13, Listen +16, Spot +16, Swim» ×1; «Bluff +13, Concentration +25, Decipher Script +15, Diplomacy +6, Disgu» ×1; «Bluff +53, Concentration +53, Diplomacy +61, Disguise +10 (+14 acting)» ×1
- `feats` (447 valori diversi): «Alertness, Skill Focus (Survival)» ×9; «Weapon FinesseB» ×8; «Alertness, TrackB» ×4; «Weapon Focus (spine)» ×4; «TrackB» ×3; «Ability Focus (breath weapon), Improved Initiative» ×3; «1 (see below)» ×2; «Multiattack, Power Attack, Reckless Offense» ×2
- `environment` (171 valori diversi): «Concordant Domain of the Outlands» ×13; «Peaceable Kingdoms of Arcadia» ×9; «Negative Energy Plane» ×9; «Seven Mounting Heavens of Celestia» ×8; «Tarterian Depths of Carceri» ×8; «Bleak Eternity of Gehenna» ×7; «Cormyr and surrounding lands» ×7; «Wilderness of the Beastlands» ×6
- `organization` (541 valori diversi): «Wyrmling, very young, young, juvenile, and young adult: solitary or cl» ×14; «Wyrmling, very young, young, juvenile, and young adult: solitary or cl» ×6; «Wyrmling, very young, young, juvenile, and young adult: solitary or cl» ×5; «Solitary, pair, or pride (6-10)» ×5; «Solitary, squad (8 plus 1 wing sergeant), flight (16 plus 2 wing serge» ×4; «Solitary, pair, or string (3-4)» ×4; «Solitary (1), gang (2-4 mephits of mixed types), or mob (5-12 mephits » ×4; «Solitary or clan (2-4 ochimo of mixed types)» ×4
- `treasure` (130 valori diversi): «None (see below)» ×6; «No coins; double goods (gems only); double items» ×5; «No coins, 50% goods (stone only), no items» ×4; «None (except arms and armor listed above)» ×4; «50% coins; standard goods (gems and metallic goods only); standard ite» ×3; «No coins; 50% goods (stone only); no items» ×3; «Standard (non-combustible)» ×3; «Double coins, double goods (gems and jewelry), no items (except talism» ×2
- `alignment` (31 valori diversi): «chaotic, never good» ×4; «neutral (evil tendencies)» ×2; «neutral (good tendencies)» ×2; «chaotic, rarely good» ×2; «Alwas chaotic evil» ×2; «lawful, never evil» ×2; «neut» ×1; «b>Alignment» ×1
- `advancement` (66 valori diversi): «Wyrmling 5-6 HD; very young 8-9 HD; young 11-12 HD; juvenile 14-15 HD;» ×7; «Wyrmling 7-8 HD (Small); very young 10-11 HD (Medium); young 13-14 HD » ×4; «Wyrmling 4-5 HD; very young 7-8 HD; young 10-11 HD; juvenile 13-14 HD;» ×4; «Wyrmling to wyrm -; great wyrm 13+ HD» ×4; «Wyrmling 8-9 HD; very young 11-12 HD; young 14-15 HD; juvenile 17-18 H» ×3; «Special (see below)» ×3; «By character class (favored class: barbarian)» ×3; «Wyrmling 6-7 HD; very young 9-10 HD; young 12-13 HD; juvenile 15-16 HD» ×3
- `level_adjustment` (28 valori diversi): «- (Improved Familiar)» ×9; «Wyrmling +2; very young +3; young +4; juvenile +4; others -» ×6; «Wyrmling +4; very young +4; young +5; others -» ×4; «Wyrmling +3; very young +3; young +3; juvenile +4; others -» ×4; «Wyrmling +1; very young +1; young +1; juvenile +1; young adult +1; adu» ×4; «Wyrmling: +4, very young: +4, young: +5» ×3; «Wyrmling +2; very young +3; young +3; juvenile +5; others -» ×3; «Wyrmling +5; very young +5; young +5; juvenile +6; others -» ×3

## Incantesimi senza nessun valore

A 110 incantesimi mancano i valori anche in inglese (`data/spells.json`): non c'è niente da tradurre. Di solito il testo rimanda a un altro incantesimo («funziona come..., eccetto che»).

`anyspell-greater`, `arcane-fusion-greater`, `arcane-sight-greater`, `aspect-of-the-deity`, `aspect-of-the-deity-greater`, `attentive-alarm`, `briartangle`, `cacophonous-alarm`, `celerity`, `celerity-greater`, `chain-contingency`, `channel-greater-celestial`, `charm-person-or-ghost`, `cold-orb`, `commune-with-earth`, `conjure-greater-midnight-construct`, `conjure-midnight-construct`, `create-greater-undead`, `cure-critical-wounds`, `cure-critical-wounds-mass`, `cure-minor-wounds`, `cure-moderate-wounds`, `cure-moderate-wounds-mass`, `cure-serious-wounds`, `cure-serious-wounds-mass`, `deafening-breath`, `deflect`, `detect-fire`, `dimension-jumper-greater`, `dispel-chaos`, `dispel-cold`, `dispel-fire`, `dispel-good`, `dispel-law`, `dispel-magic-greater`, `dominate-person-or-ghost`, `elder-glyph-of-warding`, `electric-orb`, `energized-shield`, `energy-surge`, `energy-surge-greater`, `escalating-enfeeblement`, `ethereal-alarm`, `expunge-the-supernatural`, `faith-healing-wand`, `false-peacebond`, `fire-orb`, `frostburn`, `ghost-venom`, `globe-of-invulnerability`, `glyph-of-turning`, `glyph-of-warding-greater`, `halasters-fetch-ii`, `halasters-fetch-iii`, `halasters-fetch-iv`, `halasters-fetch-v`, `halasters-fetch-vi`, `halasters-light-step`, `halasters-shaking-hand`, `hold-person-or-ghost`, `horror-of-the-spoken-name`, `improved-blindsight`, `incendiary-slime`, `inflict-critical-wounds`, `inflict-critical-wounds-mass`, `inflict-moderate-wounds`, `inflict-moderate-wounds-mass`, `inflict-serious-wounds`, `inflict-serious-wounds-mass`, `invest-heavy-protection`, `invest-moderate-protection`, `karmic-backlash`, `karmic-retribution`, `luminous-armor-greater`, `magic-circle-against-chaos`, `magic-circle-against-good`, `magic-circle-against-law`, `open-greater-chakra`, `open-lesser-chakra`, `otilukes-greater-dispelling-screen`, `protection-from-good`, `prying-eyes-greater`, `raise-ghost`, `rary-s-interplanar-telepathic-bond`, `regenerate-circle`, `regenerate-critical-wounds`, `regenerate-moderate-wounds`, `regenerate-serious-wounds`, `repair-critical-damage-mass`, `repair-moderate-damage-mass`, `repair-serious-damage-mass`, `repel-ectoplasm`, `revitalize-legacy-greater`, `revitalize-legacy-lesser`, `shades`, `shadow-conjuration-greater`, `shadow-evocation-greater`, `shield-of-lathander-greater`, `sonic-orb`, `spellsong-lesser`, `spider-form-greater`, `stasis-clone`, `sword-and-hammer`, `sword-and-hammer-greater`, `symbol-of-pain`, `symbol-of-weakness`, `teleport-greater`, `thousand-needles`, `unearthly-beauty`, `warp-truename`

Elenco completo dei valori non coperti: `docs/campi-brevi-non-coperti.csv`.
