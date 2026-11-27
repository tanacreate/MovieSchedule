#!/usr/bin/env python3
"""映画.com の劇場ページから上映スケジュールを取り、都道府県ごとの JSON に落とす。

出力は data/sched/<都道府県コード>.json:

  {"v":1,"built":"YYYY-MM-DD","th":{
     "<劇場ID>":{"n":館名,"a":住所,"fmt":[上映形式,...],
                 "f":[[題名,上映時間,評点,公開日],...],
                 "s":[[作品の番号,YYYYMMDD,開始分,終了分,形式の番号,推定か],...]}}}

映画.com は1日の最後の回にだけ終了時刻を出す。終了−開始で1枠の長さ（予告込み）
が分かるので、同じ日の他の回にも同じ長さを当てる。長さが取れない日は
上映時間+15分で見積もり、その回には est=1 を立てる。
"""
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "data", "sched")
THEATERS = os.path.join(HERE, "theaters.json")

UA = "Mozilla/5.0 (compatible; cinema-schedule/1.0)"
PAUSE = 0.25
TIMEOUT = 25
RETRIES = 2

RE_SECTION = re.compile(r'<section id="m\d+"(.*?)</section>', re.S)
RE_TITLE = re.compile(r'data-title="([^"]*)"')
RE_RATING = re.compile(r'<span class="rating-star[^"]*">([^<]*)</span>', re.S)
RE_DATA = re.compile(r'<p class="data">(.*?)</p>', re.S)
RE_RUNTIME = re.compile(r"(\d+)\s*分")
RE_OPENED = re.compile(r"((?:\d{4}年)?\d{1,2}月\d{1,2}日)公開")
RE_SCHED = re.compile(r'<div class="movie-schedule"(.*?)</table>', re.S)
RE_TYPE = re.compile(r'<div class="movie-type">(.*?)</div>', re.S)
RE_CELL = re.compile(r'<td[^>]*data-date="(\d{8})"[^>]*>(.*?)</td>', re.S)
RE_DATEHEAD = re.compile(r'<p class="date">.*?</p>', re.S)
RE_ENTRY = re.compile(
    r"<(?:a|span)[^>]*>\s*(\d{1,2}):(\d{2})\s*"
    r"(?:<small>\s*[~～]?\s*(\d{1,2}):(\d{2})\s*</small>)?\s*</(?:a|span)>",
    re.S,
)
RE_TAG = re.compile(r"<[^>]+>")
RE_WS = re.compile(r"\s+")
RE_EIGA = re.compile(r"/theater/(\d+)/\d+/(\d+)/")


def dec(s):
    """タグを落として実体参照を戻し、空白を1つにまとめる。"""
    if not s:
        return ""
    return RE_WS.sub(" ", html.unescape(RE_TAG.sub("", s))).strip()


def fetch(url):
    last = None
    for attempt in range(RETRIES):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept-Language": "ja"}
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            last = e
            time.sleep(0.8 * (attempt + 1))
    print("  miss: %s (%s)" % (url, last), file=sys.stderr)
    return None


def parse_theater(page):
    """1つの劇場ページから fmt / f / s を作る。上映が無ければ None。"""
    fmts = [""]
    films = []
    shows = []

    for sec in RE_SECTION.finditer(page):
        whole = sec.group(0)
        body = sec.group(1)

        tm = RE_TITLE.search(whole)
        if not tm:
            continue
        title = html.unescape(tm.group(1))

        rating = 0.0
        rm = RE_RATING.search(body)
        if rm:
            try:
                rating = float(dec(rm.group(1)))
            except ValueError:
                rating = 0.0

        runtime, opened = 0, ""
        dm = RE_DATA.search(body)
        if dm:
            dtxt = dec(dm.group(1))
            rr = RE_RUNTIME.search(dtxt)
            if rr:
                runtime = int(rr.group(1))
            oo = RE_OPENED.search(dtxt)
            if oo:
                opened = oo.group(1) + "公開"

        fi = len(films)
        films.append([title, runtime, rating, opened])
        any_show = False

        for sm in RE_SCHED.finditer(body):
            sched = sm.group(1)
            fmt = ""
            fm = RE_TYPE.search(sched)
            if fm:
                fmt = dec(fm.group(1))
            if fmt not in fmts:
                fmts.append(fmt)
            fidx = fmts.index(fmt)

            for cm in RE_CELL.finditer(sched):
                ymd = cm.group(1)
                cell = RE_DATEHEAD.sub("", cm.group(2))

                starts = []
                end_min = -1
                for em in RE_ENTRY.finditer(cell):
                    starts.append(int(em.group(1)) * 60 + int(em.group(2)))
                    if em.group(3):
                        end_min = int(em.group(3)) * 60 + int(em.group(4))
                if not starts:
                    continue

                last = starts[-1]
                slot = -1
                if end_min >= 0:
                    e = end_min
                    if e < last:        # 日またぎ
                        e += 1440
                    slot = e - last
                est = 0
                if slot <= 0 or slot > 400:
                    slot = (runtime if runtime > 0 else 110) + 15
                    est = 1

                for s in starts:
                    shows.append([fi, int(ymd), s, s + slot, fidx, est])
                    any_show = True

        if not any_show:
            films.pop()

    if not shows:
        return None
    return {"fmt": fmts, "f": films, "s": shows}


def main():
    with open(THEATERS, encoding="utf-8") as f:
        directory = json.load(f)

    by_pref = {}
    for e in directory.get("list", []):
        m = RE_EIGA.search(str(e[5]) if len(e) > 5 else "")
        if not m:
            continue
        by_pref.setdefault(m.group(1), []).append(
            {"id": m.group(2), "url": e[5], "name": e[0], "addr": e[3]}
        )

    os.makedirs(OUT_DIR, exist_ok=True)
    today = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=9))
    ).strftime("%Y-%m-%d")

    only = set(a for a in sys.argv[1:] if a.isdigit())   # 試すとき用: python scrape.py 26
    codes = [c for c in sorted(by_pref) if not only or c in only]

    files, grand_total, grand_theaters = 0, 0, 0
    for code in codes:
        th_out = {}
        ok, total = 0, 0
        for t in by_pref[code]:
            page = fetch(t["url"])
            time.sleep(PAUSE)
            if not page:
                continue
            parsed = parse_theater(page)
            if not parsed:
                continue
            th_out[t["id"]] = {
                "n": t["name"],
                "a": t["addr"],
                "fmt": parsed["fmt"],
                "f": parsed["f"],
                "s": parsed["s"],
            }
            ok += 1
            total += len(parsed["s"])

        if not th_out:
            print("%s: 0/%d theaters — file left alone" % (code, len(by_pref[code])))
            continue

        path = os.path.join(OUT_DIR, code + ".json")
        blob = json.dumps(
            {"v": 1, "built": today, "th": th_out},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(blob)
        files += 1
        grand_total += total
        grand_theaters += ok
        print(
            "%s: %d/%d theaters, %d showings, %d KB"
            % (code, ok, len(by_pref[code]), total, len(blob.encode("utf-8")) // 1024)
        )

    print("")
    if only:                     # 一部だけ試したときは合格判定をしない
        print("PARTIAL: %d files, %d theaters, %d showings"
              % (files, grand_theaters, grand_total))
        return 0
    if files < 5 or grand_total < 10000:
        print(
            "REFRESH FAILED: %d files, %d theaters, %d showings"
            % (files, grand_theaters, grand_total)
        )
        return 1
    print(
        "REFRESH OK: %d files, %d theaters, %d showings"
        % (files, grand_theaters, grand_total)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
