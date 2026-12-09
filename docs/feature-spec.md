# Feature Specification

## 1. 문서 목적

이 문서는 Connected IT Learning의 **현재 구현된 사용자 기능과 동작 규칙**을 정리한다.

- 서비스 정책과 결정 배경: `docs/decisions.md`
- 데이터베이스 구조와 제약조건: `docs/data-model.md`
- 시스템 구성: `docs/architecture.md`
- 배포·운영 방법: `docs/deployment-operations.md`
- 장애 대응: `docs/troubleshooting.md`

최종 학습 데이터에 의존하는 항목은 구현 완료 상태와 구분해서 표시한다.

## 2. 사용자 흐름

기본 사용자 흐름은 다음과 같다.

```text
사용자 이름 입력
→ 기존 사용자 조회 또는 신규 사용자 생성
→ 최초 학습 범위 선택
→ 기본 화면
→ 학습 시작
→ 신규 카드 최초 1회 학습
→ FSRS 복습
→ 오늘 학습 완료
```

현재 사용자 이름 입력은 보안 인증이 아니라 **사용자 선택 기능**이다.

- 앞뒤 공백 제거
- 대소문자 구분 없이 동일 사용자 조회
- 세션에는 `user_id`와 사용자 이름 저장
- 로그아웃 시 세션만 종료
- 이미 저장된 학습 상태와 Review Log는 유지

## 3. 학습 범위와 하루 신규 학습량

사용자 학습 범위는 두 단계다.

| 사용자 선택 | 조건 |
| --- | --- |
| 필수 | `priority_level = 1` |
| 전체 | `priority_level <= 2` |

학습 범위는 **신규 학습 후보 선정에만 적용**한다.

이미 학습한 용어는 사용자가 범위를 바꾸더라도 기존 `user_term_progress`, Review Log, FSRS 상태와 `due_at`을 유지한다.

하루 신규 학습량은 사용자별로 설정하며, 학습 범위 또는 신규 학습량을 변경하면 해당 학습일의 신규 큐를 즉시 다시 계산한다.

## 4. 신규 학습 순서

기본 순서는 `glossary.learning_order`다.

강한 관계가 연결된 미학습 용어는 현재 학습 범위 안에서 기본 순서보다 앞으로 당길 수 있다.

- `강함`: 신규 학습 순서 조정에 사용
- `보통`, `약함`: 순서 변경에 사용하지 않음
- 강한 관계 연쇄 허용
- 동일 용어 중복 후보 제거
- 관계로 당긴 카드도 하루 신규 학습량에 포함
- 관계 후보가 끝나면 다시 `learning_order` 순서로 복귀

관계는 신규 학습 순서에만 관여하며 FSRS의 복습 시점은 변경하지 않는다.

## 5. 3단계 학습

### 5.1 1단계 — 이름과 정체 파악

기본 표시 정보:

- 용어
- 분류
- 용어 발음
- 풀네임
- 풀네임 발음
- 사전적 의미

오디오:

- 용어 발음 자동 2회 + 수동 재생
- 풀네임 발음 자동 2회 + 수동 재생

### 5.2 2단계 — IT 개념과 맥락 이해

기본 표시 정보:

- 용어
- 분류
- 용어 발음
- 풀네임
- 풀네임 발음
- 사전적 의미
- IT에서의 정의
- 자주 사용하는 곳

오디오:

- 용어 발음 자동 1회 + 수동 재생
- 풀네임 발음 자동 1회 + 수동 재생

### 5.3 3단계 — 핵심 내용과 실제 사용 이해

기본 표시 정보:

- 용어
- 분류
- 풀네임 발음
- IT에서의 정의
- 핵심 내용
- 자주 사용하는 곳
- 사용 예시
- 시각 자료(선택)

오디오:

- 자동 재생 없음
- 풀네임 수동 재생 제공
- 용어 발음은 기본 화면에서 표시하지 않음

## 6. 평가와 단계 전환

사용자 평가는 세 가지다.

| 버튼 | FSRS 평가 | 단계 처리 |
| --- | --- | --- |
| 다시 | Again | 현재 단계 유지 |
| 보통 | Good | 현재 단계 완료 |
| 쉬움 | Easy | 현재 단계 완료 |

1단계에서 Good/Easy를 선택해도 즉시 2단계 화면으로 이동하지 않는다.

**서로 다른 용어 100개의 1단계를 완료**하면:

- 기존 1단계 완료 용어를 2단계로 승격
- 이후 복습 시 2단계 화면 사용
- 사용자별 화면 표시 설정 해금

2단계에서 Good/Easy를 선택하면 이후 3단계로 진행한다.

3단계에는 별도 졸업 상태가 없으며 FSRS 일정에 따라 계속 복습한다.

## 7. 신규 학습과 복습

그날 배정된 신규 카드는 각각 최초 1회씩 먼저 노출한다.

```text
오늘의 신규 카드 최초 1회 노출
→ 신규 최초 노출 완료
→ due-now 복습
→ 필요 시 Learn Ahead
```

신규 카드 최초 노출 중에는 복습 카드가 화면에 끼어들지 않는다. 이때 FSRS가 계산한 `due_at` 자체는 변경하지 않는다.

### Learn Ahead

현재 즉시 복습할 카드가 없을 때:

- Learning / Relearning
- `due_at`이 현재 시각 기준 20분 이내

인 카드는 미리 복습할 수 있다.

일반 Review 상태의 미래 카드는 Learn Ahead 대상이 아니다.

### 하루 최대 평가 횟수

같은 용어는 한 학습일에 최대 5회 평가할 수 있다.

5번째 평가도 정상적으로 FSRS와 Review Log에 저장하며, 이후 그날 화면에서만 제외한다.

## 8. FSRS 복습

복습 일정은 `py-fsrs`가 담당한다.

- Again / Good / Easy 모든 평가를 즉시 FSRS에 반영
- 다음 `due_at` 저장
- 기본적으로 `due_at <= now` 카드 우선
- 여러 카드가 due인 경우 빠른 `due_at` 우선
- 관계 데이터는 FSRS 일정에 개입하지 않음

현재 기본 설정:

- desired retention: 0.90
- learning steps: 1분 → 10분
- relearning steps: 10분
- maximum interval: 36500일
- fuzzing: 활성화

## 9. 사용자별 화면 설정

서로 다른 용어 100개의 1단계를 완료하면 화면 설정을 사용할 수 있다.

설정 대상:

- 표시 정보
- 폰트
- 글자 크기

신규 용어의 최초 학습은 사용자 설정과 관계없이 기본 1단계 화면으로 시작한다.

## 10. 폰트 해금

| 조건 | 결과 |
| --- | --- |
| 첫 학습일의 오늘 학습 완료 | 1차 폰트 해금 |
| 7일 연속 오늘 학습 완료 | 2차 폰트 해금 |
| 서로 다른 카드 500개 학습 완료 | 3차 폰트 해금 |

500개 조건을 7일 연속 조건보다 먼저 달성하면 2차와 3차를 동시에 해금하고 특별 업적 메시지를 사용한다.

## 11. Domain Tag

현재 데이터 기준 Domain Tag는 10종이다.

- Computer Fundamentals
- Linux
- Network
- Software Development
- Web
- Data Systems
- Security
- Cloud
- Cloud Native
- AI

학습 카드 상단에서 태그명과 색상을 함께 표시하며 색상만으로 영역을 구분하지 않는다.

## 12. 관계 데이터

관계 유형은 8종이다.

- 구성
- 종류
- 동작 관련
- 데이터 흐름
- 선행 → 후행
- 대조 / 짝
- 함께 사용
- 관련

관계 강도:

- 강함
- 보통
- 약함

관계마다 설명을 저장한다.

관계 후보 생성은 다음 파이프라인으로 구현되어 있다.

```text
glossary
→ 관계 탐색용 문서
→ Gemini Embedding 2 cosine ranking
   + BM25 lexical ranking
→ RRF
→ Top-N 후보
→ 의미 판정 결과
→ 스키마 검증
→ 그래프 검증
```

후보 검색 점수는 관계 강도와 같은 의미가 아니다.

### 실제 관계 데이터 생성 현황

v239 기준 전체 13,663쌍의 의미 판정을 완료하였다.

| 항목 | 1차 판정 | 복원 반영 기준 |
| --- | ---: | ---: |
| 전체 후보 | 13,663 | 13,663 |
| 채택 | 11,077 | 11,112 |
| 제외 | 2,586 | 2,551 |
| 채택 중 약한 관계 | 723 | 735 |

제외 후보 전체를 재검토하여 35쌍을 복원하기로 결정하였다. 제외는 용어 삭제가 아니라 관계 미생성을 의미한다. 복원 기준 그래프 오류 및 경고는 각각 0건이다. 최종 판정 파일 반영, 적재 범위 확정, PostgreSQL 적재 및 실제 학습 경로 검증은 남아 있다.

## 13. 실제 학습 데이터 동기화

실제 학습 데이터의 canonical source는 Excel이다.

`term_id`는 영구 식별자로 유지한다.

동기화 CLI:

```bash
cd backend
python -m server.db.content_sync path/to/master.xlsx
```

기본 실행은 dry-run이다.

실제 적용:

```bash
python -m server.db.content_sync path/to/master.xlsx --apply
```

동작:

- 신규 `term_id`: INSERT
- 같은 `term_id`의 변경: UPDATE
- 동일 데이터: 유지
- master에서 사라진 DB 용어: MISSING으로 보고하고 자동 삭제하지 않음
- 같은 용어명의 다른 `term_id` 재사용: 충돌로 거부

v239 원장(전체 1,049개, 필수 605개, priority_level 2는 444개, Domain Tag 10종)의 영구 term_id 부여와 로컬 PostgreSQL 동기화 및 증분 변경 검증을 완료하였다. 애플리케이션 시작 시 개발용 데모 데이터를 자동 적재하지 않는다.

로컬 개발은 Docker Compose PostgreSQL, 운영은 Amazon RDS for PostgreSQL을 사용한다. 학습 기능과 영구 식별자 정책은 동일하게 유지한다.

## 14. 주요 HTTP 경로

### 페이지

| Method | Path | 역할 |
| --- | --- | --- |
| GET | `/` | 사용자 이름 입력 |
| GET | `/scope` | 최초 학습 범위 선택 |
| GET | `/home` | 기본 화면 |
| GET | `/learn` | 학습 화면 |
| GET | `/stats` | 통계 화면 골격 |
| GET | `/settings` | 설정 화면 |

### API

| Method | Path | 역할 |
| --- | --- | --- |
| POST | `/api/session/login` | 사용자 조회/생성 및 세션 시작 |
| POST | `/api/session/logout` | 세션 종료 |
| GET | `/api/session` | 현재 사용자 조회 |
| PUT | `/api/settings` | 학습 범위·하루 신규 학습량 변경 |
| GET/PUT | `/api/display-settings` | 화면 표시 설정 조회/저장 |
| GET | `/api/learning/current` | 현재 학습 카드 조회 |
| POST | `/api/learning/rate` | Again/Good/Easy 평가 |
| GET | `/api/glossary` | 용어 목록 |
| GET | `/api/glossary/{term_id}` | 용어 상세 |
| GET | `/api/categories` | 분류 목록 |
| GET | `/api/tags` | 태그 목록 |
| GET | `/api/relation-types` | 관계 유형 |
| GET | `/api/glossary/{term_id}/links` | 용어 관계 |
| GET | `/health` | 애플리케이션 + DB readiness. Docker healthcheck 및 외부 서비스 상태 확인에 사용 |

## 15. 실제 데이터 적용 및 검증 상태

### 완료

- [x] v239 영구 term_id 부여, 로컬 PostgreSQL 동기화 및 분류·태그 적재
- [x] 증분 동기화 검증
- [x] 임베딩 모델 Recall@K 비교 및 Gemini Embedding 2 선정
- [x] 관계 후보 13,663쌍 생성 및 의미 판정
- [x] 제외 후보 전수 재검토 및 35쌍 복원 결정
- [x] 애플리케이션 시작 시 자동 데모 시드 적재 제거

### 남은 작업

- [ ] 복원 결과의 최종 판정 파일 반영
- [ ] 약한 관계 포함 여부 및 적재 범위 확정
- [ ] 관계 데이터 PostgreSQL 적재
- [ ] 실제 관계 기반 신규 학습 경로 검증
- [ ] 내장 폰트 문자 커버리지 검증
- [ ] 실제 오디오 및 단계별 재생 규칙 검증
- [ ] 실제 데이터 기준 전체 학습 흐름 검증
- [ ] demo_seed.json 파일 제거 여부 확인
- [ ] AWS EC2 및 RDS 운영 환경에서 핵심 사용자 기능 검증

운영 인프라 및 배포 절차는 architecture.md 및 deployment-operations.md에서 관리한다.
