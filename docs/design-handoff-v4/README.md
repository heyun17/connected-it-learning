# Connected IT Learning 디자인 인계

디자인 기준 HTML 세 개와 적용 문서를 한 묶음으로 전달한다. ZIP의 독립 HTML은 브라우저에서 직접 열어 시안의 레이아웃과 반응형 동작을 확인할 수 있다. 실제 서비스 실행은 ZIP 미리보기와 구분하며, 저장소의 FastAPI 애플리케이션과 PostgreSQL을 사용한다.

## 디자인 원본

| 파일 | 용도 |
| --- | --- |
| `connected-it-landing-editorial-v16.html` | 서비스 기본 대문. 중앙 소개와 로그인, 하단 학습·복습·인증 예시 |
| `connected-it-learning-interior-v52.html` | 홈, 학습, 통계, 인증샷, 크리스마스 이벤트, 설정 디자인 |
| `learning-scope-final-v12.html` | 최초 학습 범위 선택. 필수·전체 2개 범위 구성 |
| [화면과 상태](DESIGN.md) | 공통 규칙, 화면별 레이아웃, 반응형 및 상태 전환 |
| [서비스 이식](INTEGRATION.md) | FastAPI/Jinja 연결, API 및 데이터 범위, 통합·검증 결과 |
| [폰트와 의존 리소스](ASSETS.md) | 내장 및 별도 리소스, 폰트, 라이선스, 적용 방법 |

## 디자인 시안과 실제 서비스의 차이

- **디자인 ZIP**: 독립 HTML로 화면 레이아웃, 시각 상태 및 반응형 구성을 확인한다. ZIP 안의 샘플 데이터와 화면 전환은 시안 확인용이며 실제 사용자 데이터나 서버 API를 사용하지 않는다.
- **GitHub 서비스 구현**: 기존 FastAPI 페이지 라우트, Jinja2 템플릿, 세션, PostgreSQL 및 API에 디자인을 통합한다.
- **로컬 실행**: Docker Compose로 FastAPI와 로컬 PostgreSQL을 실행해 실제 로그인·학습·저장 흐름을 검증한다.
- **AWS 운영 환경**: FastAPI·Private RDS 연결 및 로그인·신규 학습·평가 저장을 검증했다. 전체 화면 및 기능 회귀는 미실시 상태이며, 2026-12-18 인프라 철거 이후 시연은 로컬 환경에서 수행한다.

ZIP의 독립 범위 선택 화면은 시안 내 상태를 표시한다. 실제 서비스에서는 선택 결과를 서버 API로 저장한 후 홈으로 이동한다.

## 저장소 적용 위치

디자인 v4를 적용한 실제 서비스 파일은 다음과 같다.

```text
backend/server/
├─ templates/
│  ├─ login.html
│  ├─ scope.html
│  ├─ design_v4.html
│  └─ design_v4_tree.html
└─ static/
   └─ design-v4/
      ├─ fonts/
      ├─ interior.js
      ├─ poster.html
      └─ 기타 이미지·폰트 리소스
```

- 대문: `/` → `templates/login.html`
- 최초 학습 범위: `/scope` → `templates/scope.html`
- 내부 화면: `/home`, `/learn`, `/stats`, `/shot`, `/settings`, `/event` → 공통 내부 템플릿과 디자인 v4 스크립트

원본 디자인 HTML과 실제 서비스 템플릿은 목적이 다르므로 같은 파일로 취급하지 않는다. 실제 API, 사용자 세션, 학습 큐, FSRS, 기록 및 설정 저장은 FastAPI와 PostgreSQL이 담당한다.

## 이벤트

크리스마스 이벤트는 서울 기준 2026년 12월 10일부터 31일까지 운영하도록 구현했다. 실제 학습 기록과 당일 목표 달성 기록을 사용하며, 오너먼트 장착 위치와 디자인은 사용자별 해금 데이터로 저장한다. 로컬 시연용으로 별도 주입한 계정 데이터는 실제 획득 이력과 구분한다.

## 관련 문서

- [디자인 통합 결과](INTEGRATION.md)
- [기능 명세](../feature-spec.md)
- [시스템 아키텍처](../architecture.md)
- [폰트 라이선스](../FONT_LICENSES.md)
