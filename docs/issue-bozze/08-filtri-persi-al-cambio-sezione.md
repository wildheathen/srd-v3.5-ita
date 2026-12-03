App: cambiando sezione si perdono ricerca e filtri

## Problema

Un giocatore filtra gli incantesimi per «Chierico», livelli 1-3, poi passa a «Preparati» per controllare cosa ha già scelto. Tornando su «Incantesimi», trova la ricerca vuota e tutti i filtri azzerati, e deve rifare tutto. Lo stesso succede con Mostri, Talenti e le altre sezioni.

## Dove sta

`frontend/app.js`, gestore del clic sulle schede (`document.querySelectorAll('.tab').forEach(...)`):
- svuota `searchInput.value`;
- chiama `buildFilters()`, che ricrea i filtri da zero con i valori predefiniti.

Anche `renderResults` azzera i livelli chiusi (`vsCollapsedLevels.clear()`) a ogni nuova ricerca.

## Proposta

1. Tenere per ogni sezione una piccola memoria: testo cercato, valori dei menu, livelli spuntati, «Includi edizione 3.0», «Cerca nella descrizione». Va salvata quando si lascia la sezione e rimessa dopo `buildFilters()`, quando i menu sono pieni. Le funzioni `populate*Filters` sono asincrone: serve aspettarle.
2. Facoltativo: salvare la memoria in `localStorage` (chiave nuova, per esempio `crystalball_filters`), così resta anche dopo aver chiuso l'app. Da decidere con Davide.
3. Il pulsante «Filtri» mostra già quanti filtri sono attivi: a ogni ritorno nella sezione deve tornare il conteggio giusto.

## Quando è risolta

- Filtro «Chierico», livelli 1-3, ricerca «cura»; vado su Preparati e torno: ritrovo gli stessi risultati e lo stesso conteggio sul pulsante «Filtri».
- Cambiare lingua non perde i filtri; i valori che non esistono nell'altra lingua tornano a «Tutti».
- I test esistenti restano verdi.
