"""Make Samsung's plat_sepolicy.cil class/permission declarations match the
onyx (Infinity X) platform's, so onyx vendor_sepolicy.cil (which uses the newer
'nlmsg' permissions etc.) compiles against it.  usage: patch_sepolicy_classes.py <samsung.cil> <onyx_classes.txt> <out.cil>"""
import re, sys
src, ref, out = sys.argv[1:4]
want = {}
caps = []
for l in open(ref, encoding="utf-8"):
    l = l.strip()
    m = re.match(r"\((class|common) (\S+) ", l)
    if m: want[(m.group(1), m.group(2))] = l
    elif l.startswith("(policycap "): caps.append(l)
t = open(src, encoding="utf-8").read().split("\n")
n = 0; have_caps = set()
for i, l in enumerate(t):
    m = re.match(r"\((class|common) (\S+) ", l)
    if m and (m.group(1), m.group(2)) in want and want[(m.group(1), m.group(2))] != l.strip():
        old = set(re.findall(r"\w+", l)); new = set(re.findall(r"\w+", want[(m.group(1), m.group(2))]))
        if not old <= new: sys.exit("FATAL: onyx drops permissions from %s" % m.group(2))
        t[i] = want[(m.group(1), m.group(2))]; n += 1
    if l.startswith("(policycap "): have_caps.add(l.strip())
added = [c for c in caps if c not in have_caps]
last = max(i for i, l in enumerate(t) if l.startswith("(policycap "))
t[last + 1:last + 1] = added
open(out, "w", encoding="utf-8", newline="\n").write("\n".join(t))
print("classes updated: %d, policycaps added: %d" % (n, len(added)))
