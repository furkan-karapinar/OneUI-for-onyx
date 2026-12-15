#!/usr/bin/env python3
"""Suppress only the SDHMS default policy parse dialog in decompiled M.smali."""

import argparse
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    anchor = re.compile(
        r'(    const-string p2, "Fails to parse DEFAULT policy XML\."\n'
        r'(?:[ \t]*\n|    \.line \d+\n)*'
        r'    invoke-static \{v0, p2\}, LU1/C;->b\(Ljava/lang/String;Ljava/lang/String;\)V\n)'
        r'((?:[ \t]*\n|    \.line \d+\n)*    :goto_6d\n    if-eqz p2, :cond_7e\n)'
    )
    if ".class " not in source or "Lcom/sec/android/sdhms/settings/M;" not in source.splitlines()[0]:
        parser.exit(1, "expected com.sec.android.sdhms.settings.M\n")
    patched, count = anchor.subn(r"\1\n    const/4 p2, 0x0\n\2", source)
    if count != 1:
        parser.exit(1, f"expected one DEFAULT policy warning path, found {count}\n")
    args.output.write_text(patched, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
