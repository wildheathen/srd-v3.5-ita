App: rilievi minori rimasti dopo il restyling (stato traduzioni, nomi inglesi doppi, scuole senza legenda)

Piccoli difetti trovati nella revisione dell'interfaccia del 2026-12-03 e non toccati dal restyling. Si possono chiudere uno alla volta.

## 1. Stato traduzioni non usabile da tastiera

- **Problema:** nel cruscotto «Stato Traduzioni» si aprono categorie, campi e manuali con `onclick` su `div` e `h4`. Da tastiera non si raggiungono, e un lettore di schermo non sa che si aprono.
- **Dove:** `frontend/app.js`, `renderStatusDashboard`: 4 attributi `onclick` nel codice (conteggio del 2026-12-03).
- **Proposta:** pulsanti veri con `aria-expanded`, oppure `<details>`/`<summary>`.
- **Risolta quando:** ogni parte apribile si apre con Tab + Invio e annuncia se è aperta o chiusa.

## 2. Nome inglese uguale all'italiano a meno degli accenti

- **Problema:** sotto il titolo compare un «nome inglese» che è solo il nome italiano senza accento, per esempio «Abilità I» con sotto «Abilita I».
- **Numeri:** 4 voci, tutte nelle Regole («Regole Base e Punteggi Abilità», «Abilità I», «Abilità II», «Abilità Speciali e Condizioni»).
- **Dove:** `frontend/i18n.js`, `applyOverlay`: imposta `_name_en` quando il nome tradotto è diverso. Il dato «inglese» di queste pagine è già italiano senza accenti.
- **Proposta:** correggere i nomi in `data/rules.json`, oppure non mostrare `_name_en` quando differisce solo per gli accenti.
- **Risolta quando:** nessuna carta mostra un sottotitolo che differisce dal titolo solo per gli accenti.

## 3. Colori delle scuole senza legenda

- **Problema:** il restyling scrive la sigla della scuola nella riga (INV, ABI…), ma chi non conosce le sigle non ha dove leggerle per intero, se non passando il mouse sopra. Sul telefono il passaggio del mouse non esiste.
- **Proposta:** una legenda delle scuole (sigla, nome, colore) nel pannello dei filtri o nel foglio «Altro».
- **Risolta quando:** dal telefono si arriva alla legenda in due tocchi.

## 4. Indicatore di caricamento per i file pesanti

- **Problema:** aprendo una sezione per la prima volta, la lista mostra solo «Caricamento…» per tutto il tempo dello scaricamento (fino a quasi 20 MB per i Mostri in italiano, vedi bozza 05), senza indicare quanto manca.
- **Proposta:** una barra di avanzamento basata sui byte ricevuti, oppure risolvere con l'indice leggero della bozza 05.
- **Risolta quando:** su rete lenta (limitazione 3G del browser) si vede l'avanzamento.
