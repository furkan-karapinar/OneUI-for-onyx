#!/usr/bin/env bash
set -euo pipefail

packages=(erofs-utils attr python3)

printf 'Gerekli WSL Ubuntu paketleri:\n'
printf '  %s\n' "${packages[@]}"

if [[ "${1:-}" != "--install" ]]; then
    printf '\nKurulum yapilmadi. Kurmak icin: %s --install\n' "$0"
    exit 0
fi

if ((EUID == 0)); then
    apt-get install -y "${packages[@]}"
else
    sudo apt-get install -y "${packages[@]}"
fi
