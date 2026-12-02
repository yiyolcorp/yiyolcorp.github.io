---
name: seo-aeo-check
description: yiyol.com 페이지의 SEO/AEO(검색·AI 답변 최적화) 적용 상태를 점검하고, 빠진 메타·공유 카드·구조화 데이터(JSON-LD)·sitemap·llms.txt 를 채운 뒤 Google Rich Results Test 등으로 검증하는 절차. "SEO 확인", "AEO 적용됐는지", "구조화 데이터 넣어줘", "og 이미지", "리치 결과 테스트", "검색 노출 점검" 같은 요청이나 새 페이지를 추가·수정해 검색 메타를 맞춰야 할 때 사용.
---

# SEO/AEO 점검·보강 (yiyol.com)

정적 사이트(GitHub Pages, 저장소 루트 = 사이트 루트, 도메인 `https://yiyol.com`)를 대상으로 한다.
흐름은 **점검 → 보강 → 로컬 검증 → 커밋/PR → 배포 후 외부 도구 검증** 이다.

## 1. 점검

저장소 루트에서 실행한다.

```bash
python3 .claude/skills/seo-aeo-check/scripts/audit.py products/index.html nox/intro.html
python3 .claude/skills/seo-aeo-check/scripts/audit.py --sitemap     # sitemap 의 모든 페이지
```

FAIL / WARN / INFO 로 나온다. 결과를 사용자에게 보고할 때는 페이지별로 "적용된 것 / 빠진 것"을 나누고,
INFO 중 "리치 결과 대상 아님", "hreflang 없음"은 결함이 아니라 구조적 한계로 설명한다.
스크립트가 못 보는 것(대표 이미지가 페이지 내용을 대표하는지, alt 품질, 문구의 사실 여부)은 직접 읽어 판단한다.

## 2. 보강 규칙

### 메타·공유 카드
- `title` 20~65자, `meta description` 핵심은 앞 80~100자. `canonical` 은 `https://yiyol.com/...` 절대 URL.
- OG: `og:title·description·url·type·site_name(YIYOL)·locale(ko_KR)·image(+width/height/alt)`.
  Twitter: `summary_large_image` + title/description/image.
- **og:image 는 로고(`assets/yiyol-logo.png`)를 쓰지 않는다.** 페이지를 대표하는 제품 화면을 1200×630 으로 잘라
  `img/og/<이름>.jpg` 에 둔다 (Pillow 로 crop+resize, quality 84 정도). 만든 뒤 이미지를 직접 열어 보고
  제목줄이 잘리지 않았는지 확인한다. 기존 화면 캡처는 `img/nox/`, `img/` 에 있다.

### 구조화 데이터(JSON-LD)
- 모든 색인 페이지: `BreadcrumbList` (홈 › 섹션 › 페이지). NOX 하위 페이지는 2단계를 `제품 https://yiyol.com/products/` 로.
- 페이지 성격별: 제품 `SoftwareApplication`/`Product`/`MobileApplication`, 사양 문서 `TechArticle`,
  공지·발표 `Article`(datePublished 는 `git log --diff-filter=A` 의 최초 커밋일), 절차 `HowTo`, 목록 `ItemList`.
- **`FAQPage` 는 본문에 같은 질문이 보일 때만** 넣는다. 질문 문구는 본문 `<summary>` 와 글자 그대로 같아야 한다.
- **별점·리뷰(`aggregateRating`/`review`)를 지어내지 않는다.** 그래서 Software/Product 리치 결과가 안 나오는 건 정상이다.
- 설명 문구는 페이지 본문에 이미 있는 내용만 옮긴다. 새 주장(수치·인증·"무중단" 등)을 만들지 않는다.
  기존 문구가 사실 규칙에 걸려 보이면(예: "전 항목 대응 완료", "최고 수준") 고치지 말고 사용자에게 알린다.
- 앱 스토어 링크 등 외부 ID 는 확인 후에만 넣는다 (iOS: `https://itunes.apple.com/lookup?bundleId=<id>&country=kr`).
- 넣는 위치는 `</head>` 안, 기존 JSON-LD 블록 옆. 여러 페이지에 같은 블록을 넣을 때는 파이썬 스크립트로 삽입하고
  이미 있는 페이지는 건너뛴다.

### 색인 경로
- `sitemap.xml`: 새 페이지 추가, 수정한 페이지 `lastmod` 를 오늘 날짜로. noindex 페이지(`/nox/` 홈 등)는 넣지 않는다.
- `llms.txt`: 제품·핵심 페이지는 한 줄 요약과 함께 링크. 외부 다운로드 링크(스토어 등)도 여기에.
- `robots.txt` 로 막지 않는다. 색인 제외는 페이지의 `<meta name="robots">` 로.
- 홈·제품·서비스·솔루션·회사·문의·블로그는 `src/` 의 이중언어 원본에서 `make i18n`(`scripts/build_i18n.py`)이
  한국어판(원래 URL)과 영어판(`/en/…`)을 따로 만들고 hreflang·sitemap 대체 링크를 넣는다. 루트의 같은 파일은 생성물이라 손으로 고치지 않는다.
  영어 head 문구는 `scripts/blog-en-meta.json`(블로그)·`scripts/pages-en-meta.json`(핵심 페이지, JSON-LD 와 영어 alt 표 포함)에 둔다.
- nox/* · 개인정보처리방침 등 나머지 페이지는 아직 한 URL 에서 `ko-only`/`en-only`(또는 `ko-text`/`en-text`)로 토글한다.

### CSS 를 건드렸다면
`assets/css/page.css` 등을 수정하면 해당 페이지의 `?v=N` 쿼리를 올린다.

## 3. 로컬 검증

```bash
python3 .claude/skills/seo-aeo-check/scripts/audit.py <수정한 파일들>
xmllint --noout sitemap.xml
```

화면에 보이는 요소(버튼·링크)를 추가했다면 렌더링을 확인한다.

```bash
python3 -m http.server 18731 >/dev/null 2>&1 &
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars \
  --window-size=1280,1300 --virtual-time-budget=4000 --screenshot=<scratchpad>/shot.png "http://localhost:18731/<경로>"
pkill -f "http.server 18731"
```

## 4. 커밋·PR

사용자가 요청할 때만. 브랜치 `site/YYYYMMDD-<주제>` → 커밋(한국어 `feat:`/`fix:` 메시지, 변경 요약 bullet) →
`gh pr create --base master` → 요청 시 `gh pr merge --merge`.

## 5. 배포 후 외부 검증

배포(GitHub Pages) 후 Google Rich Results Test·Schema Markup Validator·공유 디버거·Search Console 로 확인한다.
도구 사용법과 "예상되는 결과"는 [references/verify.md](references/verify.md) 에 있다. 사용자에게 검증 방법을 안내할 때 그대로 쓴다.
