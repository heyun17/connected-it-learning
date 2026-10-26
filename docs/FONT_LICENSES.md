# Webfont sources and licenses

학습 카드 폰트는 서비스 실행 중 외부 CDN에 의존하지 않는다.
빌드 또는 개발 컨테이너 시작 시 `backend/scripts/fetch_webfonts.py`가
고정된 Git commit의 WOFF2 파일을 `backend/server/static/fonts/`에 준비하고,
브라우저는 `/static/fonts/...` 경로에서 self-hosted 파일만 로드한다.

폰트 원본의 저작권과 상표권은 각 제공자에게 있다.
아래 표의 라이선스/이용조건을 기준으로 프로젝트에 포함하며,
폰트 파일 자체를 별도 상품으로 판매하지 않는다.

| 폰트 | 프로젝트 파일 | 이용 조건 / 라이선스 | 원 제공자 |
| --- | --- | --- | --- |
| Noto Sans KR | `NotoSansKR-Regular.woff2` | SIL Open Font License 1.1 | Google Noto |
| Pretendard | `Pretendard-Regular.woff2` | SIL Open Font License 1.1 | Kil Hyung-jin / Pretendard |
| NanumSquare | `NanumSquare-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| NanumMyeongjo | `NanumMyeongjo-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| NanumBarunGothic | `NanumBarunGothic-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| RIDIBatang | `RIDIBatang-Regular.woff2` | 무료 사용 및 라이선스 고지 조건의 재배포 허용, 폰트 자체 유료 판매 금지 | RIDI |
| Gmarket Sans | `GmarketSans-Medium.woff2` | Gmarket Sans 이용조건에 따른 무료 사용, 폰트 자체 판매 금지 | Gmarket |
| NanumSquare Neo | `NanumSquareNeo-Regular.woff2` | NAVER 글꼴 라이선스 | NAVER |
| NanumSquareRound | `NanumSquareRound-Regular.woff2` | NAVER 나눔글꼴 라이선스 | NAVER |
| MaruBuri | `MaruBuri-Regular.woff2` | NAVER 글꼴 라이선스 | NAVER |
| LINE Seed KR | `LINESeedKR-Regular.woff2` | SIL Open Font License 1.1 | LINE / LY Corporation |
| 강원교육모두체 | `GangwonEduAll-Regular.woff2` | 강원특별자치도교육청 배포 조건에 따른 사용 | 강원특별자치도교육청 |
| 경기천년바탕 | `GyeonggiBatang-Regular.woff2` | 경기도 서체 이용조건에 따른 사용 | 경기도 |

## Authoritative references

- Noto: https://fonts.google.com/noto/specimen/Noto+Sans+KR
- Pretendard license: https://github.com/orioncactus/pretendard/blob/main/LICENSE
- NAVER 글꼴: https://hangeul.naver.com/font
- RIDI 리디바탕: https://ridicorp.com/ridibatang/
- Gmarket Sans: https://gds.gmarket.co.kr/brand/typeface
- LINE Seed: https://seed.line.me/index_kr.html
- 강원교육서체: https://www.gwe.go.kr/
- 경기천년체: https://www.gg.go.kr/

## Artifact sources

재현 가능한 빌드를 위해 다운로드 URL은 mutable branch가 아니라 commit SHA에 고정한다.
대부분의 WOFF2 변환본은 공개 font archive mirror를 사용하며,
라이선스 판단은 위 원 제공자의 조건을 기준으로 한다.

최종 학습 데이터가 확정되면 해당 데이터의 전체 문자 집합을 추출해
13개 폰트의 glyph coverage를 마지막으로 검증한다.
