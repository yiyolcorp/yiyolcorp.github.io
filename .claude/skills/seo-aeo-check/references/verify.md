# 배포 후 외부 검증

배포가 끝났는지는 사이트에서 페이지 소스를 열어 이번에 넣은 값(예: 새 og:image 파일명)이 보이는지로 확인한다.

## Google Rich Results Test

1. https://search.google.com/test/rich-results 접속
2. **URL** 탭에 페이지 주소 → **URL 테스트** (1분쯤)
3. **감지된 항목**을 펼쳐 오류(빨강)·경고(노랑) 확인
4. 배포 전이면 **코드** 탭에 HTML 을 붙여 넣는다

Google 이 리치 결과를 지원하는 유형만 보여 준다. 예상 결과:

| 유형 | 예상 |
|---|---|
| BreadcrumbList | 유효가 정상 |
| FAQPage | 마크업은 유효여도 검색 결과에는 거의 안 나온다. 2023년부터 FAQ 리치 결과는 정부·의료 사이트만 표시. AI 답변에는 여전히 도움 |
| SoftwareApplication / MobileApplication | "aggregateRating 또는 review 누락" 오류·경고가 나오는 게 정상. 실제 리뷰 없이 넣으면 정책 위반 |
| Product | 가격(offers)·리뷰가 없으면 경고. 견적 제품이면 정상 |
| HowTo, TechArticle, ItemList | 지원 대상이 아니라 목록에 안 나온다 (HowTo 리치 결과는 2023년 중단). 빠진 게 아님 |
| Article | 유효가 정상. image·datePublished 누락 경고만 확인 |

## 함께 쓰는 도구

- **Schema Markup Validator** https://validator.schema.org/ — Google 지원 여부와 무관하게 모든 schema.org 문법 검사.
  HowTo·TechArticle·ItemList 는 여기서 본다.
- **공유 미리보기** — Facebook Sharing Debugger https://developers.facebook.com/tools/debug/ 에 URL 입력.
  예전 이미지로 캐시돼 있으면 **다시 스크랩**. 카카오톡은 카카오 개발자 사이트의 공유 디버거에서 캐시 초기화.
- **Search Console** — URL 검사 → **색인 생성 요청**으로 재크롤 앞당기기. 몇 주 뒤 **개선사항** 메뉴에서
  탐색경로 등 인식 현황 확인.

오류가 나오면 사용자에게 캡처나 문구를 받아, 고칠 수 있는 것(필드 누락·상대 URL·파싱 오류)과
의도된 것(리뷰 없음·지원 안 되는 유형)을 나눠 답한다.
