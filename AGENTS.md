# OS AI ex

- Questo è un progetto autonomo con sorgenti del generatore in `scripts/` e file installati nel sistema live in `overlay/`.
- Aggiorna i checksum in `assets.sha256` quando cambia la versione di un input. Conserva ISO, modelli e immagini generate nelle cartelle ignorate `assets/` e `build/`.
- Verifica la partizione persistente e il percorso CPU in QEMU con un modello locale. Distingui questa prova da un test con una GPU fisica.
- Scrivi su un disco fisico quando l'utente ha autorizzato la scrittura su quell'unità. Verifica prima che sia la USB prevista.
