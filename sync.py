#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""姜饼人放置大战争 · 图鉴数据同步
抓 cookieruncrumbles.com 的饼干 / 队伍 / 宠物，输出 data.json。
本地：python sync.py --proxy http://127.0.0.1:10808
"""
import argparse, json, os, re, ssl, time, urllib.request, concurrent.futures

from lxml import html as LH

try:
    from opencc import OpenCC
    _cc = OpenCC("t2s")
    def s2s(x): return _cc.convert(x) if isinstance(x, str) else x
except ImportError:
    def s2s(x): return x

ORIGIN = "https://www.cookieruncrumbles.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CAT = {"dungeons": "副本", "guild-conquest": "公会讨伐战", "pvp": "竞技场", "bosses": "头目战", "story": "主线"}


def opener_for(proxy=None):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    hs = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy:
        hs.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*hs)


def fetch(op, path, retry=3):
    url = path if path.startswith("http") else ORIGIN + path
    err = None
    for _ in range(retry):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ORIGIN + "/zh-tw/"})
            return op.open(req, timeout=60).read().decode("utf-8", "ignore")
        except Exception as e:
            err = e
            time.sleep(2)
    raise RuntimeError("fetch failed %s: %s" % (url, err))


def txt(n): return re.sub(r"\s+", " ", n.text_content()).strip()


def parse_cookie(html, slug):
    d = LH.fromstring(html)
    h1 = d.xpath("//h1")
    tax = [txt(li) for li in d.xpath('//ul[contains(@class,"taxonomy")]/li')]
    rarity, element, role = (tax + ["", "", ""])[:3]
    tier = (d.xpath('//a[contains(@class,"__rank")]/@data-rank') or [""])[0]
    portrait = (d.xpath('//img[contains(@class,"portrait")]/@src') or [""])[0]
    m = re.search(r"/images/cookies/([^./]+)\.", portrait)
    sm = d.xpath('//p[contains(@class,"direct-answer")] | //p[contains(@class,"__summary")]')
    summary = re.split(r"資料截至|最后更新|最後更新|資料截止", txt(sm[0]))[0].strip() if sm else ""

    runes = []
    for li in d.xpath('//ol[contains(@class,"runeList")]/li'):
        h3, ps = li.xpath(".//h3"), li.xpath(".//p")
        runes.append({"name": txt(h3[0]) if h3 else "", "desc": txt(ps[0]) if ps else ""})

    stats = {}
    for dl in d.xpath('//section[@id="base-stats"]//dl[contains(@class,"stats")]'):
        for div in dl.xpath("./div"):
            dt, dd = div.xpath("./dt"), div.xpath("./dd")
            if dt and dd: stats[txt(dt[0])] = txt(dd[0])
    ver = (d.xpath('//section[@id="base-stats"]//p[contains(@class,"source")]/text()') or [""])[0]
    ver = ver.replace("遊戲資料版本", "").strip()

    skills = []
    for li in d.xpath('//section[@id="skills"]//li[contains(@class,"__skill")]'):
        h3 = li.xpath(".//h3")
        desc = li.xpath('.//p[contains(@class,"skillDescription")]')
        metrics = []
        for div in li.xpath('.//dl[contains(@class,"metricRows")]/div'):
            dt, dd = div.xpath("./dt"), div.xpath("./dd")
            if dt and dd: metrics.append({"k": s2s(txt(dt[0])), "v": s2s(txt(dd[0]))})
        skills.append({"name": s2s(txt(h3[0])) if h3 else "", "desc": s2s(txt(desc[0])) if desc else "", "metrics": metrics})

    give, receive, buffs = [], [], []
    for dl in d.xpath('//section[@id="combat-profile"]//dl[contains(@class,"combatList")]'):
        for div in dl.xpath("./div"):
            dt = div.xpath("./dt")
            if not dt: continue
            label = txt(dt[0])
            vals = [txt(li) for li in div.xpath(".//ul//li")]
            if label in ("給予", "给予"): give = [s2s(v) for v in vals if v]
            elif label == "接收": receive = [s2s(v) for v in vals if v]
            elif label == "增益效果": buffs = [s2s(txt(x)) for x in div.xpath(".//dd//span") if txt(x)]

    return {"slug": slug, "id": m.group(1) if m else "", "name": s2s(txt(h1[0])) if h1 else slug,
            "rarity": s2s(rarity), "element": s2s(element), "role": s2s(role), "tier": s2s(tier),
            "summary": s2s(summary),
            "runes": [{"name": s2s(r["name"]), "desc": s2s(r["desc"])} for r in runes],
            "stats": {s2s(k): s2s(v) for k, v in stats.items()}, "version": ver,
            "skills": skills, "give": give, "receive": receive, "buffs": buffs}


def flight(html):
    parts = re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html, re.S)
    return "".join(parts)


def unesc(s):
    return (s.replace("\\\\", "\x00").replace('\\"', '"').replace("\\n", "\n")
             .replace("\\u0026", "&").replace("\\u003c", "<").replace("\\u003e", ">")
             .replace("\\u003d", "=").replace("\x00", "\\"))


def bracket(text, start):
    depth = in_str = esc = 0
    for k in range(start, len(text)):
        c = text[k]
        if in_str:
            if esc: esc = 0
            elif c == "\\": esc = 1
            elif c == '"': in_str = 0
            continue
        if c == '"': in_str = 1
        elif c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return text[start:k + 1]
    return None


def parse_teams(html):
    t = unesc(flight(html))
    i = t.find('{"teams":[')
    if i < 0:
        j = t.find('"teams":[')
        i = t.rfind("{", 0, j) if j >= 0 else -1
    if i < 0: raise RuntimeError("队伍数据没找到，原站结构可能变了")
    seg = bracket(t, i)
    if not seg: raise RuntimeError("队伍数据解析失败")
    return json.loads(seg)["teams"]


def parse_i18n(raw):
    dec = json.JSONDecoder()
    for m in list(re.finditer(r'\{\\"', raw))[:400]:
        tail = raw[m.start():m.start() + 3000000]
        t = tail.replace("\\\\\\\\", "\x00").replace("\\\\", "\x00")
        t = t.replace('\\"', '"').replace("\\n", " ").replace("\\t", " ")
        t = re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), t)
        t = t.replace("\x00", "\\")
        try:
            obj, _ = dec.raw_decode(t)
        except Exception:
            continue
        if isinstance(obj, dict) and len(obj) > 200:
            return obj
    return {}


def parse_pets(html):
    d = LH.fromstring(html)
    out = []
    for art in d.xpath('//article[contains(@class,"pet-card")]'):
        h3 = art.xpath(".//h3")
        rar = art.xpath('./div[contains(@class,"entity-card__copy")]/span')
        out.append({"id": art.get("id"),
                    "name": s2s(txt(h3[0])) if h3 else art.get("id"),
                    "rarity": txt(rar[0]) if rar else "",
                    "effects": [s2s(txt(li)) for li in art.xpath('.//div[contains(@class,"pet-card__effects")]//li')]})
    return out


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--out", default=os.path.join(here, "data.json"))
    ap.add_argument("--proxy", default=os.environ.get("HTTP_PROXY", ""))
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    op = opener_for(a.proxy or None)

    print("· 列表页")
    slugs = sorted(set(re.findall(r'/zh-tw/cookies/([a-z0-9\-]+)/"', fetch(op, "/zh-tw/cookies/"))))
    print("  %d 只饼干" % len(slugs))

    print("· 详情页")
    pages = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(fetch, op, "/zh-tw/cookies/%s/" % s): s for s in slugs}
        for f in concurrent.futures.as_completed(futs):
            s = futs[f]
            try: pages[s] = f.result()
            except Exception as e: print("  跳过 %s: %s" % (s, e))
    cookies = [parse_cookie(pages[s], s) for s in slugs if s in pages]

    print("· 队伍页")
    th = fetch(op, "/zh-tw/teams/")
    raw = parse_teams(th)
    zh = parse_i18n(th)
    print("  %d 套队伍 / 字典 %d 条" % (len(raw), len(zh)))

    print("· 宠物页")
    pets = parse_pets(fetch(op, "/zh-tw/pets/"))
    print("  %d 只宠物" % len(pets))

    byid = {c["id"]: c for c in cookies if c["id"]}
    teams = []
    for tm in raw:
        teams.append({"id": tm["id"], "cat": tm.get("category", ""),
                      "catName": CAT.get(tm.get("category", ""), tm.get("category", "")),
                      "name": s2s(zh.get(tm.get("name", ""), tm.get("name", ""))),
                      "kicker": s2s(zh.get(tm.get("kicker", ""), tm.get("kicker", ""))),
                      "desc": s2s(zh.get(tm.get("description", ""), "")),
                      "slugs": [byid[c]["slug"] for c in tm.get("cookies", []) if c in byid],
                      "pets": tm.get("pets", []), "updated": tm.get("updatedAt", "")})
    pmap = {p["id"]: p for p in pets}
    for tm in teams:
        tm["petInfo"] = [dict(pmap.get(pid, {"name": pid, "rarity": "", "effects": []}), id=pid) for pid in tm["pets"]]
    for c in cookies:
        c["teamIds"] = [t["id"] for t in teams if c["slug"] in t["slugs"]]

    data = {"generated": time.strftime("%Y-%m-%d"), "date": time.strftime("%Y-%m-%d"),
            "source": "cookieruncrumbles.com", "cookies": cookies, "teams": teams, "pets": pets}
    json.dump(data, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("✓ %s: %d 饼干 / %d 队伍 / %d 宠物 / %d KB" % (a.out, len(cookies), len(teams), len(pets), round(os.path.getsize(a.out) / 1024)))


if __name__ == "__main__":
    main()
