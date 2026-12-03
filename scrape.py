#!/usr/bin/env python3
"""映画.com の劇場ページから上映スケジュールを取り、都道府県ごとの JSON に落とす。

出力は data/sched/<都道府県コード>.json:

  {"v":1,"built":"YYYY-MM-DD","th":{
     "<劇場ID>":{"n":館名,"a":住所,"fmt":[上映形式,...],
                 "f":[[題名,上映時間,0,公開日],...],   # 3つめは使っていない
                 "s":[[作品の番号,YYYYMMDD,開始分,終了分,形式の番号,推定か],...]}}}

映画.com は1日の最後の回にだけ終了時刻を出す。終了−開始で1枠の長さ（予告込み）
が分かるので、同じ日の他の回にも同じ長さを当てる。長さが取れない日は
上映時間+15分で見積もり、その回には est=1 を立てる。

ユナイテッド・シネマの館だけは、劇場の公式サイトから取る（下の UC_* を見よ）。
公式は全部の回に終了時刻を出すので、見積もり（est=1）が要らない。
恵比寿ガーデンシネマだけはページの作りが違うので、映画.com のままにしてある。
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


def fetch(url, enc="utf-8"):
    last = None
    for attempt in range(RETRIES):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept-Language": "ja"}
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read().decode(enc, "replace")
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            last = e
            time.sleep(0.8 * (attempt + 1))
    print("  miss: %s (%s)" % (url, last), file=sys.stderr)
    return None


# ---------------------------------------------------------------------------
# ユナイテッド・シネマ（公式サイト）
#
# 1日ぶんのページ /<劇場>/daily.php?date=YYYY-MM-DD が、全部の回に開始と
# 終了の両方を出している。カレンダーのリンクから「何日ぶん取れるか」が分かる
# （いまは8日）。文字コードは Shift_JIS。
# 公開日は週ページ print/weekly.php にしか出ないので、そちらも1回だけ読む。
# ---------------------------------------------------------------------------
UC_HOST = "https://www.unitedcinemas.jp/%s/"
UC_SKIP = {"yebisu"}          # 恵比寿だけページの作りが別物

RE_UC_SLUG = re.compile(r"unitedcinemas\.jp/([^/]+)/", re.I)
RE_UC_DATES = re.compile(r"daily\.php\?date=(\d{4}-\d{2}-\d{2})")
RE_UC_BLOCK = re.compile(
    r'<li class="clearfix[^"]*"\s*>(.*?)'
    r'(?=<li class="clearfix|</ul>\s*</div>\s*<div id="pageTop)', re.S)
RE_UC_TITLE = re.compile(r'<span class="movieTitle">\s*<a[^>]*>(.*?)</a>', re.S)
# 公式の「上映時間」は本編の尺ではなく予告込みの枠だった（57本を映画.comと
# 比べたところ全部大きく、中央値 +13分。枠の長さとぴったり一致する）。
# 尺としては使わず、他の館から来る数字に任せる。
RE_UC_SHOW = re.compile(
    r'<li class="startTime">\s*(\d{1,2}):(\d{2})\s*</li>\s*'
    r'<li class="endTime">\s*[~～〜]?\s*(\d{1,2}):(\d{2})\s*</li>', re.S)
RE_UC_WEEKROW = re.compile(r'<p class="movieName">(.*?)</p>(.*?)</th>', re.S)
RE_UC_WEEKOPEN = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2})[^公]{0,8}公開")

# 題名の末尾に付く上映形式。長いものから当てて、題名と形式に分ける。
UC_FORMATS = [
    "4DX SCREEN", "4DX2D", "4DX3D", "4DX", "IMAXレーザー/GT", "IMAXレーザー",
    "IMAX3D", "IMAX2D", "IMAX", "ScreenX", "SCREENX", "ULTRA 4DX",
    "Dolby Cinema", "ドルビーアトモス", "Dolby Atmos", "LIVE ZOUND", "ライブザウンド",
    "BESTIA", "爆音", "応援上映", "絶叫上映", "3D", "2D",
    "字幕版", "吹替版", "日本語字幕", "字幕", "吹替",
]


def uc_split_format(title):
    """「ゴジラ-0.0 4DX2D」→ ("ゴジラ-0.0", "4DX2D")。後ろから形式の語を剥がす。"""
    t = title.strip()
    found = []
    while True:
        for w in UC_FORMATS:
            for pat in ("（%s）" % w, "(%s)" % w, "【%s】" % w, "[%s]" % w, " %s" % w, w):
                if t.endswith(pat) and len(t) > len(pat):
                    t = t[:-len(pat)].strip("　 ・/|")
                    found.insert(0, w)
                    break
            else:
                continue
            break
        else:
            return t.strip(), " ".join(found)


def uc_day(page):
    """1日ぶんのページ → [(題名, 形式, [(開始分, 終了分), ...])]"""
    out = []
    i = page.find('<ul id="dailyList">')
    if i < 0:
        return out
    for m in RE_UC_BLOCK.finditer(page[i:]):
        blk = m.group(1)
        tm = RE_UC_TITLE.search(blk)
        if not tm:
            continue
        title, fmt = uc_split_format(dec(tm.group(1)))
        if not title:
            continue
        shows = []
        for sm in RE_UC_SHOW.finditer(blk):
            a = int(sm.group(1)) * 60 + int(sm.group(2))
            b = int(sm.group(3)) * 60 + int(sm.group(4))
            if b < a:
                b += 1440                     # 日またぎ
            if 0 < b - a <= 400:
                shows.append((a, b))
        if shows:
            out.append((title, fmt, shows))
    return out


def uc_opened(slug):
    """週ページから 題名 → "YYYY年M月D日公開" を作る。取れなければ空。"""
    page = fetch(UC_HOST % slug + "print/weekly.php?print=1", "cp932")
    if not page:
        return {}
    out = {}
    for m in RE_UC_WEEKROW.finditer(page):
        title, _ = uc_split_format(dec(m.group(1)))
        o = RE_UC_WEEKOPEN.search(dec(m.group(2)))
        if title and o:
            out[title] = "%s年%d月%d日公開" % (o.group(1), int(o.group(2)), int(o.group(3)))
    return out


def parse_united(slug):
    """劇場1つぶん。映画.com版の parse_theater と同じかたちを返す。"""
    base = UC_HOST % slug + "daily.php"
    first = fetch(base, "cp932")
    if not first:
        return None
    days = sorted(set(RE_UC_DATES.findall(first)))
    if not days:
        return None
    opened = uc_opened(slug)
    time.sleep(PAUSE)

    fmts = [""]
    films = []                      # [題名, 0(尺は入れない), 0, 公開日]
    index = {}                      # 題名 → films の添字
    shows = []

    for n, day in enumerate(days):
        page = first if n == 0 else fetch(base + "?date=" + day, "cp932")
        if n:
            time.sleep(PAUSE)
        if not page:
            continue
        ymd = int(day.replace("-", ""))
        for title, fmt, times in uc_day(page):
            if title not in index:
                index[title] = len(films)
                # 尺は 0。同じ作品が他の館にもあれば、アプリ側がそちらから埋める。
                films.append([title, 0, 0, opened.get(title, "")])
            fi = index[title]
            if fmt not in fmts:
                fmts.append(fmt)
            fidx = fmts.index(fmt)
            for a, b in times:
                shows.append([fi, ymd, a, b, fidx, 0])     # 終了は実測なので est=0

    if not shows:
        return None
    return {"fmt": fmts, "f": films, "s": shows}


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
        # 3つめは以前は映画.comの評点だった。映画.com独自のデータなので取らない。
        # 並びを変えずに 0 を置いておく（アプリは読んでいない）。
        films.append([title, runtime, 0, opened])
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
        uc = RE_UC_SLUG.search(str(e[4]) if len(e) > 4 else "")
        slug = uc.group(1) if uc and uc.group(1) not in UC_SKIP else None
        by_pref.setdefault(m.group(1), []).append(
            {"id": m.group(2), "url": e[5], "name": e[0], "addr": e[3], "uc": slug}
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
            if t["uc"]:                       # ユナイテッド・シネマは公式から
                parsed = parse_united(t["uc"])
            else:
                page = fetch(t["url"])
                time.sleep(PAUSE)
                parsed = parse_theater(page) if page else None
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
