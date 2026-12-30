#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
project=$PWD
mkdir -p assets
cd assets

download() {
    local file=$1 url=$2
    if [[ ! -s $file ]]; then
        curl --fail --location --retry 2 --output "$file.part" "$url"
        mv -- "$file.part" "$file"
    fi
}

iso=kali-linux-2026.4-live-amd64.iso
if [[ ! -s $iso || -e $iso.aria2 ]]; then
    download "$iso.torrent" "https://cdimage.kali.org/kali-2026.4/$iso.torrent"
    aria2c --continue=true --seed-time=0 --max-upload-limit=1K \
        --file-allocation=none "$iso.torrent"
fi
release=https://github.com/ggml-org/llama.cpp/releases/download/b13837
download cpu.tar.gz "$release/llama-b13837-bin-ubuntu-x64.tar.gz"
download vulkan.tar.gz "$release/llama-b13837-bin-ubuntu-vulkan-x64.tar.gz"
download model.gguf 'https://huggingface.co/mradermacher/Huihui-Qwen3-1.7B-abliterated-v2-GGUF/resolve/db3bc73903982908ff7a23c3fb0c94dc7af278a6/Huihui-Qwen3-1.7B-abliterated-v2.Q4_K_M.gguf'
sha256sum --check "$project/assets.sha256"
