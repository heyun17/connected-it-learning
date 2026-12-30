# 디자인 v4 서비스 통합

## 1. 통합 목적

디자인 핸드오프 v4를 기존 Connected IT Learning 서비스에 적용하고, 기존 FastAPI Backend, PostgreSQL 데이터 모델, 사용자 세션 및 학습 API를 유지하면서 최종 UI를 통합한다.

디자인 시안은 독립 HTML 기반으로 제작되었지만 실제 서비스는 FastAPI와 Jinja2를 사용하므로, 시안의 화면 구성과 스타일을 기존 페이지 경로 및 브라우저 스크립트에 맞춰 이식했다.

### 통합 원칙

- 기존 Backend 및 DB 구조 유지
- 기존 사용자 세션 및 학습 API 유지
- Jinja2 기반 서버 렌더링 유지
- HTML, CSS, Vanilla JavaScript 사용
- Fetch API를 통한 기존 API 연동
- 사용자별 학습 데이터와 설정의 서버 영속성 유지
- 디자인 시안의 샘플 데이터와 실제 서비스 데이터 분리

## 2. 최종 화면 구성

디자인 v4 통합 결과는 다음과 같다.

| 화면 | 서비스 경로 | 적용 디자인 | 상태 |
|---|---|---|---|
| 대문·로그인 | `/` | Editorial v16 | 완료 |
| 학습 범위 | `/scope` | Learning Scope v12 | 완료 |
| 홈 | `/home` | Interior v52 | 완료 |
| 학습 | `/learn` | Interior v52 | 완료 |
| 통계 | `/stats` | Interior v52 | 완료 |
| 인증샷 | `/shot` | Interior v52 | 완료 |
| 설정 | `/settings` | Interior v52 | 완료 |
| 이벤트 | `/event` | Interior v52 | 완료 |

내부 화면은 공통 디자인 시스템과 JavaScript를 활용하면서 서버에서는 페이지별 경로로 제공한다.

## 3. 기술적 통합 구조

```text
Browser
  ├─ HTML / Jinja2
  ├─ CSS
  ├─ Vanilla JavaScript
  ├─ Fetch API
  ├─ Self-hosted Fonts
  └─ Static MP3
       │
       ▼
     FastAPI
       ├─ routes/pages.py
       │    ├─ Login
       │    ├─ Scope
       │    ├─ Home
       │    ├─ Learning
       │    ├─ Statistics
       │    ├─ Poster
       │    ├─ Settings
       │    └─ Event
       ├─ routes/api.py
       │    ├─ Session
       │    ├─ Learning
       │    ├─ Review
       │    └─ Display Settings
       └─ routes/design_v4.py
            ├─ Dashboard
            ├─ Font Selection
            └─ Ornament Management
       │
       ▼
   PostgreSQL
```

기존 FastAPI 애플리케이션의 세션과 데이터 처리 로직을 유지하고 화면 계층을 교체하는 방식을 선택했다.

React나 Vue로 전면 재작성하지 않아 프론트엔드 프레임워크와 별도 빌드 환경을 추가하지 않았다.

## 4. 화면별 구현 내용

### 4.1 대문 및 로그인

경로: `/`

파일:
- `templates/login.html`
- `static/js/login.js`

주요 기능:
- 서비스 소개 및 대문 디자인
- 사용자 이름 입력
- 기존 사용자 조회
- 신규 사용자 생성
- 로그인 상태에 따른 페이지 이동
- 기존 세션 유지

사용자 이름 입력은 현재 사용자 선택 방식이며 비밀번호 기반 인증은 아니다.

로그인 후 학습 범위가 설정되지 않은 사용자는 `/scope`로 이동한다.

### 4.2 학습 범위 선택

경로: `/scope`

파일:
- `templates/scope.html`
- `static/js/scope.js`

최초 로그인 시 학습 범위를 선택한다.

| 범위 | 용어 수 |
|---|---:|
| 필수 | 605개 |
| 전체 | 1,049개 |

실제 원장의 범위별 용어 수를 서버에서 조회해 화면에 표시한다.

선택 결과는 기존 `PUT /api/settings`로 저장한다.

### 4.3 홈

경로: `/home`

파일:
- `templates/home.html`
- 디자인 v4 내부 화면 리소스

주요 기능:
- 오늘 신규 학습 현황
- 복습 잔여량
- 오늘 학습 완료 상태
- 학습 시작
- 이어하기
- 통계 및 주요 화면 이동

서버에서 계산한 학습 현황을 사용하며 브라우저의 임의 고정값을 사용하지 않는다.

### 4.4 학습

경로: `/learn`

파일:
- `templates/learning.html`
- `static/js/learning.js`

주요 기능:
- 3단계 학습 카드
- 카드 앞면과 뒷면
- 용어 및 풀네임 발음
- Again / Good / Easy 평가
- 이전 평가 수정
- 이전 카드 이동
- 학습 중단 및 이어하기
- 학습 완료 화면

기존 FSRS 스케줄링과 Review Log 저장 구조를 유지한다.

### 4.5 통계

경로: `/stats`

주요 기능:
- 누적 학습 현황
- 일별 학습 활동
- 학습 단계별 현황
- 복습 및 기억 상태
- 인증샷 진입

통계는 서버의 사용자별 학습 기록을 기반으로 구성한다.

### 4.6 인증샷

경로: `/shot`

주요 기능:
- 학습 기록 기반 포스터 생성
- 서울 기준 학습 날짜
- 연속 학습일 및 누적 학습량
- 연결 용어 및 관계 정보
- Canvas 기반 이미지 렌더링
- PNG 저장

별도의 학습 기록을 생성하지 않고 기존 Review Log를 활용한다.

포스터 생성용 정적 리소스는 `static/design-v4/poster.html`을 사용한다.

### 4.7 설정

경로: `/settings`

주요 기능:
- 학습 범위 및 하루 신규 학습량
- 사용자별 표시 정보
- 사용자별 폰트 선택
- 글자 크기 조정
- 해금 상태 표시

학습 설정과 화면 표시 설정은 기존 API를 통해 각각 저장한다.

### 4.8 크리스마스 이벤트

경로: `/event`

주요 기능:
- 크리스마스 트리
- 오너먼트 획득 현황
- 슬롯별 오너먼트 장착
- 사용자별 이벤트 상태 저장

이벤트 데이터는 사용자별 `user_unlocks`를 활용한다.

시연을 위해 별도로 구성한 가상 학습 이력 및 오너먼트 수량은 실제 운영 획득 조건과 구분한다.

## 5. API 통합

기존 API 계약을 유지하고 디자인 v4 전용 API를 추가했다.

| 기능 | Method | Endpoint |
|---|---|---|
| 로그인 | POST | `/api/session/login` |
| 세션 확인 | GET | `/api/session` |
| 로그아웃 | POST | `/api/session/logout` |
| 학습 설정 | PUT | `/api/settings` |
| 현재 카드 | GET | `/api/learning/current` |
| 학습 평가 | POST | `/api/learning/rate` |
| 평가 수정 조회 | GET | `/api/learning/rating/{review_id}` |
| 평가 수정 | PUT | `/api/learning/rating/{review_id}` |
| 화면 설정 조회 | GET | `/api/display-settings` |
| 화면 설정 저장 | PUT | `/api/display-settings` |
| 디자인 대시보드 | GET | `/api/design-v4/dashboard` |
| 오너먼트 장착 | POST | `/api/design-v4/ornaments` |
| 폰트 선택 | PUT | `/api/design-v4/font` |

### API 통합 시 유지한 사항

- 기존 사용자 세션 및 쿠키
- 사용자별 데이터 격리
- `term_id` 기반 카드 식별
- FSRS 평가 및 복습 일정
- 평가 수정 시 revision 검증
- 폰트 해금 여부 서버 검증
- 이벤트 오너먼트 장착 가능 여부 서버 검증

## 6. 정적 리소스 통합

정적 파일은 FastAPI의 `/static` 경로를 통해 제공한다.

```text
backend/server/static/
├─ css/
├─ js/
├─ design-v4/
│   ├─ fonts/
│   ├─ poster.html
│   └─ ...
└─ audio/
    ├─ term/
    └─ full_name/
```

### 적용 리소스

- 디자인 v4 CSS
- Vanilla JavaScript
- 내장 폰트
- 인증샷 포스터 템플릿
- 용어 발음 MP3
- 풀네임 발음 MP3

음원은 총 1,543개이며 용어 1,049개와 풀네임 494개로 구성한다.

음원 제작 및 검수 과정은 `docs/audio-production.md`에서 관리한다.

폰트 라이선스는 `docs/FONT_LICENSES.md`에서 관리한다.

## 7. 통합 과정에서 해결한 문제

| 문제 | 조치 |
|---|---|
| 대문 대신 홈이 먼저 표시되는 문제 | 기본 진입 경로 및 페이지 라우팅 수정 |
| 최초 로그인 시 학습 범위 선택 누락 | 범위 미설정 사용자 이동 흐름 정리 |
| 인증샷 날짜 표시 문제 | 서울 기준 학습일 적용 |
| 인증샷 레이아웃 및 출력 비율 문제 | 포스터 렌더링 및 PNG 출력 수정 |
| 이벤트 오너먼트 수량 표시 문제 | 서버 해금 데이터와 화면 집계 연결 |
| 사용자별 폰트 적용 문제 | 폰트 해금 상태 및 선택 API 연결 |
| 부자연스러운 음원 재생 | 한글·한영 혼용 음원 제외 처리 |

## 8. 로컬 통합 및 시연 결과

2026년 12월 11일 부트캠프 노트북의 로컬 Docker 환경에서 최종 시연을 완료했다.

### 확인 완료

- [x] 대문 진입
- [x] 사용자 로그인 및 로그아웃
- [x] 최초 학습 범위 선택
- [x] 홈 화면
- [x] 신규 학습 및 복습
- [x] 3단계 학습 카드
- [x] 통계 화면
- [x] 인증샷 생성 및 PNG 저장
- [x] 사용자별 설정
- [x] 폰트 선택 및 해금 화면
- [x] 크리스마스 이벤트
- [x] 오너먼트 장착
- [x] MP3 발음 재생

### 시연 계정

| 계정 | 시연 목적 |
|---|---|
| 1단계 | 학습 이력이 없는 신규 사용자 |
| 2단계 | 일부 학습 이력과 해금 상태 |
| 3단계 | 누적 학습 및 다양한 해금 상태 |

시연 계정의 학습 이력과 해금 데이터는 비교 시연을 위해 별도로 구성한 데이터다. 실제 사용자 학습 성과로 해석하지 않는다.

## 9. AWS 운영 검증 결과

로컬 통합 및 시연 완료와 AWS 운영 배포 검증을 구분한다. 실제 EC2·Private RDS 연결, 핵심 학습 흐름 및 데이터 저장은 확인했으며 운영은 2026-12-18 종료했다.

- [x] FastAPI와 Private RDS 연결 및 Health Check
- [x] 운영 용어·관계 데이터 적재 및 조회
- [x] 로그인·신규 학습·평가 저장 및 FSRS 데이터 일관성 검사
- [ ] MP3 정적 파일 전체 제공 및 내장 폰트 전수 확인
- [ ] 인증샷 생성 및 다운로드, 이벤트 상태 저장 및 재접속의 전체 회귀
- [ ] 모바일 화면 및 브라우저 호환성 전수 검증
- [ ] 학습 직후 통계 화면 이동 문제 해결 및 재검증
- [ ] 공개 HTTPS 환경 전체 사용자 흐름(미구축)

상세 운영 결과는 [배포 및 운영](../deployment-operations.md)을 참조한다.

## 10. 관련 문서

| 문서 | 관리 내용 |
|---|---|
| `DESIGN.md` | 디자인 시스템 및 화면 설계 |
| `ASSETS.md` | 이미지·폰트·정적 리소스 |
| `docs/feature-spec.md` | 기능 및 사용자 동작 명세 |
| `docs/architecture.md` | 전체 시스템 아키텍처 |
| `docs/data-model.md` | PostgreSQL 데이터 모델 |
| `docs/audio-production.md` | TTS 제작 및 음원 검수 |
| `docs/FONT_LICENSES.md` | 폰트 라이선스 |
| `docs/demo-guide.md` | 로컬 시연 절차 및 AWS 종료 후 안내 |

## 11. 통합 완료 기준

디자인 v4 통합은 기존 FastAPI 서비스의 세션·학습·데이터 처리 구조를 유지하면서 최종 화면을 연결하고 로컬 시연까지 완료한 상태를 기준으로 한다.

AWS 배포·RDS 연결·데이터 적재 및 핵심 사용자 흐름 검증은 완료했다. AWS 환경 전체 UI 회귀는 별도 미검증 범위이며 현재 로컬 시연을 사용한다.
