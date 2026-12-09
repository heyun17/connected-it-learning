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

| 환경 | Application | Database |
| --- | --- | --- |
| 로컬 개발 | Docker Compose / FastAPI | Docker Compose / PostgreSQL |
| 자동 테스트 | 격리 테스트 컨테이너 | SQLite |
| 운영 목표 | AWS EC2 / Docker Compose | Private RDS PostgreSQL |

DATABASE_URL 환경변수로 DB 연결을 분리한다.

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
- 데이터베이스 schema 초기화

애플리케이션 시작 시 개발용 데모 데이터를 자동 적재하지 않는다. 실제 데이터는 content_sync.py로 동기화한다.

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
Excel master v239 (전체 1,049개 / 필수 605개)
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

v239 기준 후보 13,663쌍의 의미 판정 및 제외 전수 재검토를 완료하였다. 1차 채택 11,077쌍, 제외 2,586쌍이며 35쌍 복원 기준 채택 11,112쌍이다. Gemini Embedding 2는 Recall@K 비교로 선정하였으며 캐시를 재사용한다. 일반 학습 요청마다 임베딩이나 외부 LLM API를 호출하지 않는다. 최종 파일 반영, 적재 범위 확정, DB 적재 및 실제 학습 경로 검증은 남아 있다.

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

### 10.1 AWS 인프라

```text
AWS Seoul (ap-northeast-2)
├─ VPC / Internet Gateway / Route Tables
│  ├─ AZ 1
│  │  ├─ Public Subnet 1
│  │  │  └─ EC2 / Ubuntu / EBS
│  │  │     └─ Docker Compose
│  │  │        ├─ FastAPI
│  │  │        ├─ Prometheus
│  │  │        ├─ Grafana
│  │  │        ├─ Node Exporter
│  │  │        └─ cAdvisor
│  │  └─ Private Subnet 1 / RDS PostgreSQL
│  └─ AZ 2
│     ├─ Public Subnet 2 (확장용)
│     └─ Private Subnet 2 (DB Subnet Group)
├─ Systems Manager / IAM
├─ CloudWatch
└─ S3 (외부 백업 예정)
```

| 리소스 | 초기 구성 |
| --- | --- |
| EC2 | t3.medium / 2 vCPU / 4GB / Ubuntu |
| EBS | gp3 20GB |
| RDS | db.t4g.micro / 2 vCPU / 1GB |
| RDS Storage | gp3 20GB |
| RDS Deployment | Single-AZ |
| RDS Public Access | Disabled |

EC2와 RDS는 초기 동일 AZ에 배치한다. 두 Private Subnet은 DB Subnet Group에 포함한다. ALB, Auto Scaling, RDS Multi-AZ는 보류하며 NAT Gateway는 사용하지 않는다. 현재 구성은 고가용성을 보장하지 않는다. 선정 및 비용 근거는 decisions.md를 참조한다.

### 10.2 네트워크 및 접근 제어

Internet → Internet Gateway → Public EC2 Security Group → Web Service → FastAPI → VPC 내부 통신 → RDS Security Group → Private RDS.

HTTPS 및 인증서 적용은 배포 단계에서 검증한다. RDS 5432는 EC2 Security Group에서만 허용한다. 관리자 접속은 SSM Session Manager와 IAM Role을 사용하며 SSH 22번은 개방하지 않는다. Grafana는 SSM Port Forwarding으로 접근하며 Prometheus 및 Exporter 포트는 외부에 공개하지 않는다.

### 10.3 운영 Docker Compose

목표 운영 서비스는 backend, prometheus, grafana, node-exporter, cadvisor이다. 운영 DB는 RDS로 분리하며 개발 Compose의 PostgreSQL은 유지한다. Backend bind mount 및 reload 미사용, restart policy, 내부 네트워크, RDS endpoint 기반 DATABASE_URL 및 secret Git 제외 원칙을 적용한다.

현재 운영 Compose 및 백업·복구 스크립트에는 기존 컨테이너 PostgreSQL 구성이 남아 있다. RDS 전환과 실제 배포 검증은 후속 작업이다.

### 10.4 데이터 영속성 및 백업

| 데이터 | 저장 위치 |
| --- | --- |
| 용어, 관계, 사용자 학습 상태, Review Log, FSRS | RDS PostgreSQL |
| 애플리케이션 및 정적 파일 | EC2 EBS |
| Prometheus 및 Grafana 상태 | EBS 기반 Docker Volume |
| DB 논리 백업 | S3 외부 보관 예정 |

RDS 자동 백업 및 스냅샷과 PostgreSQL custom-format dump 및 SHA-256 checksum 기반 논리 백업을 적용할 예정이다. S3는 비공개로 유지하고 IAM Role로 최소 권한을 부여한다. 기존 스크립트는 RDS 연결에 맞게 수정하며 실제 복구 및 학습 상태 무결성을 검증한다.

## 11. 모니터링 구조

```text
EC2 / RDS → CloudWatch
FastAPI /metrics ─┐
Node Exporter ────┼→ Prometheus → Grafana
cAdvisor ─────────┘                  ↑
                              SSM Port Forwarding
```

| 구성 | 역할 |
| --- | --- |
| CloudWatch | EC2 및 RDS 인프라 상태 |
| Prometheus | 메트릭 수집 및 시계열 저장 |
| Grafana | 시각화 및 대시보드 |
| Node Exporter | 호스트 CPU, 메모리, 파일시스템 |
| cAdvisor | 컨테이너 자원 상태 |
| Docker healthcheck | 컨테이너 상태 |
| FastAPI /health | 애플리케이션 및 DB readiness |

FastAPI 요청량, 응답 시간 및 오류 메트릭은 기존 계측 구성을 검증한 뒤 수집한다. 실제 AWS 환경의 메트릭 및 대시보드 검증, CloudWatch 알림과 외부 가용성 자동 점검의 세부 구성은 후속 단계다.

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

Docker backend healthcheck도 이 endpoint를 사용한다. 운영에서는 RDS 연결을 확인하며 외부 가용성 검증은 별도 계층이다.

## 13. Infrastructure as Code

Terraform은 최초 인프라 구축부터 적용한다. CLI 및 AWS Provider는 무료이며 HCP Terraform/Enterprise는 사용하지 않는다. State 전용 S3 버킷과 DB 백업 버킷을 분리한다. State 버킷은 Versioning, SSE-S3, Public Access Block, IAM 최소 권한, S3 네이티브 locking(use_lockfile=true, DynamoDB 미사용)을 적용한다. infra/terraform/bootstrap에서 로컬 state로 버킷을 생성한 뒤 bootstrap state도 별도 key로 원격 이전한다. 서비스 구성은 infra/terraform/aws에서 별도 key를 사용한다. State 저장소는 서비스 인프라와 생명주기를 분리한다. state, secret, tfvars, plan 파일은 Git에서 제외하고 .terraform.lock.hcl과 변수 예시는 보존한다. 두 작업 PC에서 동일 backend를 참조한다. AWS Console은 상태 확인 및 운영 점검에 사용한다.

```text
Development PC / Git / AWS Authentication
  ├─ Bootstrap Terraform → S3 State Bucket (Versioning / Encryption / Locking)
  └─ Terraform AWS Provider → VPC / Subnet / IAM / EC2 / RDS / S3 Backup
                               ↓
                           SSM Session Manager
                               ↓
                           Docker Compose
                               ↓
                           데이터 적재 및 운영 검증
```

Terraform은 인프라 생명주기, Docker Compose는 애플리케이션 및 모니터링 실행을 담당한다. 현재 목표 구조이며 구현 완료를 의미하지 않는다.

## 14. 주요 경계

각 구성요소의 책임을 분리한다.

- 관계: 신규 학습 연결과 후보 생성
- 학습 단계: 화면에 보여줄 정보 깊이
- FSRS: 다음 복습 시점
- 서비스: 오늘 신규 큐와 화면 노출 순서
- PostgreSQL: 영속 데이터
- Excel master: 실제 glossary canonical source
- 학습 콘텐츠 의존성 검증: 후행 용어·미수록 전문어가 현재 카드의 이해 전제가 되지 않도록 검증
- Terraform: 검증된 클라우드 인프라의 재현과 변경 관리
- SSM / IAM: 관리자 접근 및 권한 관리
- CloudWatch: AWS 인프라 관측
- Prometheus / Grafana: 애플리케이션 및 시스템 모니터링
- S3: 외부 백업 보관 예정

현재 AWS 운영 구조는 확정된 목표이며 실제 배포 완료를 의미하지 않는다.
