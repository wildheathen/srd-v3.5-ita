# Idee per dopo il restyling

## Chat interna collegata al connettore MCP (proposta di Davide, 2026-12-03)

**Idea:** sul desktop, nel pannello laterale destro, una scheda «Chiedi» dove si fanno domande in italiano su regole, mostri e incantesimi. Le risposte vengono dai dati di Crystal Ball attraverso il connettore MCP del progetto (`mcp-server/`: strumenti `cerca`, `leggi_voce`, `leggi_pagina`, `elenca_manuali`, `stato_traduzioni`). Ogni risposta cita manuale e pagina, con un link alla voce.

**Stato:** solo spazio e mockup. In `docs/design/mockup/a-carte.html?pannello=chat` c'è la scheda «Chiedi» con il segno «presto», due domande d'esempio e il campo di testo disattivato. Non c'è codice di chat.

**Da decidere prima di costruirla:**
- **Quale modello risponde e dove gira.** Il sito è statico su GitHub Pages: la chat ha bisogno di un servizio (il connettore in modalità HTTP più un modello). Può girare in locale da chi la usa oppure su un server condiviso, con costi e chiavi da gestire.
- **Telefono:** se e come mostrarla. Oggi il pannello laterale c'è solo sul desktop.
- **Privacy:** le domande non devono uscire senza che l'utente lo sappia.
- **Cosa fare quando la risposta non ha una fonte nei dati:** dirlo, non inventare.

**Vincoli già fissati dal layout:**
- il pannello è largo 380-500 px, fisso da 1680 px di larghezza in su, a cassetto sotto;
- la chat convive con la scheda Preparati;
- le citazioni sono pulsanti che aprono la voce nel dettaglio.
