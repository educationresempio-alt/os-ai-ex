param(
    [Parameter(Mandatory = $true)][string]$KaliIso,
    [string]$OutputPath = (Join-Path $PSScriptRoot 'os-ai-ex.img')
)

$ErrorActionPreference = 'Stop'
$manifestFile = Join-Path $PSScriptRoot 'immagine.json'
$manifest = Get-Content -LiteralPath $manifestFile -Raw | ConvertFrom-Json
$iso = Get-Item -LiteralPath $KaliIso
$payload = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'persistenza.ext4.gz')
$mbrEntry = [Convert]::FromBase64String($manifest.mbr_entry)
$offset = [long]$manifest.persistence_offset
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)

if ($mbrEntry.Length -ne 16 -or [int]$manifest.mbr_entry_offset -notin @(446, 462, 478, 494) -or
    $offset -lt [long]$manifest.iso_bytes -or $offset + [long]$manifest.persistence_bytes -ne [long]$manifest.image_bytes) {
    throw 'Manifest della release non valido.'
}
if ($iso.Length -ne $manifest.iso_bytes -or (Get-FileHash -LiteralPath $iso.FullName).Hash -ne $manifest.iso_sha256) {
    throw 'ISO non corrispondente. Usa Kali Live 2026.4 amd64 dal link ufficiale nel README.'
}
if ((Get-FileHash -LiteralPath $payload.FullName).Hash -ne $manifest.payload_sha256) {
    throw 'Checksum della persistenza non valido. Scarica di nuovo il pacchetto della release.'
}
if (Test-Path -LiteralPath $output) { throw "Il file di destinazione esiste: $output" }

$partial = "$output.part"
$temporary = [IO.File]::Open($partial, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
try {
    try {
        Write-Host 'Assemblaggio della base Kali Live.'
        $source = [IO.File]::OpenRead($iso.FullName)
        try {
            $header = New-Object byte[] 512
            if ($source.Read($header, 0, $header.Length) -ne $header.Length) { throw 'Header ISO incompleto.' }
            [Array]::Copy($mbrEntry, 0, $header, [int]$manifest.mbr_entry_offset, $mbrEntry.Length)
            $temporary.Write($header, 0, $header.Length)
            $source.CopyTo($temporary, 4194304)
        } finally { $source.Dispose() }

        Write-Host 'Aggiunta della partizione persistente con il modello IA.'
        $temporary.Position = $offset
        $compressed = [IO.File]::OpenRead($payload.FullName)
        try {
            $decompressor = [IO.Compression.GZipStream]::new($compressed, [IO.Compression.CompressionMode]::Decompress)
            try { $decompressor.CopyTo($temporary, 4194304) } finally { $decompressor.Dispose() }
        } finally { $compressed.Dispose() }
    } finally { $temporary.Dispose() }

    Write-Host 'Verifica finale del file immagine.'
    if ((Get-Item -LiteralPath $partial).Length -ne $manifest.image_bytes -or
        (Get-FileHash -LiteralPath $partial).Hash -ne $manifest.image_sha256) {
        throw 'Il checksum finale del file immagine non corrisponde.'
    }
    [IO.File]::Move($partial, $output)
    Write-Output "Immagine verificata e pronta per la scrittura in modalità RAW: $output"
} catch {
    Remove-Item -LiteralPath $partial -ErrorAction SilentlyContinue
    throw
}
