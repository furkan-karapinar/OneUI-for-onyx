#!/usr/bin/env python3
"""Validate unpack.sh metadata before building an EROFS image."""

import argparse
import os
from pathlib import Path
import re
import sys


def fs_path(line, name):
    fields = line.split()
    if len(fields) not in (4, 5):
        raise ValueError("expected path uid gid mode [capabilities=0x...]")
    path, uid, gid, mode = fields[:4]
    parts = path.split("/")
    if name != "system" or path != "/":
        if (name != "system" and parts[0] != name) or any(p in ("", ".", "..") for p in parts):
            raise ValueError(f"invalid path: {path}")
    if not re.fullmatch("[0-9]+", uid):
        raise ValueError("invalid uid")
    if not re.fullmatch("[0-9]+", gid):
        raise ValueError("invalid gid")
    if not re.fullmatch("[0-7]{3,4}", mode):
        raise ValueError("invalid mode")
    if len(fields) == 5 and not re.fullmatch(r"capabilities=0x[0-9a-fA-F]{1,16}", fields[4]):
        raise ValueError("invalid capabilities")
    return path


def check_context(line):
    fields = line.rsplit(None, 1)
    if len(fields) != 2 or not re.fullmatch(r"u:object_r:[A-Za-z0-9_]+:s0", fields[1]):
        raise ValueError("invalid SELinux context")
    pattern = fields[0]
    if not re.fullmatch(r"\^(?:\\.|[^\s\\])+\$", pattern):
        raise ValueError("expected ^...$")
    try:
        re.compile(pattern)
    except (re.error, OverflowError, RecursionError) as exc:
        raise ValueError(f"invalid regex: {exc}") from exc


def disk_paths(root, name):
    def fail(error):
        raise error

    yield "/" if name == "system" else name
    prefix = "" if name == "system" else f"{name}/"
    for current, dirs, files in os.walk(root, onerror=fail):
        relative = Path(current).relative_to(root)
        for entry in sorted(dirs + files):
            yield prefix + (relative / entry).as_posix()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("meta_dir", type=Path)
    parser.add_argument("name")
    parser.add_argument("--root", type=Path)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        parser.error("invalid image name")

    fs = args.meta_dir / f"{args.name}_fs_config"
    contexts = args.meta_dir / f"{args.name}_file_contexts"
    paths = {}
    counts = {}
    errors = []
    for source in (fs, contexts):
        count = 0
        try:
            with source.open("rb") as stream:
                for count, raw in enumerate(stream, 1):
                    try:
                        line = raw.decode("utf-8").strip()
                        if source == fs:
                            path = fs_path(line, args.name)
                            if path in paths:
                                raise ValueError(f"duplicate path: {path} (line {paths[path]})")
                            paths[path] = count
                        else:
                            check_context(line)
                    except ValueError as exc:
                        errors.append(f"{source.name}:{count}: {exc}")
                        if len(errors) == 20:
                            break
            if not count:
                errors.append(f"{source.name}:1: empty file")
        except OSError as exc:
            errors.append(str(exc))
        counts[source] = count
        if len(errors) >= 20:
            break

    if args.root is not None and len(errors) < 20:
        try:
            for path in disk_paths(args.root, args.name):
                if paths.pop(path, None) is None:
                    errors.append(f"{fs.name}:EOF: missing entry: {path}")
                    if len(errors) == 20:
                        break
            for path, number in paths.items():
                if len(errors) == 20:
                    break
                errors.append(f"{fs.name}:{number}: missing on disk: {path}")
        except OSError as exc:
            errors.append(str(exc))

    if errors:
        print(*errors, sep="\n", file=sys.stderr)
        return 1
    print(f"OK: fs_config={counts[fs]}, file_contexts={counts[contexts]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
