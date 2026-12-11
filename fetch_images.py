import json, os, ssl, sys, time, urllib.request

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "img")
ORIGIN = "https://www.cookieruncrumbles.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))

data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
os.makedirs(OUT, exist_ok=True)

jobs = []
for c in data.get("cookies", []):
    if c.get("id"):
        jobs.append(("cookie_%s.webp" % c["id"], "%s/images/cookies/%s.webp" % (ORIGIN, c["id"])))
for p in data.get("pets", []):
    if p.get("id"):
        jobs.append(("pet_%s.webp" % p["id"], "%s/images/pets/%s.webp" % (ORIGIN, p["id"])))

added = 0
for name, url in jobs:
    path = os.path.join(OUT, name)
    if os.path.exists(path) and os.path.getsize(path) > 500:
        continue
    ok = False
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ORIGIN + "/zh-tw/"})
            raw = op.open(req, timeout=45).read()
            if len(raw) < 500:
                raise ValueError("too small")
            open(os.path.join(HERE, "_raw.webp"), "wb").write(raw)
            im = Image.open(os.path.join(HERE, "_raw.webp")).convert("RGBA")
            im.thumbnail((192, 192), Image.LANCZOS)
            im.save(path, "WEBP", quality=86, method=6)
            added += 1
            ok = True
            break
        except Exception as e:
            err = e
            time.sleep(1)
    if not ok:
        print("skip %s: %s" % (name, err))

if os.path.exists(os.path.join(HERE, "_raw.webp")):
    os.remove(os.path.join(HERE, "_raw.webp"))
print("images total %d, new %d" % (len(os.listdir(OUT)), added))
