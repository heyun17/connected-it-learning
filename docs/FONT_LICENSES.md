# Webfont sources and licenses

학습 카드 폰트는 서비스 실행 중 외부 CDN에 의존하지 않는다.
빌드 또는 개발 컨테이너 시작 시 `backend/scripts/fetch_webfonts.py`가
12종의 고정 Git commit WOFF2 및 강원교육청 공식 Light TTF를 `backend/server/static/fonts/`에 준비하고,
브라우저는 `/static/fonts/...` 경로에서 self-hosted 파일만 로드한다.

폰트 원본의 저작권과 상표권은 각 제공자에게 있다.
아래 표의 라이선스/이용조건을 기준으로 프로젝트에 포함하며,
폰트 파일 자체를 별도 상품으로 판매하지 않는다.

| 폰트 | 프로젝트 파일 | 이용 조건 / 라이선스 | 원 제공자 |
| --- | --- | --- | --- |
| Noto Sans KR | `NotoSansKR-Regular.woff2` | SIL Open Font License 1.1 | Google Noto |
| Pretendard | `Pretendard-Regular.woff2` | SIL Open Font License 1.1 | Kil Hyung-jin / Pretendard |
| NanumSquare | `NanumSquare-Regular.woff2` | NAVER 글꼴 라이선스 (SIL OFL 1.1) | NAVER |
| NanumMyeongjo | `NanumMyeongjo-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| NanumBarunGothic | `NanumBarunGothic-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| RIDIBatang | `RIDIBatang-Regular.woff2` | 무료 사용 및 라이선스 고지 조건의 재배포 허용, 폰트 자체 유료 판매 금지 | RIDI |
| Gmarket Sans | `GmarketSans-Medium.woff2` | SIL Open Font License 1.1 | Gmarket |
| NanumSquare Neo | `NanumSquareNeo-Regular.woff2` | NAVER 글꼴 라이선스 (SIL OFL 1.1) | NAVER |
| NanumSquareRound | `NanumSquareRound-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| MaruBuri | `MaruBuri-Regular.woff2` | NAVER 글꼴 라이선스 (SIL OFL 1.1) | NAVER |
| LINE Seed KR | `LINESeedKR-Regular.woff2` | SIL Open Font License 1.1 | LINE / LY Corporation |
| 강원교육모두체 | `GangwonEduAll-Light.ttf` | 공식 배포본 Light TTF, 웹 사용 허용, 서체 자체 유료 양도·판매 금지 | 강원특별자치도교육청 |
| 경기천년바탕 | `GyeonggiBatang-Regular.woff2` | 경기도 서체 이용조건에 따른 사용 | 경기도 |

## 저작권 및 라이선스 전문

[폰트별 권리자 고지 및 라이선스](../backend/server/static/fonts/licenses/NOTICE.md)는 서비스와 함께 제공한다. OFL 전문은 공통 파일로 관리하며 원 제공자의 고지·Reserved Font Name을 함께 보존한다. 폰트 사용 허가는 프로젝트 코드의 재사용 허가와 별개다.

## Authoritative references

- Noto: https://fonts.google.com/noto/specimen/Noto+Sans+KR
- Pretendard license: https://github.com/orioncactus/pretendard/blob/main/LICENSE
- NAVER 글꼴: https://hangeul.naver.com/font
- RIDI 리디바탕: https://ridicorp.com/ridibatang/
- Gmarket Sans: https://corp.gmarket.com/fonts/
- LINE Seed: https://seed.line.me/index_kr.html
- 강원교육서체: https://www.gwe.go.kr/main/content.do?key=m2307211207715
- 경기천년체: https://www.gg.go.kr/contents/contents.do?ciIdx=679&menuId=2457

## Artifact sources

12종 WOFF2의 다운로드 URL은 mutable branch 대신 commit SHA에 고정한다. 강원교육모두체는 교육청 공식 배포 URL을 사용하므로 고정 commit이 아닌 원 제공자의 최신 배포본을 받는다.
대부분의 WOFF2 변환본은 공개 font archive mirror를 사용하며,
라이선스 판단은 위 원 제공자의 조건을 기준으로 한다.

### 강원교육모두체 공식 파일 사용

- 공식 Windows 패키지: https://www.gwe.go.kr/cmm/fileDown.do?key=49&type=fileMng
- `fetch_webfonts.py`는 ZIP 또는 TTF에서 이름·굵기를 확인해 강원교육모두체 Light TTF만 선택한다. 원본 바이트를 그대로 저장하고 WOFF2로 재변환하지 않는다.
- 학습 화면과 디자인 v4는 모두 `/static/fonts/GangwonEduAll-Light.ttf`를 참조한다. 해당 원본 파일은 Git 추적 대상이 아니다.
- 교육청 사이트에 접속할 수 없으면 공식 사이트에서 직접 받은 ZIP/TTF에 `GANGWON_FONT_ARCHIVE` 환경변수로 경로를 지정한 후 `python backend/scripts/fetch_webfonts.py`를 실행할 수 있다. Docker 빌드 전에 검증된 Light TTF를 `backend/server/static/fonts/GangwonEduAll-Light.ttf`에 준비해도 된다. 제3자 미러로 자동 대체하지 않는다.
- 교육청 공식 다운로드 링크는 확인했으나 본 변경 시점의 실제 ZIP/TTF 다운로드는 네트워크 제한으로 검증되지 않았다. 선택 로직과 CSS 경로는 테스트용 글꼴로 검증했다.

최종 학습 데이터가 확정되면 해당 데이터의 전체 문자 집합을 추출해
13개 폰트의 glyph coverage를 마지막으로 검증한다.
