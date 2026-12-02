.PHONY: run sync-api i18n en-blog

# NOX 저장소 위치. 다른 곳에 있으면 make sync-api NOX_DIR=... 로 덮어쓴다.
NOX_DIR ?= ../nox/nox

run:
	python3 -m http.server 18000

# NOX API 문서를 사이트의 /api/ 로 동기화한다.
# 문서를 새로 뽑을 때는 NOX 저장소에서 SITE_URL 을 반드시 준다. 안 주면 canonical·
# OpenGraph·JSON-LD 같은 검색 메타가 빠진 오프라인용 산출물이 그대로 덮인다.
#
#   cd $(NOX_DIR) && make apidoc SITE_URL=https://yiyol.com/api/
#   make sync-api
sync-api:
	rsync -a --delete $(NOX_DIR)/dist/api-docs/ api/
	@grep -q 'rel="canonical" href="https://yiyol.com/api/"' api/index.html \
	  || { echo "오류: 동기화된 문서에 canonical 이 없다. NOX 저장소에서"; \
	       echo "      make apidoc SITE_URL=https://yiyol.com/api/ 로 다시 뽑아라."; exit 1; }
	@echo "동기화 완료 — 검색 메타 확인됨. sitemap.xml 의 API 항목 lastmod 도 함께 갱신할 것."

# 한국어판(/…)·영어판(/en/…)·hreflang·sitemap 을 src/ 의 이중언어 원본에서 다시 만든다.
# 홈·제품·서비스·솔루션·회사·문의·블로그는 src/ 를 고친다 (루트의 같은 파일은 생성물이라 덮어써진다).
# 새 블로그 글은 scripts/blog-en-meta.json, 핵심 페이지 head 는 scripts/pages-en-meta.json 에 영어 문구를 둔다.
i18n:
	python3 scripts/build_i18n.py

# 예전 이름
en-blog: i18n
