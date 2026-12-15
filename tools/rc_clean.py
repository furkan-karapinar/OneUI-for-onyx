#!/usr/bin/env python3
"""Comment out unsupported Android 16 init RC keywords in a staged system tree."""

import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import sys


# AOSP android16-release, init/builtins.cpp: GetBuiltinFunctionMap().
BUILTINS = frozenset("""
bootchart chmod chown class_reset class_restart class_start class_stop copy
copy_per_line domainname enable exec exec_background exec_start export hostname
ifup init_user0 insmod installkey interface_restart interface_start interface_stop
load_exports load_persist_props load_system_props loglevel mark_post_data mkdir
mount_all mount perform_apex_config umount umount_all update_linker_config
readahead restart restorecon restorecon_recursive rm rmdir setprop setrlimit start
stop swapon_all swapoff enter_default_mount_ns symlink sysclktz trigger
verity_update_state wait wait_for_prop write
""".split())

# AOSP android16-release, init/service_parser.cpp: GetParserMap().
SERVICE_OPTIONS = frozenset("""
capabilities class console critical disabled enter_namespace file gentle_kill
group interface ioprio keycodes memcg.limit_in_bytes memcg.limit_percent
memcg.limit_property memcg.soft_limit_in_bytes memcg.swappiness namespace oneshot
onrestart oom_score_adjust override priority reboot_on_failure restart_period
rlimit seclabel setenv shared_kallsyms shutdown sigstop socket stdio_to_kmsg
task_profiles timeout_period updatable user writepid
""".split())

SECTION_HEADERS = {"on", "service", "import"}
EARLY_EVENTS = {"early-init", "init"}

# Init starts comments only at token boundaries. Quoted text can span lines,
# and backslash-newline outside quotes consumes the following indentation.
LEXEME = re.compile(
    r'(?P<comment>#[^\n]*)|(?P<newline>\n)|[ \t\r]+|'
    r'(?P<word>(?:"[^"]*"|\\(?:\r?\n[ \t]*|[^\n]|$)|[^"\\ \t\r\n])+)'
)
WORD_PART = re.compile(r'"([^"]*)"|\\(\r?\n[ \t]*|.)|([^"\\]+)')
ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\r": ""}


@dataclass(frozen=True)
class Change:
    first_line: int
    last_line: int
    reason: str
    early_event: str | None


def word_value(word):
    parts = []
    for match in WORD_PART.finditer(word):
        quoted, escaped, literal = match.groups()
        if escaped is not None:
            if "\n" not in escaped:
                parts.append(ESCAPES.get(escaped, escaped))
        else:
            parts.append(quoted if quoted is not None else literal)
    return "".join(parts)


def statements(source):
    words = []
    line = 1
    first_line = 1
    position = 0
    while position < len(source):
        token = LEXEME.match(source, position)
        if token is None:
            raise ValueError(f"satır {line}: tamamlanmamış RC token'ı")
        position = token.end()
        if token.lastgroup == "newline":
            if words:
                yield first_line, line, words
                words = []
        elif token.lastgroup == "word":
            if not words:
                first_line = line
            words.append(word_value(token[0]))
        line += token[0].count("\n")
    if words:
        yield first_line, line, words


def find_changes(source, builtins, service_options):
    section = None
    early_event = None
    for first_line, last_line, words in statements(source):
        keyword = words[0]
        if keyword in SECTION_HEADERS:
            section = keyword
            early_event = (
                next((event for event in words[1:] if event in EARLY_EVENTS), None)
                if section == "on" else None
            )
            continue

        if section == "on" and keyword not in builtins:
            yield Change(first_line, last_line, f"bilinmeyen komut: {keyword}", early_event)
        elif section == "service":
            if keyword not in service_options:
                yield Change(first_line, last_line, f"bilinmeyen servis seçeneği: {keyword}", None)
            elif keyword == "onrestart" and len(words) > 1 and words[1] not in builtins:
                yield Change(first_line, last_line, f"bilinmeyen onrestart komutu: {words[1]}", None)


def comment_out(source, changes):
    lines = source.split("\n")
    for change in changes:
        for index in range(change.first_line - 1, change.last_line):
            line = lines[index]
            indentation = len(line) - len(line.lstrip(" \t"))
            lines[index] = line[:indentation] + "# xmos-removed: " + line[indentation:]
    return "\n".join(lines)


def read_init(path):
    data = path.read_bytes()
    if not data.startswith(b"\x7fELF") or not all(
        marker in data for marker in (b"selinux_setup\0", b"second_stage\0")
    ):
        raise ValueError(f"beklenen Android init ELF dosyası değil: {path}")
    return data


def present_keywords(data, candidates):
    # A parser table entry must have a NUL-terminated key in the binary.
    # Search for the terminator only, since compilers can merge string suffixes.
    return {keyword for keyword in candidates if keyword.encode("ascii") + b"\0" in data}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="system/etc/init içeren sistem ağacı")
    parser.add_argument("init_binary", type=Path, help="Infinity X /system/bin/init ELF dosyası")
    parser.add_argument("--dry-run", action="store_true", help="değişiklikleri yazmadan listele")
    args = parser.parse_args()

    try:
        init = read_init(args.init_binary)
        builtins = present_keywords(init, BUILTINS)
        service_options = present_keywords(init, SERVICE_OPTIONS)
        if not {"start", "setprop", "write"} <= builtins or not {"class", "user"} <= service_options:
            raise ValueError("init binary'sinde temel parser anahtarları bulunamadı")
        rc_root = args.root / "system" / "etc" / "init"
        if not rc_root.is_dir() or not rc_root.resolve().is_relative_to(args.root.resolve()):
            raise ValueError(f"sistem ağacında geçerli system/etc/init dizini yok: {rc_root}")
        files = sorted(path for path in rc_root.rglob("*.rc") if path.is_file() and not path.is_symlink())
        if not files:
            raise ValueError(f"RC dosyası bulunamadı: {rc_root}")

        plan = []
        for path in files:
            with path.open(encoding="utf-8", errors="surrogateescape", newline="") as handle:
                source = handle.read()
            try:
                changes = list(find_changes(source, builtins, service_options))
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            if changes:
                plan.append((path, source, changes))

        early_changes = []
        total_lines = 0
        print(f"Android 16 AOSP tabloları | init SHA-256: {hashlib.sha256(init).hexdigest()}")
        print(f"Init binary'sinde bulunan adaylar: {len(builtins)} komut, {len(service_options)} servis seçeneği.")
        print(f"Mod: {'dry-run' if args.dry_run else 'yerinde yazma'}")
        for path, source, changes in plan:
            if not args.dry_run:
                with path.open("r+", encoding="utf-8", errors="surrogateescape", newline="") as handle:
                    if handle.read() != source:
                        raise ValueError(f"taramadan sonra değişti: {path}")
                    handle.seek(0)
                    handle.write(comment_out(source, changes))
                    handle.truncate()

            name = path.relative_to(args.root).as_posix()
            line_count = 0
            for change in changes:
                line_count += change.last_line - change.first_line + 1
                location = f"{name}:{change.first_line}"
                if change.last_line > change.first_line:
                    location += f"-{change.last_line}"
                detail = f"{location}: {change.reason}"
                print(detail)
                if change.early_event:
                    early_changes.append(f"{change.early_event}: {detail}")
            print(f"{name}: {line_count} satır ({len(changes)} RC ifadesi)")
            total_lines += line_count

        print("\nKritik action değişiklikleri (early-init / init):")
        print("\n".join(early_changes) or "Yok.")
        print(f"\nToplam: {len(files)} dosya tarandı, {len(plan)} dosyada {total_lines} satır.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"rc_clean: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
