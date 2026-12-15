#!/usr/bin/env bash
set -euo pipefail

if (($# < 1 || $# > 2)); then
    printf 'Kullanim: %s <system|product|system_ext> [kaynak.img]\n' "$0" >&2
    exit 2
fi

name=$1
case "$name" in
    system|product|system_ext) ;;
    *) printf 'Gecersiz image adi: %s\n' "$name" >&2; exit 2 ;;
esac

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd -- "$script_dir/.." && pwd)
work_root=${ONEUI_WORK:-${HOME:?HOME ayarlanmamis}/oneui-work}
input_dir=${ONEUI_INPUT_DIR:-$repo_root/work-in}
source_img=${2:-$input_dir/$name.img}
extract_dir=$work_root/$name
meta_dir=$work_root/meta

case "$work_root" in
    /mnt/*) printf 'ONEUI_WORK /mnt altinda olamaz: %s\n' "$work_root" >&2; exit 1 ;;
esac
[[ "$work_root" == /* ]] || { printf 'ONEUI_WORK mutlak bir yol olmali: %s\n' "$work_root" >&2; exit 1; }

if ((EUID != 0)); then
    command -v sudo >/dev/null 2>&1 || { printf 'Root yetkisi gerekli; sudo bulunamadi.\n' >&2; exit 1; }
    exec sudo --preserve-env=ONEUI_WORK,ONEUI_INPUT_DIR "$0" "$@"
fi

command -v fsck.erofs >/dev/null 2>&1 || { printf 'fsck.erofs bulunamadi.\n' >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { printf 'python3 bulunamadi.\n' >&2; exit 1; }
command -v getfattr >/dev/null 2>&1 || { printf 'getfattr bulunamadi; attr paketini kurun.\n' >&2; exit 1; }
[[ -f "$source_img" ]] || { printf 'Kaynak bulunamadi: %s\n' "$source_img" >&2; exit 1; }

fsck_help=$(fsck.erofs --help 2>&1 || true)
extract_opts=(--extract="$extract_dir")
grep -qE -- '--(\[no-\])?preserve' <<<"$fsck_help" || {
    printf 'fsck.erofs --preserve desteklemiyor; sahiplik korunmadan acma reddedildi.\n' >&2
    exit 1
}
grep -qE -- '--(\[no-\])?xattrs' <<<"$fsck_help" || {
    printf 'fsck.erofs --xattrs desteklemiyor; xattr korunmadan acma reddedildi.\n' >&2
    exit 1
}
extract_opts+=(--preserve --xattrs)

mkdir -p "$work_root" "$meta_dir"
rm -rf -- "$extract_dir"
mkdir -p "$extract_dir"
fsck.erofs "${extract_opts[@]}" "$source_img"

python3 - "$name" "$extract_dir" "$meta_dir" <<'PY'
import os
import re
import stat
import subprocess
import sys

name, root, meta = sys.argv[1:]
fs_config = os.path.join(meta, f"{name}_fs_config")
file_contexts = os.path.join(meta, f"{name}_file_contexts")

def rel_path(path):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if name == "system":
        return "/" if rel == "." else rel
    return name if rel == "." else f"{name}/{rel}"

def get_xattr(path, attribute):
    try:
        return subprocess.check_output(
            ["getfattr", "-h", "--only-values", "-n", attribute, path],
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return None

def capability(path):
    value = get_xattr(path, "security.capability")
    if not value or len(value) < 20:
        return None
    # vfs_cap_data: magic_etc, data[0].permitted, data[0].inheritable, data[1].permitted, data[1].inheritable
    # Android fs_config wants the 64-bit permitted mask: low word data[0], high word data[1].
    low = int.from_bytes(value[4:8], "little")
    high = int.from_bytes(value[12:16], "little")
    return f"0x{low | (high << 32):x}"

def selinux(path):
    value = get_xattr(path, "security.selinux")
    return value.decode("utf-8", "replace") if value else None

entries = [root]
for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
    entries.extend(os.path.join(current, item) for item in dirs)
    entries.extend(os.path.join(current, item) for item in files)
entries.sort(key=rel_path)

with open(fs_config, "w", encoding="utf-8", newline="\n") as output:
    for path in entries:
        info = os.lstat(path)
        mode = stat.S_IMODE(info.st_mode)
        line = f"{rel_path(path)} {info.st_uid} {info.st_gid} {mode:04o}"
        caps = capability(path)
        if caps:
            line += f" capabilities={caps}"
        output.write(line + "\n")

with open(file_contexts, "w", encoding="utf-8", newline="\n") as output:
    for path in entries:
        context = selinux(path)
        if context:
            absolute_path = "/" + rel_path(path).lstrip("/")
            output.write(f"^{re.escape(absolute_path)}$ {context}\n")
PY

printf 'Acildi: %s\nMetadata: %s\n' "$extract_dir" "$meta_dir"
