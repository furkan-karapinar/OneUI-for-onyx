# Local build progress only.
ILOG=${ILOG:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/out/repack-progress.log}
mkdir -p "$(dirname "$ILOG")"
ilog() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*" >> "$ILOG"; }
ipct() { printf '%%%s %s\n' "$1" "$2" >> "$ILOG"; }
