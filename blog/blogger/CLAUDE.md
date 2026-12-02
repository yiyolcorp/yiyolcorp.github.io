# CLAUDE.md

> **경로 안내 (2026-12-02 변경)**: 블로그 HTML 원본은 `src/blog/` 에 있다(이 디렉터리 기준 `../../src/blog/`).
> `blog/*.html` 과 `en/blog/*.html` 은 저장소 루트의 `make i18n` 이 원본에서 만드는 생성물이라 직접 고치지 않는다.
> 새 글을 발행하면 `scripts/blog-en-meta.json` 에 영어 제목·설명·키워드·FAQ 를 넣고 저장소 루트에서 `make i18n` 을 돌린다.

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Blogger is an AI-powered blog post generation pipeline. It uses a harness of four specialized agents to produce SEO-optimized blog posts, render them as HTML, and deploy to the site.

## Architecture

**Pipeline pattern (sub-agent mode):**

```
User topic → [Searcher] → [Post Writer] → [SEO Writer] → [Publisher] → ../../src/blog/{slug}.html
```

1. **Searcher** — performs web research, collects sources, keywords, and trends
2. **Post Writer** — transforms research into a reader-friendly blog post draft
3. **SEO Writer** — optimizes the draft for search engines and produces the final markdown
4. **Publisher** — renders markdown to HTML, deploys to `../../src/blog/`, and registers in `../../src/blog/index.html`

Intermediate artifacts are stored in `_workspace/`. Final markdown goes to `blog/`. Published HTML goes to `../../src/blog/` (the bilingual source); run `make i18n` at the repo root to build `blog/` and `en/blog/`.

## Harness Structure

- `.claude/agents/` — agent definitions (searcher, post-writer, seo-writer, publisher)
- `.claude/skills/` — skill definitions (search, write-post, seo-optimize, publish, blog-orchestrator)
- `blog-orchestrator` is the entry-point skill that coordinates the full pipeline

## Usage

Trigger the pipeline by mentioning blog writing (e.g., "블로그 써줘: {topic}"). The `blog-orchestrator` skill will run the four agents sequentially with `model: "opus"`.
