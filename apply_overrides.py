import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
ov_path = os.path.join(here, "overrides.json")
data_path = os.path.join(here, "data.json")

if not os.path.exists(ov_path):
    print("no overrides.json, skip")
    sys.exit(0)

ov = json.load(open(ov_path, encoding="utf-8"))
d = json.load(open(data_path, encoding="utf-8"))

def apply(items, table):
    n = 0
    for it in items:
        key = it.get("slug") or it.get("id")
        patch = table.get(key)
        if isinstance(patch, dict) and patch:
            it.update(patch)
            n += 1
    return n

c = apply(d.get("cookies", []), ov.get("cookies", {}))
t = apply(d.get("teams", []), ov.get("teams", {}))
p = apply(d.get("pets", []), ov.get("pets", {}))

json.dump(d, open(data_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("applied overrides: cookies=%d teams=%d pets=%d" % (c, t, p))
