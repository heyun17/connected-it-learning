# 리소스와 폰트

## 포함 방식

| 구분 | 위치 |
| --- | --- |
| 대문·내부·학습 범위 HTML의 CSS 및 JS | 각 HTML의 `<style>`·`<script>` |
| 대문 그림 | Editorial v16의 인증 예시 사진은 대문 HTML의 WebP 데이터 URI에 들어 있다 |
| 내부 포스터·폰트 샘플 | v52의 홈 포스터 다섯 장과 글꼴 샘플은 내장 WebP |
| 아이콘·이벤트 SVG | v52 및 학습 범위 v12 내장 마크업과 JavaScript. 내비게이션 아이콘, 트리와 오너먼트가 포함된다 |
| 인증샷 | v52의 `#poster-source`에 UTF-8 HTML을 Base64로 내장. CSS·Canvas JS·폰트가 그 안에 포함된다 |
| 기존 CDN 웹폰트 | Editorial v16, Interior v52, 범위 선택 v12에서 `fonts/fonts.css`를 로드한다. Gowun Batang 700, Gowun Dodum 400, Noto Sans KR 가변 WOFF2를 동봉했다 |
| 학습 콘텐츠 | 실제 용어 미디어, 발음 MP3와 데이터는 기존 서비스의 콘텐츠로 연결 |

대문 그림과 내부 포스터는 전달받은 디자인 파일의 내장 이미지를 그대로 사용했다. ZIP에는 동일 그림이나 SVG 파일을 따로 추가하지 않았다.

## 기본 글꼴

| 폰트 | 굵기 | 용도·적용 | 라이선스 |
| --- | --- | --- | --- |
| Gowun Batang | 700 | 대문 한국어 제목, 내부 제목·숫자. v52의 `Preview Batang` 별칭은 부분 글꼴이며 전체 글리프는 같은 계열로 폴백 | SIL OFL 1.1. [전문](fonts/GowunBatang-OFL.txt) |
| Gowun Dodum | 400 | 대문과 내부 UI, Masthead·Settings 내장 별칭 포함. 동적으로 표시하는 문구는 전체 글꼴의 커버리지를 사용 | SIL OFL 1.1. [전문](fonts/GowunDodum-OFL.txt) |
| Gloock | 400 | Editorial v16의 Login, 범위 선택 v12의 영문 제목. 대문과 범위 선택에 내장 | SIL OFL 1.1. [전문](fonts/Gloock-OFL.txt) |
| Noto Sans KR | 400, 500, 600, 700 | 카드·통계·설정의 UI와 기본 학습 글꼴. `Preview Sans` 부분 글꼴과 `NotoSansKR-Variable.woff2` 조합. 가변 파일은 100–900을 제공 | SIL OFL 1.1. [전문](fonts/NotoSansKR-OFL.txt) |
| Anton | 400 | 인증샷의 큰 숫자와 영문 표시. 인증샷에 내장 | SIL OFL 1.1. [전문](fonts/Poster-font-notices.txt) |
| Liberation Sans | 700 | 인증샷의 라틴 글자·수치. 인증샷에 내장 | SIL OFL 1.1 및 파일의 저작권 고지. [전문](fonts/Poster-font-notices.txt) |
| Poster Korean | 500, 700 | 인증샷에 내장된 Pretendard 기반 한글 레이블용 서브셋 | SIL OFL 1.1. [전문](fonts/Poster-font-notices.txt) |
| 시스템 폴백 | OS 제공 굵기 | Malgun Gothic, Noto Sans/Serif CJK KR, Georgia, system-ui 등. CSS에서만 참조 | OS 또는 해당 배포본의 라이선스 적용 |

## 학습 폰트 옵션

굵기는 v52에 내장된 파일의 실제 굵기다. 시안의 선택형 학습 폰트 `@font-face`가 400으로 매핑한 항목도 있다. 외형을 보존하는 이식에서는 현재의 매핑을 기준으로 한다.

| 폰트 | 실제 굵기 | 권리자 조건 및 공식 출처 |
| --- | --- | --- |
| Pretendard | Regular 400 | SIL OFL 1.1. [공식 저장소](https://github.com/orioncactus/pretendard) |
| 나눔스퀘어 | Regular 400 | 네이버·네이버문화재단의 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔명조 | Regular 400 | 네이버·네이버문화재단의 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔바른고딕 | Regular 400 | 네이버·네이버문화재단의 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 리디바탕 | Regular 400 | SIL OFL 1.1, 리디주식회사 저작권 및 고지. [공식 배포](https://ridicorp.com/ridibatang/) |
| Gmarket Sans | Medium 500 | SIL OFL, G마켓. [공식 배포](https://corp.gmarket.com/fonts/) |
| 나눔스퀘어 네오 | Regular 400 | 네이버·네이버문화재단의 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 나눔스퀘어라운드 | Regular 400 | 네이버·네이버문화재단의 나눔글꼴 라이선스. [공식 배포](https://hangeul.naver.com/font) |
| 마루부리 | Regular 400 | 네이버·네이버문화재단의 마루부리 라이선스. [공식 조건](https://help.naver.com/service/30048/contents/25663?lang=ko&osType=COMMONOS) |
| LINE Seed KR | Regular 400 | SIL OFL 1.1, LINE. [공식 배포](https://seed.line.me/index_kr.html) |
| 강원교육모두체 | Light, 내장 메타데이터 200 | 강원특별자치도교육청은 웹 사용을 허용하고 출처 표기를 권장하며 글꼴의 유료 양도·판매를 금지한다. 공개 안내에서 파일 변환·재배포 조건은 확인되지 않아 서비스에 배포할 글꼴은 권리자 배포본과 조건을 확인한다. [공식 조건](https://www.gwe.go.kr/main/content.do?key=m2307211207715) |
| 경기천년바탕 | Regular 400 | 경기도는 웹 사용과 프로그램 탑재·배포를 허용하며 글꼴 자체의 판매·유료 양도를 금지한다. [공식 조건과 웹폰트](https://www.gg.go.kr/contents/contents.do?ciIdx=679&menuId=2457) |

## 적용

- CSS의 `@font-face`와 폰트 파일을 옮길 때 상대 경로를 유지한다. 내장 부분 글꼴이 포함된 시안의 `unicode-range`도 유지한다. 앱에서는 폰트 선택 변경을 학습 영역의 글꼴 변수에 적용하고, API가 허용하는 옵션을 사용한다.
- 배포본에서 폰트를 추출하거나 공식 전체본으로 교체할 때 해당 배포본의 저작권 전문·라이선스를 동반하고, 폰트명 보호 조건과 한글·영문·숫자 커버리지를 확인한다. ZIP의 전체 웹폰트 세 종은 Google Fonts 공식 원본을 같은 글리프로 WOFF2 압축한 것이다. [원본](https://github.com/google/fonts/tree/main/ofl)
- 카드 PNG는 Anton, Liberation Sans와 Poster Korean을 사용한다. 고정 레이블용 한글 서브셋에 실제 관계 설명에서 쓰는 글자가 없을 수 있으므로, 실제 데이터용 한글 폴백과 Canvas 렌더링 전 폰트 로드를 확인한다.
