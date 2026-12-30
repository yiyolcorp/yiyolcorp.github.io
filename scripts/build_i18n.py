#!/usr/bin/env python3
"""한국어·영어 페이지를 언어별 URL 로 나눠 만든다.

원본은 src/ 아래에 있고, 한 파일 안에 .ko-only / .en-only 를 함께 담는다(사람이 고치는 곳은 여기다).
검색엔진은 URL 하나를 한 언어로만 색인하므로 원본 하나에서 두 페이지를 만든다.

  src/<경로>      →  <경로>       한국어판: .en-only 를 지우고 <html lang="ko" data-lang-fixed="ko">
                  →  en/<경로>    영어판:   .ko-only 를 지우고 <html lang="en" data-lang-fixed="en">,
                                  <head> 의 title·description·OG·canonical·JSON-LD 를 영어로 교체

영어 <head> 문구는 두 JSON 에 있다.
  scripts/blog-en-meta.json   블로그 글·목록 (키 = 슬러그)
  scripts/pages-en-meta.json  홈·제품·서비스·솔루션·회사·문의 (키 = src/ 아래 경로)

양쪽 페이지에 hreflang(ko/en/x-default) 을 넣고 sitemap.xml 에 영어판 URL 과 대체 링크를 넣는다.
원본을 고치거나 새 글을 추가하면 JSON 을 채운 뒤 `make i18n` 을 돌린다. 생성된 파일은 직접 고치지 않는다.
"""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
SITE = "https://yiyol.com"
BLOG_META = json.loads((ROOT / "scripts/blog-en-meta.json").read_text(encoding="utf-8"))
PAGE_META = json.loads((ROOT / "scripts/pages-en-meta.json").read_text(encoding="utf-8"))
# 영어 문구가 따로 없는 alt·aria-label·title 속성의 영어 (한국어 원문 → 영어)
ATTR_EN = PAGE_META.pop("_attrs", {})

# 언어별 URL 이 따로 있는 핵심 페이지 (src/ 아래 경로 → 한국어 URL 경로)
PAGES = {
    "index.html": "/",
    "products/index.html": "/products/",
    "products/nvr-software/index.html": "/products/nvr-software/",
    "products/nox-a08/index.html": "/products/nox-a08/",
    "products/relay/index.html": "/products/relay/",
    "products/export/index.html": "/products/export/",
    "products/mobile/index.html": "/products/mobile/",
    "services/index.html": "/services/",
    "solutions/index.html": "/solutions/",
    "company/index.html": "/company/",
    "contact/index.html": "/contact/",
    "pricing/index.html": "/pricing/",
}
SPLIT_PATHS = set(PAGES.values())

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}


# ---------------------------------------------------------------- URL helpers
def ko_path_of(rel):
    """src/ 아래 경로 → 한국어 URL 경로."""
    if rel in PAGES:
        return PAGES[rel]
    if rel == "blog/index.html":
        return "/blog/"
    return "/" + rel


def en_path(ko_path):
    return "/en" + ko_path


def is_split(path):
    """영어판이 따로 있는 URL 경로인가."""
    return path in SPLIT_PATHS or path == "/blog/" or (path.startswith("/blog/") and path.endswith(".html"))


def blog_slug(url):
    m = re.match(re.escape(SITE) + r"/blog/(?:([\w-]+)\.html)?$", url)
    return (m.group(1) or "index") if m else None


# ---------------------------------------------------------------- HTML transforms
class StripLang(HTMLParser):
    """class 에 drop 이 있는 요소를 통째로 지우고 나머지는 원문 그대로 다시 쓴다."""

    def __init__(self, drop):
        super().__init__(convert_charrefs=False)
        self.drop = drop
        self.out = []
        self.skip = 0

    def _dropped(self, attrs):
        return self.drop in (dict(attrs).get("class") or "").split()

    def emit(self, s):
        if not self.skip:
            self.out.append(s)

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag not in VOID:
                self.skip += 1
            return
        if self._dropped(attrs):
            if tag not in VOID:
                self.skip = 1
            return
        self.out.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if not self.skip and not self._dropped(attrs):
            self.out.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.skip:
            if tag not in VOID:
                self.skip -= 1
            return
        self.out.append(f"</{tag}>")

    def handle_data(self, d): self.emit(d)
    def handle_entityref(self, n): self.emit(f"&{n};")
    def handle_charref(self, n): self.emit(f"&#{n};")
    def handle_comment(self, d): self.emit(f"<!--{d}-->")
    def handle_decl(self, d): self.emit(f"<!{d}>")
    def handle_pi(self, d): self.emit(f"<?{d}>")


def strip_lang(html, drop):
    p = StripLang(drop)
    p.feed(html)
    p.close()
    return "".join(p.out)


def esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def set_meta(html, attr, name, value):
    """<meta name|property="…" content="…"> 의 content 를 바꾼다 (속성 사이 줄바꿈 허용)."""
    pat = re.compile(rf'(<meta\s+{attr}="{re.escape(name)}"\s+content=")[^"]*(")')
    if not pat.search(html):
        return html
    return pat.sub(lambda m: m.group(1) + esc(value) + m.group(2), html, count=1)


def hreflang_block(ko, en, indent):
    lines = [
        "<!-- hreflang:start -->",
        f'<link rel="alternate" hreflang="ko" href="{ko}" />',
        f'<link rel="alternate" hreflang="en" href="{en}" />',
        f'<link rel="alternate" hreflang="x-default" href="{ko}" />',
        "<!-- hreflang:end -->",
    ]
    return ("\n" + indent).join(lines)


def put_hreflang(html, ko, en):
    html = re.sub(r"[ \t]*<!-- hreflang:start -->.*?<!-- hreflang:end -->\n", "", html, flags=re.S)
    head, sep, body = html.partition("</head>")
    head = re.sub(r'[ \t]*<link rel="alternate" hreflang="[^"]*" href="[^"]*"\s*/?>\n', "", head)
    html = head + sep + body
    m = re.search(r"\n([ \t]*)<link\s+rel=\"canonical\"", html)
    indent = m.group(1)
    return html[:m.start() + 1] + indent + hreflang_block(ko, en, indent) + "\n" + html[m.start() + 1:]


def set_html_lang(html, lang):
    return re.sub(r"<html\b[^>]*>", f'<html lang="{lang}" data-lang-fixed="{lang}">', html, count=1)


def drop_src_only(html):
    """원본 전용 줄(noindex 표시 등)을 지운다."""
    return re.sub(r"[^\n]*\bdata-src-only\b[^\n]*\n", "", html)


def banner(html, rel):
    note = f"<!-- 생성 파일 — 원본은 src/{rel}. 고친 뒤 make i18n -->"
    html = re.sub(r"\n?<!-- 생성 파일 — [^\n]*-->", "", html)
    return re.sub(r"(<!DOCTYPE html>)", r"\1\n" + note, html, count=1, flags=re.I)


URL_ATTR = re.compile(r'(\s(?:href|src|poster|action)=")([^"]*)(")')
SRCSET_ATTR = re.compile(r'(\ssrcset=")([^"]*)(")')
SKIP_SCHEMES = ("#", "http:", "https:", "//", "mailto:", "tel:", "javascript:", "data:", "{")


def absolutize(url, base):
    if not url or url.startswith(SKIP_SCHEMES) or url.startswith("/"):
        return url
    return urljoin(base, url)


def to_en_link(url):
    """영어판이 있는 내부 페이지 링크를 /en/ 쪽으로 돌린다."""
    if not url.startswith("/") or url.startswith("//") or url.startswith("/en/"):
        return url
    parts = urlsplit(url)
    if not is_split(parts.path):
        return url
    return "/en" + url


def rewrite_urls(html, ko_path):
    """영어판은 다른 깊이에 놓이므로 상대 경로를 절대 경로로 바꾸고, 내부 링크를 영어판으로 돌린다."""
    def one(m):
        attr = m.group(1)
        url = absolutize(m.group(2), ko_path)
        if attr.strip().startswith("href"):
            url = to_en_link(url)
        return attr + url + m.group(3)

    def srcset(m):
        items = []
        for part in m.group(2).split(","):
            bits = part.strip().split()
            if bits:
                bits[0] = absolutize(bits[0], ko_path)
            items.append(" ".join(bits))
        return m.group(1) + ", ".join(items) + m.group(3)

    html = URL_ATTR.sub(one, html)
    return SRCSET_ATTR.sub(srcset, html)


def dump_ld(d, indent):
    body = json.dumps(d, ensure_ascii=False, indent=2)
    return (f'{indent}<script type="application/ld+json">\n'
            + "\n".join(indent + "  " + line for line in body.splitlines()) + f"\n{indent}</script>")


LD_RE = re.compile(r'([ \t]*)<script type="application/ld\+json">(.*?)</script>', re.S)


# ---------------------------------------------------------------- FAQ from the English body
class FaqParser(HTMLParser):
    """<details><summary>질문</summary>답…</details> 에서 질문·답 텍스트를 모은다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.depth, self.cur, self.in_sum = [], 0, None, False

    def handle_starttag(self, tag, attrs):
        if tag == "details":
            self.depth += 1
            if self.depth == 1:
                self.cur = {"q": "", "a": []}
        elif tag == "summary" and self.cur is not None:
            self.in_sum = True
        elif tag in ("p", "li", "br") and self.cur is not None and not self.in_sum:
            self.cur["a"].append(" ")

    def handle_endtag(self, tag):
        if tag == "summary":
            self.in_sum = False
        elif tag == "details":
            if self.depth == 1 and self.cur:
                q = " ".join(self.cur["q"].split())
                a = " ".join("".join(self.cur["a"]).split())
                if q and a:
                    self.items.append((q, a))
                self.cur = None
            self.depth -= 1

    def handle_data(self, d):
        if self.cur is None:
            return
        if self.in_sum:
            self.cur["q"] += d
        else:
            self.cur["a"].append(d)


def faq_from_body(html):
    p = FaqParser()
    p.feed(html.split("</head>", 1)[-1])
    return [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in p.items]


# ---------------------------------------------------------------- English <head>
def common_head(html, title, desc, keywords, social_title, social_desc, url, image_alt=None):
    html = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", html, count=1, flags=re.S)
    html = set_meta(html, "name", "description", desc)
    if keywords:
        html = set_meta(html, "name", "keywords", ",".join(keywords))
    html = set_meta(html, "property", "og:url", url)
    html = set_meta(html, "name", "twitter:url", url)
    html = set_meta(html, "property", "og:title", social_title)
    html = set_meta(html, "property", "og:description", social_desc)
    html = set_meta(html, "name", "twitter:title", social_title)
    html = set_meta(html, "name", "twitter:description", social_desc)
    if image_alt:
        html = set_meta(html, "property", "og:image:alt", image_alt)
    html = re.sub(r'(<link\s+rel="canonical"\s+href=")[^"]*(")', rf"\g<1>{url}\2", html, count=1)
    if re.search(r'property="og:locale"', html):
        html = set_meta(html, "property", "og:locale", "en_US")
        if re.search(r'property="og:locale:alternate"', html):
            html = set_meta(html, "property", "og:locale:alternate", "ko_KR")
        else:
            html = re.sub(r'(\n([ \t]*)<meta\s+property="og:locale"[^>]*>)',
                          r'\1\n\2<meta property="og:locale:alternate" content="ko_KR" />', html, count=1)
    else:
        html = re.sub(r'(\n([ \t]*)<meta\s+property="og:site_name"[^>]*>)',
                      r'\1\n\2<meta property="og:locale" content="en_US" />\n\2<meta property="og:locale:alternate" content="ko_KR" />',
                      html, count=1)
    return html.replace('<span class="lang-current">한국어</span>', '<span class="lang-current">English</span>')


def page_head(html, rel):
    meta = PAGE_META[rel]
    url = SITE + en_path(PAGES[rel])
    html = common_head(html, meta["title"], meta["description"], meta.get("keywords"),
                       meta.get("social_title", meta["title"]),
                       meta.get("social_description", meta["description"]), url, meta.get("image_alt"))
    blocks = list(LD_RE.finditer(html))
    lds = meta["ld"]
    if len(blocks) != len(lds):
        raise SystemExit(f"{rel}: JSON-LD 블록 {len(blocks)}개, pages-en-meta.json 의 ld {len(lds)}개 — 개수를 맞출 것")
    out, last = [], 0
    for m, ld in zip(blocks, lds):
        if ld == "faq-from-body":
            ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq_from_body(html)}
        out.append(html[last:m.start()] + dump_ld(ld, m.group(1)))
        last = m.end()
    return "".join(out) + html[last:]


def translate_blog_ld(d, slug, meta):
    t = d.get("@type")
    ko, en = SITE + ko_path_of(f"blog/{slug}.html" if slug != "index" else "blog/index.html"), None
    en = SITE + en_path(ko_path_of(f"blog/{slug}.html" if slug != "index" else "blog/index.html"))
    if t in ("BlogPosting", "WebApplication"):
        d["headline" if t == "BlogPosting" else "name"] = meta["title"]
        d["description"] = meta["description"]
        d["url"] = en
        if "keywords" in d:
            d["keywords"] = meta["keywords"]
        d["inLanguage"] = "en"
        d["translationOfWork"] = {"@id": ko}
        if "mainEntityOfPage" in d:
            d["mainEntityOfPage"]["@id"] = en
    elif t == "BreadcrumbList":
        items = d["itemListElement"]
        for it in items:
            s = blog_slug(it.get("item", ""))
            if s:
                it["item"] = SITE + en_path(ko_path_of("blog/index.html" if s == "index" else f"blog/{s}.html"))
            if s == "index":
                it["name"] = "Blog"
            if it.get("item") == SITE + "/":
                it["item"] = SITE + "/en/"
                it["name"] = "YIYOL"
        if slug != "index":
            items[-1]["name"] = meta["title"]
    elif t == "FAQPage":
        d["mainEntity"] = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                           for q, a in meta["faq"]]
    elif t == "Blog":
        d["name"] = "YIYOL Blog"
        d["description"] = meta["description"]
        d["url"] = en
        d["inLanguage"] = "en"
        for p in d.get("blogPost", []):
            s = blog_slug(p.get("url", ""))
            if s in BLOG_META:
                p["headline"] = BLOG_META[s]["title"]
                p["description"] = BLOG_META[s]["description"]
                p["url"] = SITE + f"/en/blog/{s}.html"
                if "inLanguage" in p:
                    p["inLanguage"] = "en"
                if "keywords" in p:
                    p["keywords"] = BLOG_META[s]["keywords"]
    elif t == "ItemList":
        d["name"] = "YIYOL Blog posts"
        for it in d["itemListElement"]:
            s = blog_slug(it.get("url", "") or it.get("item", {}).get("url", ""))
            if s in BLOG_META:
                if "url" in it:
                    it["url"] = SITE + f"/en/blog/{s}.html"
                if "name" in it:
                    it["name"] = BLOG_META[s]["title"]
    return d


def blog_head(html, slug):
    meta = BLOG_META[slug]
    suffix = "" if slug == "index" else " - YIYOL Blog"
    social = meta["title"] if slug == "index" else meta["title"] + " — YIYOL"
    url = SITE + ("/en/blog/" if slug == "index" else f"/en/blog/{slug}.html")
    html = common_head(html, meta["title"] + suffix, meta["description"], meta["keywords"],
                       social, meta["description"], url, social)
    html = LD_RE.sub(lambda m: dump_ld(translate_blog_ld(json.loads(m.group(2)), slug, meta), m.group(1)), html)
    return html


def english_attrs(html):
    """영어판에 남는 한국어 속성(alt·aria-label·title)을 ATTR_EN 으로 바꾸고, <option> 은 data-en 을 보이게 한다."""
    def attr(m):
        return m.group(1) + esc(ATTR_EN.get(m.group(2), m.group(2))) + m.group(3)
    html = re.sub(r'(\s(?:alt|aria-label|title)=")([^"]*[\uac00-\ud7a3][^"]*)(")', attr, html)
    html = re.sub(r'(<title id="[^"]*">)([^<]*[\uac00-\ud7a3][^<]*)(</title>)',
                  lambda m: m.group(1) + ATTR_EN.get(m.group(2), m.group(2)) + m.group(3), html)
    # 선택 목록의 <option> 은 JS 가 data-ko/data-en 으로 바꿔 끼운다. 정적 HTML 에도 영어가 보이게 한다.
    return re.sub(r'(<option [^>]*data-en="([^"]*)"[^>]*>)[^<]*(</option>)', r'\1\2\3', html)


# ---------------------------------------------------------------- build
def build(rel):
    src = (SRC / rel).read_text(encoding="utf-8")
    ko_path = ko_path_of(rel)
    ko_url, en_url = SITE + ko_path, SITE + en_path(ko_path)
    base = drop_src_only(src)

    ko = set_html_lang(strip_lang(base, "en-only"), "ko")
    ko = banner(put_hreflang(ko, ko_url, en_url), rel)

    en = set_html_lang(strip_lang(base, "ko-only"), "en")
    if rel in PAGES:
        en = page_head(en, rel)
    else:
        slug = "index" if rel == "blog/index.html" else Path(rel).stem
        en = blog_head(en, slug)
    en = english_attrs(en)
    en = rewrite_urls(en, ko_path)
    en = banner(put_hreflang(en, ko_url, en_url), rel)

    out_ko = ROOT / rel
    out_en = ROOT / "en" / rel
    out_ko.parent.mkdir(parents=True, exist_ok=True)
    out_en.parent.mkdir(parents=True, exist_ok=True)
    out_ko.write_text(ko, encoding="utf-8")
    out_en.write_text(en, encoding="utf-8")
    return ko_url, en_url


def update_sitemap(pairs):
    path = ROOT / "sitemap.xml"
    xml = path.read_text(encoding="utf-8")
    for ko, en in pairs:
        alts = (f'    <xhtml:link rel="alternate" hreflang="ko" href="{ko}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="en" href="{en}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{ko}"/>\n')
        # 기존 대체 링크를 지우고 다시 넣어 여러 번 돌려도 같은 결과가 나오게 한다.
        xml = re.sub(rf"(  <url>\n    <loc>({re.escape(ko)}|{re.escape(en)})</loc>\n(?:(?!</url>).)*?)"
                     r"(?:    <xhtml:link[^\n]*\n)+(  </url>)", r"\1\3", xml, flags=re.S)
        m = re.search(rf"  <url>\n    <loc>{re.escape(ko)}</loc>\n(.*?)  </url>\n", xml, re.S)
        if not m:
            raise SystemExit(f"sitemap.xml 에 {ko} 항목이 없다. 먼저 추가할 것.")
        ko_block = f"  <url>\n    <loc>{ko}</loc>\n{m.group(1)}{alts}  </url>\n"
        xml = xml[:m.start()] + ko_block + xml[m.end():]
        en_pat = re.compile(rf"  <url>\n    <loc>{re.escape(en)}</loc>\n.*?  </url>\n", re.S)
        en_block = f"  <url>\n    <loc>{en}</loc>\n{m.group(1)}{alts}  </url>\n"
        if en_pat.search(xml):
            xml = en_pat.sub(lambda _: en_block, xml, count=1)
        else:
            i = xml.index(ko_block) + len(ko_block)
            xml = xml[:i] + en_block + xml[i:]
    path.write_text(xml, encoding="utf-8")


def main():
    rels = list(PAGES)
    for slug in BLOG_META:
        rels.append("blog/index.html" if slug == "index" else f"blog/{slug}.html")
    missing = [p.relative_to(SRC).as_posix() for p in SRC.rglob("*.html")
               if p.relative_to(SRC).as_posix() not in rels]
    if missing:
        raise SystemExit("영어 메타가 없는 원본: " + ", ".join(missing))
    pairs = []
    for rel in rels:
        pairs.append(build(rel))
        print(rel, "→", rel, "+ en/" + rel)
    update_sitemap(pairs)
    print("sitemap.xml")


if __name__ == "__main__":
    main()
