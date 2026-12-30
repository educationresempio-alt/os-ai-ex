# OS AI ex 1.0.0

Supporto avviabile per PC x86-64, con desktop Xfce, partizione persistente e Qwen3 1,7B abliterated. Il launcher usa Vulkan se disponibile e passa alla CPU negli altri casi.

## Preparare la USB da Windows

1. Estrai `os-ai-ex-v1.0.0.zip` in una cartella. Scarica separatamente l’ISO **Kali Linux™ Live 2026.4 amd64** dal [torrent ufficiale](https://cdimage.kali.org/kali-2026.4/kali-linux-2026.4-live-amd64.iso.torrent).
2. Nella cartella estratta, apri PowerShell e passa allo script il percorso dell’ISO scaricata. Servono circa 14,4 GB liberi per l’immagine finale.

   ```powershell
   .\Prepara-OS-AI-ex.ps1 -KaliIso 'C:\percorso\kali-linux-2026.4-live-amd64.iso'
   ```

3. Lo script verifica ISO, persistenza e immagine finale, poi genera `os-ai-ex.img`. Scrivi il file in modalità RAW su una USB con almeno **14.403.239.936 byte** effettivi. La scrittura sovrascrive i dati presenti sul dispositivo selezionato.
4. Avvia il PC dalla USB e seleziona **Live system with USB persistence**, poi apri **IA locale — Qwen** nel menu di Xfce.

Il pacchetto contiene la partizione persistente già pronta e lo script di assemblaggio. L’ISO di base è distribuita da Kali Linux. OS AI ex è un progetto indipendente basato sulla sua immagine Live.

Gli avvisi di licenza del modello e del motore sono in `third-party/`.
