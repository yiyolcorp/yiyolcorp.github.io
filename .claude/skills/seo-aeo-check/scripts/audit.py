#!/usr/bin/env python3
"""yiyol.com 페이지의 SEO/AEO 요소를 점검한다.

사용법 (저장소 루트에서):
    python3 .claude/skills/seo-aeo-check/scripts/audit.py products/index.html nox/intro.html
    python3 .claude/skills/seo-aeo-check/scripts/audit.py --sitemap   # sitemap.xml 의 모든 로컬 페이지

각 페이지마다 OK / WARN / FAIL 을 출력하고, FAIL 이 하나라도 있으면 종료 코드 1.
"""
import html
import json
import os
import re
import sys

SITE = "https://yiyol.com"


def text_of(s):
    s = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", s, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def meta(head, attr, name):
    m = re.search(rf'<meta[^>]*{attr}="{re.escape(name)}"[^>]*content="([^"]*)"', head, re.I) or \
        re.search(rf'<meta[^>]*content="([^"]*)"[^>]*{attr}="{re.escape(name)}"', head, re.I)
    return html.unescape(m.group(1)) if m else None


def walk_types(obj, out):
    if isinstance(obj, list):
        for o in obj:
            walk_types(o, out)
    elif isinstance(obj, dict):
        if "@graph" in obj:
            walk_types(obj["@graph"], out)
        elif "@type" in obj:
            out.append(obj)


def audit(path, sitemap_locs, llms):
    s = open(path, encoding="utf-8").read()
    head = s.split("</head>")[0]
    body = s[len(head):]
    res = []  # (level, msg)
    add = lambda lv, m: res.append((lv, m))

    robots = (meta(head, "name", "robots") or "").lower()
    noindex = "noindex" in robots
    if noindex:
        add("INFO", f"robots={robots} — 색인 제외 페이지. 나머지 항목은 참고용")

    # --- 기본 SEO
    t = re.search(r"<title>(.*?)</title>", head, re.S)
    title = html.unescape(t.group(1).strip()) if t else ""
    if not title:
        add("FAIL", "title 없음")
    elif len(title) < 20:
        add("WARN", f"title 이 짧음 ({len(title)}자): {title}")
    elif len(title) > 65:
        add("WARN", f"title 이 김 ({len(title)}자) — 검색 결과에서 잘림")
    desc = meta(head, "name", "description")
    if not desc:
        add("FAIL", "meta description 없음")
    elif len(desc) < 50:
        add("WARN", f"description 이 짧음 ({len(desc)}자)")
    elif len(desc) > 160:
        add("INFO", f"description {len(desc)}자 — 앞 80~100자에 핵심이 있는지 확인")
    can = re.search(r'rel="canonical"[^>]*href="([^"]*)"', head)
    if not can:
        add("FAIL" if not noindex else "WARN", "canonical 없음")
    canon = can.group(1) if can else None
    if canon and not canon.startswith(SITE):
        add("WARN", f"canonical 이 {SITE} 밖을 가리킴: {canon}")
    lang = re.search(r"<html[^>]*lang=\"([^\"]+)\"", s)
    if not lang:
        add("WARN", "<html lang> 없음")

    h1 = len(re.findall(r"<h1[\s>]", body, re.I))
    if h1 != 1:
        add("WARN", f"h1 이 {h1}개")
    imgs = re.findall(r"<img\b[^>]*>", body, re.I)
    noalt = [i for i in imgs if "alt=" not in i]
    nosize = [i for i in imgs if "width=" not in i or "height=" not in i]
    if noalt:
        add("FAIL", f"alt 없는 이미지 {len(noalt)}개")
    if nosize:
        add("WARN", f"width/height 없는 이미지 {len(nosize)}개 (CLS)")

    # --- 공유 카드
    for p in ["og:title", "og:description", "og:url", "og:image", "og:type", "og:site_name", "og:locale"]:
        if not meta(head, "property", p):
            add("WARN" if p in ("og:site_name", "og:locale") else "FAIL", f"{p} 없음")
    ogi = meta(head, "property", "og:image")
    if ogi:
        if not ogi.startswith("http"):
            add("FAIL", f"og:image 가 절대 URL 이 아님: {ogi}")
        if ogi.endswith("yiyol-logo.png"):
            add("WARN", "og:image 가 로고 — 페이지 대표 이미지(1200×630, img/og/)로 교체 권장")
        if not meta(head, "property", "og:image:width"):
            add("INFO", "og:image:width/height 없음")
        local = ogi.replace(SITE + "/", "") if ogi.startswith(SITE) else None
        if local and not os.path.exists(local):
            add("FAIL", f"og:image 파일이 저장소에 없음: {local}")
    for p in ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]:
        if not meta(head, "name", p):
            add("WARN", f"{p} 없음")

    # --- 구조화 데이터
    objs = []
    for raw in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', s, re.S):
        try:
            walk_types(json.loads(raw), objs)
        except json.JSONDecodeError as e:
            add("FAIL", f"JSON-LD 파싱 실패: {e}")
    types = [o.get("@type") for o in objs]
    if not objs:
        add("FAIL" if not noindex else "WARN", "JSON-LD 없음")
    if "BreadcrumbList" not in types and canon and canon.rstrip("/") != SITE:
        add("WARN", "BreadcrumbList 없음")
    page_text = text_of(body)
    for o in objs:
        ty = o.get("@type")
        if ty == "FAQPage":
            for q in o.get("mainEntity", []):
                if html.unescape(q.get("name", "")) not in page_text:
                    add("FAIL", f"FAQ 질문이 본문에 없음 (구조화 데이터만 있음): {q.get('name')}")
        if ty in ("SoftwareApplication", "MobileApplication", "WebApplication", "Product"):
            if "aggregateRating" not in o and "review" not in o:
                add("INFO", f"{ty} '{o.get('name')}': 별점·리뷰 없음 → Google 리치 결과 대상 아님 (정상. 지어내지 말 것)")
        for k in ("url", "item"):
            v = o.get(k)
            if isinstance(v, str) and v.startswith("/"):
                add("FAIL", f"{ty}.{k} 가 상대 경로: {v}")
    if not any(lv == "FAIL" for lv, _ in res if "JSON-LD" in _):
        add("OK", "JSON-LD: " + ", ".join(map(str, types)) if types else "JSON-LD 없음")

    # --- 색인 경로
    if canon and not noindex:
        if sitemap_locs is not None and canon not in sitemap_locs:
            add("WARN", "sitemap.xml 에 canonical URL 이 없음")
        if llms is not None and canon not in llms and canon.rstrip("/") + "/" not in llms:
            add("INFO", "llms.txt 에 이 URL 이 없음")
    if not re.search(r'hreflang=', head) and not noindex:
        en = re.search(r'class="[^"]*en-only', body)
        add("INFO", "hreflang 없음" + (" — 한 URL 에서 ko/en 토글(영문은 따로 색인되지 않음)" if en else ""))
    return res


def main():
    args = sys.argv[1:]
    sm = open("sitemap.xml", encoding="utf-8").read() if os.path.exists("sitemap.xml") else None
    locs = set(re.findall(r"<loc>([^<]+)</loc>", sm)) if sm else None
    llms = open("llms.txt", encoding="utf-8").read() if os.path.exists("llms.txt") else None
    if args == ["--sitemap"]:
        args = []
        for u in sorted(locs or []):
            p = u.replace(SITE + "/", "")
            p = p + "index.html" if p.endswith("/") or p == "" else p
            if os.path.exists(p):
                args.append(p)
    if not args:
        print(__doc__)
        sys.exit(2)
    fail = False
    for p in args:
        r = audit(p, locs, llms)
        bad = [x for x in r if x[0] in ("FAIL", "WARN")]
        print(f"\n== {p}  ({sum(1 for x in r if x[0]=='FAIL')} FAIL, {sum(1 for x in r if x[0]=='WARN')} WARN)")
        for lv, m in r:
            print(f"  [{lv}] {m}")
        fail |= any(lv == "FAIL" for lv, _ in r)
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
