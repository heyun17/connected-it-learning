# Architecture

## 1. 목적

이 문서는 Connected IT Learning의 데이터 흐름과 최종 운영 기준의 애플리케이션·배포·모니터링 구조를 설명한다.

서비스 정책은 `docs/decisions.md`, 테이블 상세는 `docs/data-model.md`를 기준으로 한다.

## 2. 전체 구조

```text
Browser
  │
  │ HTML / CSS / Vanilla JavaScript
  │ Fetch API
  ▼
FastAPI
  ├─ Page Routes
  ├─ API Routes
  ├─ Learning / FSRS logic
  ├─ Relation retrieval / validation
  ├─ Content sync
  └─ Health Check
  │
  ▼
PostgreSQL
```

운영 환경:

```text
OCI
├─ OCI Monitoring
│  └─ Alarms / Notifications
├─ OCI Health Checks
│  └─ external → /health
└─ A1 VM
   └─ Docker Compose
      ├─ backend
      └─ database (PostgreSQL)
```

## 3. Backend 구조

```text
backend/server/
├─ main.py
├─ core/
│  ├─ config.py
│  ├─ fsrs_scheduler.py
│  ├─ learning_day.py
│  └─ new_learning.py
├─ db/
│  ├─ database.py
│  ├─ init_db.py
│  ├─ loader.py
│  └─ content_sync.py
├─ models/
│  └─ learning.py
├─ relations/
│  ├─ gemini_embeddings.py
│  ├─ retrieval.py
│  └─ validation.py
├─ routes/
│  ├─ api.py
│  └─ pages.py
├─ schemas/
│  └─ learning.py
├─ templates/
└─ static/
```

### main.py

- FastAPI 애플리케이션 생성
- SessionMiddleware 적용
- 정적 파일 mount
- API/Page router 연결
- `/health`
- 현재 개발 단계의 schema 생성 및 demo seed 로딩

최종 실제 데이터 전환 후 demo seed 자동 로딩은 제거 대상이다.

### routes/api.py

주요 책임:

- 사용자 세션
- 학습 범위 및 신규 학습량 설정
- 사용자별 화면 설정
- 현재 학습 카드 선택
- 학습 평가 처리
- Review Log 기록
- FSRS 상태 및 `due_at` 갱신
- 학습 단계 승격
- 용어/분류/태그/관계 조회

### routes/pages.py

Jinja2 페이지 렌더링과 브라우저 세션 기반 화면 진입 흐름을 담당한다.

### core/new_learning.py

`learning_order`와 강한 관계를 이용해 신규 학습 후보 순서를 구성한다.

### core/fsrs_scheduler.py

`py-fsrs`를 사용해 평가 결과를 FSRS 카드 상태와 다음 `due_at`으로 변환한다.

## 4. 데이터 모델

핵심 모델:

```text
Category ──< Glossary >──< TermTag >── Tag
                  │
                  ├──< GlossaryLink >── RelationType
                  │
                  └──< UserTermProgress >── User
                              │
                              └──< ReviewLog

User ──1 UserDisplaySettings
User ──< UserUnlock
```

주요 역할:

- `glossary`: 학습 용어 원본
- `categories`: 용어가 어느 영역에서 쓰이며 어떤 역할을 하는지 나타내는 단일 분류
- `tags`: Domain 등 다중 태그
- `glossary_links`: 용어 간 관계
- `users`: 사용자 선택 정보와 학습 기본 설정
- `user_term_progress`: 용어별 현재 단계와 FSRS 상태
- `review_logs`: 모든 평가 이벤트 기록
- `user_display_settings`: 화면 표시 설정
- `user_unlocks`: 폰트/업적성 해금 상태

## 5. 학습 요청 흐름

```text
GET /api/learning/current
  ↓
세션 사용자 확인
  ↓
오늘 신규 큐 존재?
  ├─ YES → 신규 카드
  └─ NO
      ↓
      due-now Review 조회
      ↓ 없으면
      Learning/Relearning Learn Ahead 확인
  ↓
학습 단계에 맞는 카드 응답
```

평가:

```text
POST /api/learning/rate
  ↓
현재 카드 확인
  ↓
하루 5회 제한 확인
  ↓
Again / Good / Easy
  ↓
py-fsrs
  ↓
FSRS state + due_at 저장
  ↓
ReviewLog INSERT
  ↓
필요 시 learning_stage 승격
  ↓
다음 카드 응답
```

## 6. 실제 학습 데이터 파이프라인

```text
Excel master
  │
  │ stable term_id
  ▼
학습 콘텐츠 의존성 검증
  ├─ 후행 glossary 용어 의존 후보
  ├─ 용어집 밖 전문어·제품·서비스명 후보
  ├─ common_usage / usage_example의 미학습 지식 의존
  └─ 의미 단위 최종 판정
  ▼
content_sync.py
  │
  ├─ dry-run: NEW / CHANGED / SAME / MISSING
  └─ --apply: INSERT / UPDATE
  ▼
PostgreSQL
```

중요 원칙:

- Excel이 canonical source
- 신규 카드가 미학습 전문어를 전제로 하지 않도록 콘텐츠 의존성 검증 후 DB 동기화
- `term_id` 재사용 금지
- MISSING 자동 DELETE 금지
- 기존 `term_id`를 유지해 사용자 학습 상태와 관계 참조 보존

## 7. 관계 데이터 생성 파이프라인

```text
PostgreSQL glossary
  ↓
RelationDocument
  ↓
Gemini Embedding 2 ── cosine ranking
BM25               ── lexical ranking
  ↓
RRF
  ↓
Top-N candidate pairs
  ↓
의미 판정 결과
  ↓
validation.py
  ├─ schema/value validation
  ├─ bidirectional canonicalization
  ├─ duplicate/self/unknown checks
  ├─ directed-cycle checks
  ├─ hub/imbalance warnings
  └─ isolated node report
  ↓
최종 glossary_links
```

현재 후보 생성과 검증 단계는 구현되어 있다. 최종 실제 관계 판정과 DB 적재는 최종 데이터 작업 후 수행한다.

## 8. Frontend

Frontend Framework를 별도로 두지 않는다.

- Jinja2
- HTML
- CSS
- Vanilla JavaScript
- Fetch API

학습 카드는 페이지 전체 reload 대신 Fetch API로 현재 카드와 평가 결과를 갱신한다.

정적 자원:

- `server/static/css/learning.css`
- `server/static/js/*.js`
- self-hosted webfont assets

## 9. 개발 및 테스트 구성

### 개발

```text
docker-compose.yml
├─ database
└─ backend
```

개발 Backend는 bind mount와 Uvicorn `--reload`를 사용한다.

### 테스트

```text
docker-compose.test.yml
└─ tests
   └─ isolated SQLite
```

pytest는 사용자 PostgreSQL과 분리된 테스트 DB를 사용한다.

GitHub Actions는:

- pytest
- production Compose config 검증

을 실행한다.

## 10. 운영 배포 구조

`docker-compose.prod.yml`의 주요 차이:

- Backend bind mount 없음
- Uvicorn reload 없음
- PostgreSQL 5432 host 공개 없음
- restart policy 적용
- PostgreSQL host persistent path 사용
- 운영 모니터링은 Docker Compose 내부 서비스가 아니라 OCI native monitoring을 사용

PostgreSQL 데이터 기본 경로:

```text
/srv/connected-it-learning/postgres
```

백업 기본 경로:

```text
/srv/connected-it-learning/backups
```

실제 OCI에서는 PostgreSQL 데이터 경로를 별도 Block Volume에 배치하는 구성을 사용한다.

### 배포와 IaC 단계

첫 운영 환경은 OCI Console에서 직접 생성하고 정상 동작을 검증한다.

```text
OCI Console
  ↓
VCN / Subnet / Routing / Security
  ↓
A1 Compute + Block Volume + Object Storage
  ↓
Docker Compose
  ↓
FastAPI + PostgreSQL
  ↓
Monitoring / Alarm / Health Check 검증
```

첫 운영 배포가 검증된 뒤 동일한 인프라 요구사항을 Terraform으로 코드화한다.

```text
infra/terraform/oci
  ↓
terraform plan
  ↓
terraform apply
  ↓
OCI 인프라 재현
```

Terraform은 OCI 리소스의 재현성과 변경 관리를 담당하고,
VM 내부 애플리케이션 실행은 계속 Docker Compose가 담당한다.

향후 AWS 등 다른 클라우드로 이전할 때는 클라우드별 Terraform 구성을 별도 디렉터리로 두고,
OCI 코드를 그대로 재사용하기보다 동일한 인프라 요구사항을 각 provider 리소스로 다시 표현한다.

## 11. 모니터링 구조

```text
OCI Compute
    ↓
OCI Monitoring
    ↓
Alarms / Notifications

External OCI Health Check
    ↓
GET /health
    ↓
FastAPI + PostgreSQL readiness
```

역할을 다음과 같이 분리한다.

- **OCI Monitoring**: VM의 CPU, Memory, Network 등 인프라 자원 상태와 사용 추이를 확인
- **OCI Alarms / Notifications**: 필요한 임계치와 상태 변화에 대한 알림
- **OCI Health Checks**: 외부 위치에서 공개 서비스의 `/health` 응답과 가용성을 확인
- **Docker healthcheck**: VM 내부에서 Backend readiness를 확인

Prometheus, Grafana, Node Exporter, cAdvisor는 최종 운영 구성에 포함하지 않는다.

## 12. Health Check

`GET /health`는 애플리케이션 프로세스뿐 아니라 DB 연결까지 확인한다.

정상:

```json
{"status":"ok","database":"ok","version":"0.7.1"}
```

DB 연결 실패:

- HTTP 503
- `status=degraded`
- `database=unavailable`

Docker backend healthcheck도 이 endpoint를 사용한다.

## 13. 주요 경계

각 구성요소의 책임을 분리한다.

- 관계: 신규 학습 연결과 후보 생성
- 학습 단계: 화면에 보여줄 정보 깊이
- FSRS: 다음 복습 시점
- 서비스: 오늘 신규 큐와 화면 노출 순서
- PostgreSQL: 영속 데이터
- Excel master: 실제 glossary canonical source
- 학습 콘텐츠 의존성 검증: 후행 용어·미수록 전문어가 현재 카드의 이해 전제가 되지 않도록 검증
- Terraform: 검증된 클라우드 인프라의 재현과 변경 관리
- OCI Monitoring / Health Checks: 인프라 운영 관측과 외부 서비스 가용성 확인
