# Connected IT Learning 디자인 인계

디자인 기준 HTML 세 개와 적용 문서를 한 묶음으로 전달한다. 압축을 푼 후 아래 HTML을 브라우저에서 직접 열 수 있다.

| 파일 | 용도 |
| --- | --- |
| `connected-it-landing-editorial-v16.html` | 서비스 기본 대문. 중앙 소개와 로그인, 하단 학습·복습·인증 예시 |
| `connected-it-learning-interior-v52.html` | 홈, 학습, 통계, 인증샷, 크리스마스 이벤트, 설정 디자인 |
| `learning-scope-final-v12.html` | 최초 학습 범위 선택. 기존 v10의 필수·전체 구성을 내부 v52의 화면 틀과 메뉴로 조정 |
| [화면과 상태](DESIGN.md) | 공통 규칙, 화면별 레이아웃, 반응형 및 상태 전환 |
| [서비스 이식](INTEGRATION.md) | FastAPI/Jinja 연결, API 및 데이터 범위, 회귀 검증 |
| [폰트와 의존 리소스](ASSETS.md) | 내장 및 별도 리소스, 굵기, 라이선스, 적용 방법 |

서비스의 기본 대문 `/`에는 Editorial v16을 적용한다. 최초 학습 범위 선택은 `learning-scope-final-v12.html`을 기준으로 서버의 `/scope` 템플릿에 적용한다. ZIP에서 선택 완료를 누르면 선택한 범위가 내부 화면의 홈에 표시된다.

CSS·JavaScript·SVG·이미지·시안용 폰트의 대부분은 HTML에 내장되어 있다. Editorial v16, Interior v52, 범위 선택 v12에서 사용하는 공통 글꼴은 `fonts/fonts.css`로 연결했다. `fonts/`를 HTML과 같은 위치에 유지하면 세 화면 모두 인터넷 연결 없이 볼 수 있다.

서비스에 이식할 때는 HTML을 레이아웃·상태·컴포넌트 기준으로 사용한다. 세션, 권한, 학습 큐, FSRS, 기록, 설정 저장은 기존 FastAPI와 PostgreSQL이 담당한다. ZIP에는 서비스 백엔드 변경분이 없으며 GitHub에는 반영하지 않았다.


## 저장소 적용 위치

대문과 최초 범위 선택은 FastAPI 템플릿에, 내부 화면 전체는
`backend/server/templates/design_v4.html`에 적용했다. 원본 리소스와 인증샷
렌더러는 `backend/server/static/design-v4/`에 있다. 위의 파일명과 동작 설명은
디자인 ZIP 원본의 구성을 기록한다.

이벤트는 서울 기준 2026년 12월 10일부터 31일까지 참여할 수 있다. 실제 학습
기록과 당일 목표 달성 기록을 사용하며 장착 위치와 디자인은 계정에 저장된다.
