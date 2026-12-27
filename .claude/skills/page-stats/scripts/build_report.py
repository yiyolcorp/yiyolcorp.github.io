#!/usr/bin/env python3
"""GA4 '페이지 및 화면' 표를 검산하고 페이지별 통계 HTML 을 만든다.

사용법 (저장소 루트에서):
    python3 .claude/skills/page-stats/scripts/build_report.py \
        --rows <작업폴더>/rows.txt --notes <작업폴더>/notes.json \
        --start 2026-11-29 --end 2026-12-26 \
        --views 923 --users 390 --events 2732 --avg-time "52초" \
        --out <작업폴더>/index.html

rows.txt : GA4 표의 행을 한 줄에 하나씩. 화면 텍스트를 그대로 붙여도 되고(순번·퍼센트 포함),
           "경로 조회수 사용자 사용자당조회수 참여시간 이벤트수" 만 남겨도 된다.
notes.json: {"headline": "...", "notes": [{"title": "...", "body": "..."}]}  (없어도 됨)

합계가 GA4 총계와 맞지 않으면 파일을 만들지 않고 종료 코드 1.
"""
import argparse
import datetime
import html
import json
import os
import re
import subprocess
import sys

MEASUREMENT_ID = "G-CKJ4GX2KHS"
SITE = "https://yiyol.com"
APPS = {"anbu", "tap-zzang", "touchdown-alarm", "led-banner-master", "time2money", "common"}
SKIP = {"src", "private", "public", "scripts", "assets"}      # 방문 대상 페이지가 아닌 폴더
GROUPS = ["주요 페이지 (한국어)", "주요 페이지 (영문)", "블로그 (한국어)", "블로그 (영문)",
          "NOX 자료", "앱·약관", "사이트에 없는 경로"]

PCT = r"(?:\s*\([^)]*\))?"
ROW = re.compile(
    r"^\s*(?:\d+\s+)?(?P<path>/.*?|\([^)]+\))\s+(?P<views>[\d,]+)" + PCT +
    r"\s+(?P<users>[\d,]+)" + PCT + r"\s+(?P<per>[\d,]+\.\d+)" + PCT +
    r"\s+(?P<time>(?:\d+\s*(?:시간|분|초|h|m|s)\s*)+)" + PCT + r"\s*(?P<events>[\d,]+)(?:\s|$)")


def num(s):
    return int(s.replace(",", ""))


def seconds(s):
    unit = {"시간": 3600, "h": 3600, "분": 60, "m": 60, "초": 1, "s": 1}
    return sum(int(n) * unit[u] for n, u in re.findall(r"(\d+)\s*(시간|분|초|h|m|s)", s))


def parse(path):
    rows, errors = [], []
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if not line.strip():
            continue
        m = ROW.match(line)
        if not m:
            errors.append(f"{i}번째 줄을 읽지 못함: {line.strip()[:120]}")
            continue
        r = {"path": m["path"], "views": num(m["views"]), "users": num(m["users"]),
             "time": seconds(m["time"]), "events": num(m["events"])}
        per = float(m["per"].replace(",", ""))
        if r["users"] and abs(r["views"] / r["users"] - per) > 0.0051:
            errors.append(f"{i}번째 줄: 조회수/사용자({r['views']}/{r['users']})가 "
                          f"사용자당 조회수 {per} 와 다름 — {r['path']}")
        rows.append(r)
    paths = [r["path"] for r in rows]
    errors += [f"경로 중복: {p}" for p in sorted({p for p in paths if paths.count(p) > 1})]
    return rows, errors


def git(*args):
    return subprocess.check_output(["git", "-c", "core.quotepath=off", *args], text=True)


def site_pages():
    """추적 중인 공개 HTML → {파일: (제목, 이 속성의 태그가 있는가)}"""
    pages = {}
    for f in git("ls-files", "*.html").splitlines():
        if f.split("/")[0] in SKIP or re.match(r"(naver|google)[0-9a-f]+\.html$", f) or f == "404.html":
            continue
        if not os.path.exists(f):
            continue
        s = open(f, encoding="utf-8", errors="replace").read()
        m = re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I)
        title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
        title = re.sub(r"\s*[|｜-]\s*(YIYOL|이욜)[^|]*$", "", title)
        pages[f] = (title, MEASUREMENT_ID in s)
    return pages


def to_file(path, pages):
    p = path.split("?")[0].lstrip("/")
    for c in ([p + "index.html"] if p == "" or p.endswith("/") else [p, p + ".html", p + "/index.html"]):
        if c in pages:
            return c
    return None


def to_url(f):
    return "/" + re.sub(r"(^|/)index\.html$", r"\1", f)


def group(f):
    if f is None:
        return GROUPS[6]
    if f.startswith("en/"):
        return GROUPS[3] if f.startswith("en/blog/") else GROUPS[1]
    top = f.split("/")[0]
    if top == "blog":
        return GROUPS[2]
    if top in ("nox", "api") or f.startswith("nox-nvr"):
        return GROUPS[4]
    if top in APPS or f.startswith("privacy."):
        return GROUPS[5]
    return GROUPS[0]


def main():
    ap = argparse.ArgumentParser()
    for a in ("rows", "start", "end", "avg-time", "out"):
        ap.add_argument("--" + a, required=True)
    for a in ("views", "users", "events"):
        ap.add_argument("--" + a, required=True, type=lambda s: num(s))
    ap.add_argument("--notes")
    a = ap.parse_args()
    a.rows, a.out = os.path.abspath(a.rows), os.path.abspath(a.out)
    a.notes = a.notes and os.path.abspath(a.notes)
    start, end = (datetime.date.fromisoformat(x) for x in (a.start, a.end))
    here = os.path.dirname(os.path.abspath(__file__))
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    if os.path.commonpath([os.getcwd(), a.out]) == os.getcwd():
        sys.exit("--out 은 저장소 밖이어야 한다: 이 저장소는 공개 사이트라 통계가 그대로 노출된다.")

    rows, errors = parse(a.rows)
    for key, want in (("views", a.views), ("events", a.events)):
        got = sum(r[key] for r in rows)
        if got != want:
            errors.append(f"{key} 합계 {got} ≠ GA4 총계 {want} (빠지거나 잘못 옮긴 행이 있다)")
    if errors:
        print("검산 실패:", *errors, sep="\n  - ")
        sys.exit(1)

    pages = site_pages()
    seen = set()
    for r in rows:
        f = to_file(r["path"], pages)
        r["group"], r["title"] = group(f), pages[f][0] if f else ""
        r["exists"] = f is not None
        if f:
            seen.add(f)
    rows.sort(key=lambda r: (-r["views"], -r["users"], r["path"]))

    zero, untagged = [], []
    for f, (title, tagged) in sorted(pages.items()):
        item = {"path": to_url(f), "title": title, "group": group(f)}
        if not tagged:
            untagged.append(item)
        elif f not in seen:
            added = git("log", "--diff-filter=A", "--format=%as", "--", f).split()
            item["new"] = bool(added) and added[-1] > a.end
            zero.append(item)

    totals = [{"name": g, "views": sum(r["views"] for r in rows if r["group"] == g),
               "pages": sum(r["group"] == g for r in rows)} for g in GROUPS]
    extra = json.load(open(a.notes, encoding="utf-8")) if a.notes else {}
    data = {"site": SITE, "start": a.start, "end": a.end, "days": (end - start).days + 1,
            "made": datetime.date.today().isoformat(),
            "views": a.views, "users": a.users, "avgTime": seconds(a.avg_time),
            "groups": [t for t in totals if t["pages"]], "rows": rows, "zero": zero, "untagged": untagged,
            "headline": extra.get("headline") or f"{(end - start).days + 1}일 동안 {a.views:,}회 조회",
            "notes": extra.get("notes", [])}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    tpl = open(os.path.join(here, "..", "assets", "template.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(tpl.replace("__DATA__", blob))

    print(f"검산 통과: {len(rows)}개 경로, 조회수 {a.views:,}, 이벤트 {a.events:,}")
    for t in data["groups"]:
        print(f"  {t['name']}: {t['views']}회 / {t['pages']}개")
    print("없는 경로:", ", ".join(f"{r['path']}({r['views']})" for r in rows if not r["exists"]) or "없음")
    print("조회 0:", ", ".join(z["path"] + (" [기간 이후 게시]" if z["new"] else "") for z in zero) or "없음")
    print("이 속성의 태그 없음:", ", ".join(u["path"] for u in untagged) or "없음")
    print("저장:", a.out)


if __name__ == "__main__":
    main()
