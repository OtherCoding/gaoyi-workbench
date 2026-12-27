#!/usr/bin/env python3
# tools/bili_chapters.py — 拉取一数视频的「视频看点」（B 站章节），给《必修一通关手册》写 moments / ts 用。
#
#   python3 -I tools/bili_chapters.py            # course.json 里全部视频（主讲 + 加餐），结果缓存在 .cache/bili_yishu/
#   python3 -I tools/bili_chapters.py BVxxxx     # 只看指定视频
#   python3 -I tools/bili_chapters.py --json     # 机器可读输出
#
# 只调用公开接口（view / player/v2），不登录、不带账号；buvid3/4 是匿名设备标识，每次现取。
# 下载的 JSON 是不可信数据：只放在 .cache/bili_yishu/，由本脚本以 -I 方式解析，脚本本身放在 tools/。
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COURSE = os.path.join(ROOT, "资料库", "数学", "必修一通关手册", "src", "data", "course.json")
CACHE = os.path.join(ROOT, ".cache", "bili_yishu")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(url, cookie=""):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/", "Cookie": cookie})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8")


def spi():
    d = json.loads(get("https://api.bilibili.com/x/frontend/finger/spi"))["data"]
    return f"buvid3={d['b_3']}; buvid4={d['b_4']}"


def cached(path, fetch):
    if os.path.exists(path) and os.path.getsize(path) > 200:
        return json.load(open(path, encoding="utf-8"))
    d = fetch()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    time.sleep(0.4)
    return d


def chapters(bvid, cookie):
    view = cached(os.path.join(CACHE, f"{bvid}.json"), lambda: json.loads(get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")))
    data = view.get("data") or {}
    cid = data.get("cid")
    out = {"bvid": bvid, "title": data.get("title"), "duration": data.get("duration"), "pages": len(data.get("pages") or []), "view_points": []}
    if cid:
        pl = cached(os.path.join(CACHE, f"{bvid}_player.json"), lambda: json.loads(get(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}", cookie)))
        out["view_points"] = [{"from": int(x.get("from") or 0), "to": int(x.get("to") or 0), "label": x.get("content") or ""} for x in ((pl.get("data") or {}).get("view_points") or [])]
    return out


def mmss(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    os.makedirs(CACHE, exist_ok=True)
    cookie = spi()
    if args:
        items = [(None, b) for b in args]
    else:
        course = json.load(open(COURSE, encoding="utf-8"))
        items = []
        for m in course.get("lessons", []):
            if m.get("bvid"):
                items.append((m.get("n"), m["bvid"]))
            for v in m.get("extra") or []:
                items.append((m.get("n"), v["bvid"]))
    results = []
    for n, bvid in items:
        try:
            r = chapters(bvid, cookie)
        except Exception as e:  # 网络不通时记录原因，不中断
            r = {"bvid": bvid, "title": None, "duration": None, "pages": 0, "view_points": [], "error": str(e)}
        r["lesson"] = n
        results.append(r)
        if not as_json:
            tag = f"L{n:02d}" if n is not None else "    "
            if r.get("error"):
                print(f"{tag} {bvid} ✗ {r['error']}")
                continue
            print(f"{tag} {bvid} 「{r['title']}」 {mmss(r['duration'])} 章节 {len(r['view_points'])} 个")
            for x in r["view_points"]:
                print(f"        {mmss(x['from'])}–{mmss(x['to'])} {x['label']}")
    if as_json:
        json.dump(results, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
