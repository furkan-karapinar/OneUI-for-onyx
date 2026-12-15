#!/usr/bin/env bash
set -euo pipefail

if (($# != 1)); then
    printf 'Kullanim: %s <system|product|system_ext>\n' "$0" >&2
    exit 2
fi

name=$1
case "$name" in
    system) mount_point=/ ;;
    product) mount_point=/product ;;
    system_ext) mount_point=/system_ext ;;
    *) printf 'Gecersiz image adi: %s\n' "$name" >&2; exit 2 ;;
esac

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd -- "$script_dir/.." && pwd)
work_root=${ONEUI_WORK:-${HOME:?HOME ayarlanmamis}/oneui-work}
source_dir=$work_root/$name
meta_dir=$work_root/meta
source "$script_dir/image_output.sh"
debloat_file=$script_dir/debloat/${name}.txt
[[ -f "$debloat_file" ]] || { printf "Debloat listesi yok, bos sayiliyor: %s\n" "$debloat_file" >&2; debloat_file=/dev/null; }
compression=${ONEUI_Z:-lz4hc}
timestamp=${ONEUI_TIMESTAMP:-0}

case "$work_root" in
    /mnt/*) printf 'ONEUI_WORK /mnt altinda olamaz: %s\n' "$work_root" >&2; exit 1 ;;
esac
[[ "$work_root" == /* ]] || { printf 'ONEUI_WORK mutlak bir yol olmali: %s\n' "$work_root" >&2; exit 1; }

if ((EUID != 0)); then
    command -v sudo >/dev/null 2>&1 || { printf 'Root yetkisi gerekli; sudo bulunamadi.\n' >&2; exit 1; }
    exec sudo --preserve-env=ONEUI_WORK,ONEUI_OUT,ONEUI_IMAGE_DIR,ONEUI_Z,ONEUI_TIMESTAMP,ONEUI_BAKE,ONEUI_STAGE,ONEUI_WORKERS,ONEUI_FAST,ONEUI_IXPOL "$0" "$@"
fi

command -v mkfs.erofs >/dev/null 2>&1 || { printf 'mkfs.erofs bulunamadi.\n' >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { printf 'python3 bulunamadi.\n' >&2; exit 1; }
[[ -d "$source_dir" ]] || { printf 'Acma dizini bulunamadi: %s\n' "$source_dir" >&2; exit 1; }
[[ -f "$meta_dir/${name}_fs_config" && -f "$meta_dir/${name}_file_contexts" ]] || {
    printf 'Metadata eksik: once unpack.sh %s calistirin.\n' "$name" >&2
    exit 1
}
[[ "$timestamp" =~ ^[0-9]+$ ]] || { printf 'ONEUI_TIMESTAMP sayi olmali: %s\n' "$timestamp" >&2; exit 2; }

if [[ -n "${ONEUI_IMAGE_DIR:-}" ]]; then
    output_dir=$ONEUI_IMAGE_DIR
    oneui_check_image_dir "$output_dir"
    own_set=0
else
    output_dir=$(oneui_new_image_dir "${ONEUI_OUT:-$repo_root/out/rom/images}" "$name")
    own_set=1
fi
output_img=$output_dir/$name.img
[[ ! -e "$output_img" && ! -L "$output_img" && ! -e "$output_img.partial" && ! -L "$output_img.partial" ]] || {
    printf 'Image already exists: %s\n' "$output_img" >&2
    exit 1
}
run_work=$(mktemp -d -- "$work_root/.repack-$name-XXXXXXXX")
prog_pid=''
cleanup() {
    if [[ -n "$prog_pid" ]]; then kill "$prog_pid" 2>/dev/null || true; fi
    rm -rf -- "$run_work"
}
trap cleanup EXIT
build_dir="$run_work/tree"

# Check the original tree before debloat intentionally removes entries.
# ONEUI_FAST=1: teşhis imajı -> tam ağaç kontrolünü atla, hızlı lz4.
if [[ -z "${ONEUI_FAST:-}" ]]; then
    python3 "$script_dir/meta_check.py" "$meta_dir" "$name" --root "$source_dir"
else
    compression=${ONEUI_Z:-lz4}
fi

source "$script_dir/ilerleme.sh"
ilog "PAKET: $name başladı (sıkıştırma: $compression)"
ipct 5 "$name: ağaç kopyalanıyor"
mkdir "$build_dir"
cp -a --preserve=all "$source_dir/." "$build_dir/"

while IFS= read -r path || [[ -n "$path" ]]; do
    [[ -z "$path" || "$path" == \#* ]] && continue
    [[ "$path" != /* && "$path" != *$'\t'* && "$path" != *$'\r'* ]] || {
        printf 'Gecersiz debloat yolu: %s\n' "$path" >&2
        exit 1
    }
    clean_path=${path#./}
    [[ -n "$clean_path" && "$clean_path" != . && "$clean_path" != *"../"* && "$clean_path" != .. && "$clean_path" != */.. ]] || {
        printf 'Guvenli olmayan debloat yolu: %s\n' "$path" >&2
        exit 1
    }
    rm -rf -- "$build_dir/$clean_path"
done < "$debloat_file"

ipct 15 "$name: ROM düzeltmeleri uygulanıyor"
# ROM: bake the takeover fixes into the copy (source tree stays pristine for meta_check).
if [[ -n "${ONEUI_BAKE:-}" ]]; then bash "$ONEUI_BAKE" "$name" "$build_dir"; fi

# İmajı önce WSL diskinde üret (/mnt/* yazımı yavaş), sonra tek seferde kopyala.
tmp_img=$run_work/$name.img
# Ubuntu's erofs-utils is built without Android support (no --fs-config-file).
# The work tree was extracted as root with --preserve --xattrs, so uid/gid/mode,
# security.selinux and security.capability are already on disk and mkfs.erofs
# copies them as-is. Use the fs_config file only when this mkfs.erofs supports it.
meta_opts=()
if mkfs.erofs --help 2>&1 | grep -q -- '--fs-config-file'; then
    meta_opts=(--fs-config-file="$meta_dir/${name}_fs_config" --file-contexts="$meta_dir/${name}_file_contexts")
fi
# WSL: memory=6GB, processors=12. 6 worker güvenli; OOM olursa ONEUI_WORKERS=2 verin.
# Yüzde: imajın büyümesi / ağaç boyutunun ~%55'i (lz4 oranı tahmini).
exp=$(( $(du -sb "$build_dir" | cut -f1) * 55 / 100 ))
( while sleep 2; do [[ -f "$tmp_img" ]] || continue; s=$(stat -c%s "$tmp_img"); p=$(( 20 + s*75/exp )); ((p>95)) && p=95; ipct $p "$name: erofs sıkıştırılıyor $((s/1048576)) MB"; done ) &
prog_pid=$!
if [[ -n "${ONEUI_EXT4:-}" ]]; then
    # ext4 (yazılabilir, geliştirme): ağaç + %6 + 64 MB boş pay; sahiplik/mod/xattr diskten kopyalanır
    sz=$(( ($(du -sb "$build_dir" | cut -f1) * 106 / 100 + 64*1048576) / 4096 ))
    ipct 30 "$name: ext4 oluşturuluyor ($((sz*4/1024)) MB)"
    mke2fs -q -t ext4 -b 4096 -L "$name" -O ^metadata_csum_seed,^orphan_file,^64bit -E root_owner=0:0 -J size=16 -m 0 -I 256 -d "$build_dir" "$tmp_img" "$sz"
    e2fsck -fy "$tmp_img" >/dev/null 2>&1 || true
else
mkfs.erofs \
    --workers="${ONEUI_WORKERS:-6}" \
    -z "$compression" \
    -T "$timestamp" \
    --mount-point="$mount_point" \
    "${meta_opts[@]}" \
    "$tmp_img" "$build_dir"
fi
kill $prog_pid 2>/dev/null || true
wait "$prog_pid" 2>/dev/null || true
prog_pid=''
ipct 97 "$name: D: diskine kopyalanıyor"
cp -- "$tmp_img" "$output_img.partial"
mv -T -n -- "$output_img.partial" "$output_img"
[[ ! -e "$output_img.partial" ]]
ipct 100 "$name: paket hazır"
ilog "PAKET: $name hazır ($(( $(stat -c%s "$output_img")/1048576 )) MB)"

printf 'Olusturuldu: %s (%s)\n' "$output_img" "$compression"
ONEUI_OUT="$output_dir" python3 "$script_dir/size_check.py"
if (( own_set )); then
    oneui_finish_image_dir "$output_dir" "$name.img"
fi
