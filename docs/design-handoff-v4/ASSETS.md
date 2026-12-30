# 리소스와 폰트

## 1. 포함 방식 및 실제 서비스 경로

디자인 ZIP의 독립 HTML 리소스와 GitHub 서비스에 적용된 정적 파일을 구분한다.

| 구분 | 디자인 ZIP | 실제 서비스 |
| --- | --- | --- |
| 대문·내부·학습 범위 HTML의 CSS 및 JS | 각 HTML의 `<style>`·`<script>` | Jinja2 템플릿과 `static/css/`, `static/js/` |
| 대문 그림 | Editorial v16 HTML의 WebP data URI | 대문 템플릿에 포함된 리소스 |
| 내부 포스터·폰트 샘플 | v52 내장 WebP | `static/design-v4/`의 WebP 리소스 |
| 아이콘·이벤트 SVG | v52 및 범위 선택 v12 내장 마크업·JavaScript | `design_v4.html` 및 `static/design-v4/interior.js` |
| 인증샷 | v52의 `#poster-source`에 Base64 HTML로 내장 | `backend/server/static/design-v4/poster.html` |
| 디자인 공통 폰트 | `fonts/fonts.css` 및 동봉 WOFF2 | `static/design-v4/fonts/` |
| 디자인 개별 폰트·이미지 | HTML 내장 또는 별도 파일 | `static/design-v4/`의 해시 파일 |
| 학습 폰트 옵션 | Interior v52의 선택형 폰트 리소스 | `static/design-v4/`의 개별 WOFF/WOFF2 및 서버의 해금 목록 |
| 학습 콘텐츠 음원 | 디자인 ZIP 외부 | `static/audio/term/`, `static/audio/full_name/` |

대문 그림과 내부 포스터의 시안 이미지는 전달받은 디자인 파일의 내장 리소스를 사용한다. ZIP에 별도 파일로 중복 추가하지 않은 리소스도 있다.

실제 서비스의 정적 파일은 FastAPI의 `/static` 경로로 제공한다. 디자인 폰트는 외부 CDN에 의존하지 않고 저장소에 포함된 Self-hosted 파일을 사용한다.

## 2. 디자인 공통 글꼴

공통 폰트 CSS: `backend/server/static/design-v4/fonts/fonts.css`

| 폰트 | 파일 | 굵기 | 용도 | 라이선스 |
| --- | --- | --- | --- | --- |
| Gowun Batang | `GowunBatang-Bold.woff2` | 700 | 대문 한국어 제목, 내부 제목·숫자 | SIL OFL 1.1. [전문](../../backend/server/static/design-v4/fonts/GowunBatang-OFL.txt) |
| Gowun Dodum | `GowunDodum-Regular.woff2` | 400 | 대문·내부 UI, Masthead·Settings 별칭 | SIL OFL 1.1. [전문](../../backend/server/static/design-v4/fonts/GowunDodum-OFL.txt) |
| Noto Sans KR | `NotoSansKR-Variable.woff2` | 100–900 가변 | 카드·통계·설정 UI 및 기본 학습 글꼴 | SIL OFL 1.1. [전문](../../backend/server/static/design-v4/fonts/NotoSansKR-OFL.txt) |
| Gloock | 해시 WOFF 파일 | 400 | Editorial v16 로그인, 범위 선택 영문 제목 | SIL OFL 1.1. [전문](../../backend/server/static/design-v4/fonts/Gloock-OFL.txt) |

디자인 기본 폰트의 실제 CSS 선언은 `fonts/fonts.css`를 기준으로 한다. 개별 디자인 파일에 포함된 Gloock 등은 해당 HTML과 `static/design-v4/`의 리소스 참조를 따른다.

## 3. 인증샷 폰트

인증샷은 `static/design-v4/poster.html` 내부 Canvas에서 렌더링한다. 포스터에 사용되는 글꼴 및 서브셋은 해당 HTML에 포함된 CSS·폰트 데이터와 디자인 리소스를 기준으로 한다.

| 폰트 | 굵기 | 용도 | 라이선스 고지 |
| --- | --- | --- | --- |
| Anton | 400 | 큰 숫자와 영문 표시 | [전문](../../backend/server/static/design-v4/fonts/Poster-font-notices.txt) |
| Liberation Sans | 700 | 라틴 글자·수치 | [전문](../../backend/server/static/design-v4/fonts/Poster-font-notices.txt) |
| Poster Korean | 500, 700 | 한글 레이블용 Pretendard 기반 서브셋 (현재 500/700, 이전 Noto 고지는 이력용) | [전문](../../backend/server/static/design-v4/fonts/Poster-font-notices.txt) |

고정 레이블용 한글 서브셋에 실제 관계 설명에서 사용하는 글자가 없을 수 있으므로 실제 데이터로 Canvas 렌더링을 확인한다. 포스터 크기와 렌더링 기준은 실제 `poster.html`의 Canvas 선언을 따른다.

## 4. 사용자 선택 학습 폰트

학습 카드의 폰트 선택지는 사용자 해금 상태에 따라 서버가 제공한다. 프론트엔드는 `GET /api/display-settings`의 `available_fonts`, `unlocked`, `font_key`, `font_scale_percent`를 사용하고, 폰트 선택은 `PUT /api/design-v4/font`에서 서버가 해금 여부를 검증한다.

| 폰트 | 실제 굵기 | 권리자 조건 및 공식 출처 |
| --- | --- | --- |
| Pretendard | Regular 400 | SIL OFL 1.1. [공식 저장소](https://github.com/orioncactus/pretendard) |
| 나눔스퀘어 | Regular 400 | 네이버·네이버문화재단 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔명조 | Regular 400 | 네이버·네이버문화재단 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔바른고딕 | Regular 400 | 네이버·네이버문화재단 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 리디바탕 | Regular 400 | SIL OFL 1.1, 리디주식회사 저작권 및 고지. [공식 배포](https://ridicorp.com/ridibatang/) |
| Gmarket Sans | Medium 500 | SIL OFL, G마켓. [공식 배포](https://corp.gmarket.com/fonts/) |
| 나눔스퀘어 네오 | Regular 400 | 네이버·네이버문화재단 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔스퀘어라운드 | Regular 400 | 네이버·네이버문화재단 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 마루부리 | Regular 400 | 네이버·네이버문화재단 마루부리 라이선스. [공식 조건](https://help.naver.com/service/30048/contents/25663?lang=ko&osType=COMMONOS) |
| LINE Seed KR | Regular 400 | SIL OFL 1.1, LINE. [공식 배포](https://seed.line.me/index_kr.html) |
| 강원교육모두체 | Light, 공식 TTF | 강원특별자치도교육청 배포 조건. 웹 사용 허용, 출처 표기 권장, 글꼴 자체 유료 양도·판매 금지. 교육청 공식 Windows 패키지에서 Light TTF를 선택해 원본 그대로 사용; 저장소에 폰트 파일을 재배포하지 않음. [공식 조건](https://www.gwe.go.kr/main/content.do?key=m2307211207715) |
| 경기천년바탕 | Regular 400 | 경기도 서체 이용조건. 웹 사용 및 프로그램 탑재·배포 허용, 글꼴 자체 판매·유료 양도 금지. [공식 조건](https://www.gg.go.kr/contents/contents.do?ciIdx=679&menuId=2457) |

실제 선택 가능한 폰트 목록과 해금 조건의 기준은 Backend의 `FONT_TIERS` 및 `available_fonts` 응답이다. 시안의 폰트 미리보기와 서버의 사용자별 해금 정책을 혼동하지 않는다.

## 5. 적용 및 라이선스

- CSS의 `@font-face`와 폰트 파일을 함께 이동할 때 상대 경로를 유지한다.
- 시안의 부분 글꼴 및 `unicode-range` 설정을 유지한다.
- 실제 사용자 콘텐츠의 한글·영문·숫자 글리프 커버리지를 확인하고, Canvas 렌더링 전 필요한 폰트 로드를 완료한다.
- 폰트 파일을 추출하거나 공식 전체본으로 교체할 때 해당 배포본의 저작권 고지와 라이선스 전문을 함께 보관한다.
- 폰트명 보호 조건과 재배포 조건은 원 제공자의 라이선스를 따른다.

상세 라이선스 전문 및 서비스 전체 폰트 관리 기록은 [FONT_LICENSES.md](../FONT_LICENSES.md)와 [폰트별 권리자 고지](../../backend/server/static/fonts/licenses/NOTICE.md)를 참조한다. 디자인 ZIP과 서비스 정적 폰트 파일의 경로는 서로 다를 수 있으므로 실제 CSS의 `src` 경로를 기준으로 배포한다.
