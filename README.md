# OS AI ex

Kali Live 2026.4 con desktop Xfce e chat IA locale, pensato per un disco USB da 14,4 GB e per PC x86-64. Il modello incluso è Huihui Qwen3 1.7B Abliterated v2, quantizzato in GGUF Q4_K_M.

## Avvio

1. Scrivi l'immagine disco `build/os-ai-ex.img` sulla USB in modalità immagine grezza. La scrittura sovrascrive l'unità scelta.
2. Avvia il PC dalla USB e scegli **Live system with USB persistence**.
3. Nel menu applicazioni di Xfce apri **IA locale — Qwen**. Il browser si apre su `http://127.0.0.1:9931`. Per fermare il modello chiudi la finestra del launcher.

Il launcher prova llama.cpp con Vulkan quando trova una GPU esposta da un driver compatibile. Se non ne trova una o l'avvio Vulkan fallisce, usa il runtime CPU. L'elaborazione avviene sulla macchina avviata dalla USB. La disponibilità di Vulkan dipende dal PC e dal firmware. Kali Live include i driver Vulkan Mesa.

## Scaricare la release

La [release v1.0.0](https://github.com/educationresempio-alt/os-ai-ex/releases/tag/v1.0.0) include la partizione persistente già popolata con modello e runtime. Lo script fornito la unisce all’ISO ufficiale di Kali Live e produce l’immagine USB verificata. Segui le [istruzioni di assemblaggio](RELEASE.md).

## Costruzione

Da Linux o WSL2 servono Python 3.12, curl, aria2 ed e2fsprogs. L'immagine finale occupa 14,4 GB e la costruzione usa anche spazio temporaneo. Oltre agli asset scaricati, considera circa 25 GB liberi per l'immagine e i file temporanei.

```bash
bash scripts/fetch.sh
python3 scripts/build.py
```

`assets.sha256` fissa le versioni e verifica gli input. Il generatore conserva le partizioni di avvio di Kali, aggiunge una partizione ext4 con etichetta `persistence` e inserisce il launcher, il modello e i runtime nell'overlay persistente. Esegue un controllo ext4 e produce un file JSON con dimensione, checksum e posizione della partizione. Per un disco diverso, indica una dimensione reale in byte con `--size-bytes`.

Per avviare senza accelerazione, esegui `OPTANE_AI_FORCE_CPU=1 /opt/optane-ai/avvia-ia` nel terminale. I log del motore sono in `~/.local/state/optane-ai/`.

## Scrittura su Windows

Il comando qui sotto è per l'Optane USB JMicron da 14,4 GB ancora senza partizioni. Da un terminale PowerShell amministratore, rileva il numero con `Get-Disk` e usa quel numero al posto di `2` se è diverso.

```powershell
.\scripts\Flash-Optane.ps1 -Disk 2 -EraseOptane
```

Lo script verifica identità, dimensione e checksum prima di scrivere. Al termine rilegge l'unità per verificare il checksum.

## Sorgenti

- [Kali Live e download ufficiale](https://www.kali.org/get-kali/#kali-live)
- [Persistenza di Kali Live](https://www.kali.org/docs/usb/usb-persistence/)
- [llama.cpp b13837](https://github.com/ggml-org/llama.cpp/releases/tag/b13837)
- [Qwen3 1.7B Abliterated v2 GGUF](https://huggingface.co/mradermacher/Huihui-Qwen3-1.7B-abliterated-v2-GGUF)
