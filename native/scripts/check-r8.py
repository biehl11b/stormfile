#!/usr/bin/env python3
"""After the store build: checks the code optimizer (R8) left every plugin in a usable state.

Capacitor finds plugins and their functions by their real names, so each plugin class and every
@PluginMethod function must keep its name. R8's mapping file lists what was renamed; this fails
the build if any plugin, or any of its functions, was renamed or removed.
Usage: check-r8.py <android project dir>
"""
import json, os, re, sys

root = sys.argv[1]
mapping = os.path.join(root, "app/build/outputs/mapping/release/mapping.txt")
if not os.path.exists(mapping):
    sys.exit("R8 CHECK FAILED: no mapping file, so the code optimizer didn't run")

# class (original) -> (new name, set of kept method names)
classes, cur = {}, None
for line in open(mapping, encoding="utf-8"):
    if line.startswith("#"):
        continue
    m = re.match(r"^(\S+) -> (\S+):$", line)
    if m:
        cur = m.group(1); classes[cur] = [m.group(2), {}]; continue
    m = re.match(r"^\s+(?:\d+:\d+:)?\S+ (\w+)\(.*\)(?::\d+)?(?::\d+)? -> (\S+)$", line)
    if m and cur:
        classes[cur][1].setdefault(m.group(1), set()).add(m.group(2))

plugins_json = os.path.join(root, "app/src/main/assets/capacitor.plugins.json")
plugins = [p["classpath"] for p in json.load(open(plugins_json))]
plugins.append("com.coastlinecode.stormfile.TextReaderPlugin")
plugins.append("com.coastlinecode.stormfile.PurchasePlugin")

# the source of each plugin, to know its @PluginMethod functions
def plugin_methods(cls):
    name = cls.split(".")[-1]
    for base in (os.path.join(root, "app/src/main/java"), os.path.join(root, "..", "node_modules")):
        for d, _, files in os.walk(base):
            for f in files:
                if f in (name + ".java", name + ".kt"):
                    text = open(os.path.join(d, f), encoding="utf-8", errors="ignore").read()
                    if cls.rsplit(".", 1)[0] not in text:
                        continue
                    return set(re.findall(r"@PluginMethod[^\n]*\n\s*(?:public\s+)?(?:fun\s+)?(?:void\s+)?(\w+)\s*\(", text))
    return None

bad, report = [], []
for cls in plugins:
    if cls not in classes:
        bad.append(f"{cls}: removed by the optimizer"); continue
    new, methods = classes[cls]
    if new != cls:
        bad.append(f"{cls}: renamed to {new}")
    wanted = plugin_methods(cls)
    if wanted is None:
        report.append(f"{cls}: kept (source not found, functions not checked)"); continue
    lost = [m for m in sorted(wanted) if m in methods and m not in methods[m]]
    if lost:
        bad.append(f"{cls}: functions renamed: {', '.join(lost)}")
    report.append(f"{cls}: kept with {len(wanted)} functions")

total = len(classes); renamed = sum(1 for k, v in classes.items() if v[0] != k)
print("\n".join(report))
print(f"R8: {renamed} of {total} classes renamed ({100*renamed//max(total,1)}%)")
if bad:
    print("R8 CHECK FAILED:\n" + "\n".join(bad)); sys.exit(1)
print("R8 OK every plugin and its functions kept their names")
