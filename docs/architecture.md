# Architecture

## 1. 목적

이 문서는 Connected IT Learning의 실제 애플리케이션 구조, 데이터 흐름, 로컬 실행·테스트 환경 및 AWS 인프라 구성을 설명한다.

- 서비스 정책: `docs/decisions.md`
- 기능 및 사용자 동작: `docs/feature-spec.md`
- 테이블 상세: `docs/data-model.md`
- 배포·운영 절차: `docs/deployment-operations.md`
- AWS 인프라 구축 증거: `docs/aws-infrastructure.md`

구현·인프라 구축·AWS 애플리케이션 배포·검증 결과를 구분한다. AWS 운영 검증과 백업·철거는 2026-12-18 완료했으며, 현재 시연은 로컬 환경을 사용한다.

## 2. 전체 시스템 구조

### 2.1 애플리케이션 논리 구조

```text
Browser
  ├─ HTML / CSS
  ├─ Vanilla JavaScript
  ├─ Fetch API
  ├─ Self-hosted Web Fonts
  └─ Static MP3 Audio
       │ HTTP / Fetch
       ▼
FastAPI
  ├─ Page Routes (Jinja2)
  ├─ API Routes
  ├─ Design v4 Routes
  ├─ Learning / FSRS
  ├─ Relation Retrieval / Validation
  ├─ Content Synchronization
  ├─ Statistics / Poster Data
  ├─ Event / Unlock
  └─ Health Check
       │ SQLAlchemy / DATABASE_URL
       ▼
PostgreSQL
```

### 2.2 실행 환경별 구성

| 환경 | Application | Database | 상태 |
| --- | --- | --- | --- |
| 로컬 개발 | Docker Compose / FastAPI | Docker Compose / PostgreSQL | 구현 및 실행 확인 |
| 자동 테스트 | pytest 격리 테스트 컨테이너 | SQLite | 테스트 환경 구성 |
| 로컬 시연 | FastAPI / 최종 디자인 v4 | 로컬 PostgreSQL | 2026-12-11 시연 완료 |
| AWS 운영 당시 | EC2 / Docker Compose | Private RDS PostgreSQL | 배포·RDS 연결 검증 완료, 2026-12-18 운영 종료 |

DB 접속 대상은 `DATABASE_URL` 환경변수로 분리한다. 로컬 Compose의 PostgreSQL과 AWS RDS는 별도 인스턴스이며, AWS 운영 당시 FastAPI는 Private RDS에 TLS `verify-full`로 연결했다.

## 3. Backend 구조

주요 구현 경로:

```text
backend/server/
├─ main.py
├─ core/
│  ├─ config.py
│  ├─ fsrs_scheduler.py
│  ├─ learning_day.py
│  ├─ new_learning.py
│  └─ christmas_event.py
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
│  ├─ pages.py
│  └─ design_v4.py
├─ schemas/
│  └─ learning.py
├─ templates/
└─ static/
   ├─ css/
   ├─ js/
   ├─ design-v4/
   └─ audio/
```

### 3.1 주요 책임

| 모듈 | 책임 |
| --- | --- |
| `main.py` | FastAPI 애플리케이션, SessionMiddleware, 정적 파일 mount, Router 연결, schema 초기화, health endpoint |
| `routes/pages.py` | Jinja2 페이지 렌더링, 세션 확인, 홈·학습·통계·설정·인증샷·이벤트 페이지 진입 |
| `routes/api.py` | 세션, 학습 설정, 현재 카드, 평가, Review Log, FSRS 상태, 단계 승격, 용어·분류·태그·관계 API |
| `routes/design_v4.py` | 디자인 v4 대시보드 데이터, 통계 집계, 인증샷용 데이터, 이벤트 오너먼트, 폰트 선택 |
| `core/new_learning.py` | 학습 범위와 `learning_order`, 강한 관계를 이용한 신규 학습 후보 구성 |
| `core/fsrs_scheduler.py` | `py-fsrs` 평가 결과와 다음 `due_at` 계산 |
| `core/learning_day.py` | Asia/Seoul 학습일 경계 및 일일 학습 제한 |
| `core/christmas_event.py` | 크리스마스 이벤트 기간 정책 |
| `db/content_sync.py` | Excel 원장과 PostgreSQL 콘텐츠 동기화 |
| `relations/` | 임베딩, Hybrid Retrieval 및 관계 결과 검증 |

애플리케이션 시작 시 개발용 데모 데이터를 자동 적재하지 않는다. 실제 용어 원장은 `content_sync.py`를 통해 별도로 동기화한다.

### 3.2 디자인 v4 화면

| 화면 | 페이지 경로 | 주요 역할 |
| --- | --- | --- |
| 대문·로그인 | `/` | 서비스 소개 및 사용자 이름 입력 |
| 범위 선택 | `/scope` | 필수 또는 전체 학습 범위 선택 |
| 홈 | `/home` | 오늘 신규·복습 현황 및 학습 진입 |
| 학습 | `/learn` | 카드 학습, 오디오, 평가 |
| 통계 | `/stats` | 학습 활동 및 통계 |
| 인증샷 | `/shot` | 포스터 미리보기 및 PNG 저장 |
| 설정 | `/settings` | 화면 표시 정보, 폰트, 글자 크기 |
| 이벤트 | `/event` | 크리스마스 트리 및 오너먼트 |

최종 UI는 별도 SPA 프레임워크 없이 FastAPI, Jinja2, HTML, CSS, Vanilla JavaScript, Fetch API로 구성한다. 디자인 핸드오프 v4의 Editorial 대문, 범위 선택 화면, 내부 화면 디자인을 기존 서버 경로와 세션·API에 연결했다.

## 4. 데이터 모델

핵심 관계:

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

| 테이블 | 역할 |
| --- | --- |
| `glossary` | 영구 `term_id`를 갖는 학습 용어 원본 |
| `categories` | 용어의 단일 분류 |
| `tags`, `term_tags` | Domain 등 다중 태그 |
| `glossary_links` | 용어 간 관계, 방향, 강도, 설명 |
| `relation_types` | 관계 유형 |
| `users` | 사용자 선택 정보와 학습 기본 설정 |
| `user_term_progress` | 용어별 학습 단계 및 FSRS 상태 |
| `review_logs` | 모든 평가 이벤트 |
| `user_display_settings` | 사용자별 표시 정보·폰트·글자 크기 |
| `user_unlocks` | 폰트 및 이벤트 보상·오너먼트 해금 상태 |

MP3와 폰트 파일은 정적 파일로 제공하며 DB에는 바이너리 대신 경로 또는 URL을 저장한다. 상세 필드·제약조건은 `docs/data-model.md`를 기준으로 한다.

## 5. 학습 요청 및 복습 흐름

### 5.1 현재 카드 조회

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
      Learning / Relearning Learn Ahead 확인
  ↓
학습 단계에 맞는 카드 응답
```

### 5.2 평가 처리

```text
POST /api/learning/rate
  ↓
현재 카드 및 평가 가능 상태 확인
  ↓
학습일별 최대 평가 횟수 확인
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

신규 카드는 해당 학습일에 각각 최초 1회씩 먼저 노출한다. 신규 최초 노출이 끝난 뒤 due-now 복습을 진행하고, 대상이 없을 때 Learning/Relearning의 제한된 Learn Ahead를 적용한다. 관계 데이터는 신규 카드 순서 구성에 관여하며 FSRS의 복습 시점을 변경하지 않는다.

## 6. 실제 학습 데이터 파이프라인

```text
Excel master v239
(전체 1,049개 / 필수 605개)
  │
  │ stable term_id
  ▼
학습 콘텐츠 의존성 검증
  ├─ 후행 glossary 용어 의존 후보
  ├─ 용어집 밖 전문어·제품·서비스명 후보
  └─ common_usage / usage_example의 미학습 지식 의존
  │
  ▼
content_sync.py
  ├─ dry-run: NEW / CHANGED / SAME / MISSING
  └─ --apply: INSERT / UPDATE
  │
  ▼
PostgreSQL
```

중요 원칙:

- Excel 원장이 glossary 콘텐츠의 canonical source다.
- `term_id`는 영구 식별자이며 재사용하지 않는다.
- MISSING 항목을 자동 DELETE하지 않는다.
- 기존 `term_id`를 유지해 사용자 학습 상태와 관계 참조를 보존한다.
- 학습 콘텐츠 의존성 검증과 최종 원장 확정은 DB 적용과 구분해 관리한다.

v239 원장 기준 전체 1,049개, 필수 605개를 사용한다. 로컬 PostgreSQL의 원장 동기화 및 분류·태그 적재를 확인했다. 운영 RDS에도 최종 용어 1,049개를 적재하고 행 수를 확인했다.

## 7. 관계 데이터 생성 및 검증 파이프라인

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
의미 판정
  ↓
validation.py
  ├─ schema / value validation
  ├─ bidirectional canonicalization
  ├─ duplicate / self / unknown checks
  ├─ directed-cycle checks
  ├─ hub / imbalance warnings
  └─ isolated node report
  ↓
최종 glossary_links
```

v239 기준 후보 13,663쌍의 의미 판정과 제외 후보 전수 재검토를 완료했다.

| 항목 | 결과 |
| --- | ---: |
| 전체 후보 | 13,663쌍 |
| 1차 채택 | 11,077쌍 |
| 제외 후보 재검토 후 복원 | 35쌍 |
| 최종 채택 | 11,112쌍 |
| 최종 제외 | 2,551쌍 |
| 채택 중 약한 관계 | 735쌍 |
| 복원 기준 그래프 오류 | 0건 |
| 복원 기준 그래프 경고 | 0건 |

Gemini Embedding 2는 Recall@K 비교로 선정했다. 임베딩 캐시를 재사용하며 일반 학습 요청마다 임베딩이나 외부 LLM API를 호출하지 않는다. 최종 관계 11,112행은 부트캠프 로컬 PostgreSQL에 적재된 것을 확인했다. 운영 RDS에서도 관계 11,112행을 확인했다. 필수 범위 인접 강관계 비율은 44.44% → 95.96%, 전체 범위는 47.47% → 96.97%였다. 이는 학습 순서의 구조적 검증 결과이며 실제 학습 효과를 입증하지 않는다.

## 8. Frontend 및 정적 리소스

별도 Frontend Framework를 사용하지 않는다.

- Jinja2
- HTML
- CSS
- Vanilla JavaScript
- Fetch API

최종 디자인 통합 구성:

| 영역 | 적용 디자인 및 기능 |
| --- | --- |
| 대문 | Editorial v16 |
| 최초 학습 범위 | Learning Scope v12 |
| 내부 화면 | Interior v52 |
| 학습 | 단계별 카드, 평가, 이전 카드, 학습 중단 |
| 통계 | 활동·단계·복습·기억 상태 데이터 |
| 인증샷 | 서버 집계 데이터 기반 포스터 및 PNG 저장 |
| 설정 | 사용자별 표시 필드·폰트·글자 크기 |
| 이벤트 | 트리 및 사용자별 오너먼트 |

정적 자원은 `backend/server/static/` 아래에서 제공한다.

- CSS: `css/`
- 브라우저 스크립트: `js/`
- 디자인 v4 리소스 및 폰트: `design-v4/`
- 음원: `audio/term/`, `audio/full_name/`

### 8.1 발음 음원

Kokoro 0.3.1 및 Misaki 0.6.3으로 사전 생성한 MP3를 사용한다.

| 구분 | 파일 수 |
| --- | ---: |
| 용어 음원 | 1,049개 |
| 풀네임 음원 | 494개 |
| 합계 | 1,543개 |

음원은 영구 `term_id` 기준으로 관리하며 `audio_manifest.csv`로 메타데이터를 관리한다. 부자연스러운 한글 및 한글·영어 혼용 TTS 항목은 재생 대상에서 제외한다. 학습 중 실시간 TTS를 호출하지 않고 정적 MP3 파일을 재생한다. 단계별 재생 횟수는 `docs/feature-spec.md`와 `docs/audio-production.md`를 참조한다.

## 9. 개발 및 테스트 구성

### 9.1 로컬 개발

```text
docker-compose.yml
├─ database (PostgreSQL)
└─ backend (FastAPI)
```

개발 Backend는 bind mount와 Uvicorn reload를 사용한다. 개발 환경은 저장소 루트의 환경변수 파일을 통해 DB와 세션 설정을 주입한다.

### 9.2 자동 테스트

```text
docker-compose.test.yml
└─ tests
   └─ isolated SQLite
```

pytest는 개발자 로컬 PostgreSQL과 분리된 테스트 DB를 사용한다. GitHub Actions는 pytest와 production Compose 설정 검증을 실행한다.

### 9.3 로컬 시연

2026-12-11 부트캠프 노트북에서 최종 디자인 및 학습 흐름의 로컬 시연을 완료했다. 시연용 사용자별 학습 이력·연속 학습·이벤트 보상 데이터는 시연을 위해 구성한 데이터이며 실제 학습 성과나 운영 획득 기록으로 취급하지 않는다.

## 10. AWS 운영 인프라

### 10.1 실제 구축 구성

AWS 서울 리전(`ap-northeast-2`)에 Terraform으로 아래 인프라를 구축하고 운영 검증 후 철거했다.

```text
AWS Seoul (ap-northeast-2)
└─ VPC 10.24.0.0/16
   ├─ AZ ap-northeast-2a
   │  ├─ Public Subnet 10.24.0.0/24
   │  │  └─ EC2 t3.medium / Ubuntu 24.04 / EBS gp3 20GB
   │  └─ Private Subnet 10.24.10.0/24
   │     └─ RDS PostgreSQL (Single-AZ)
   │
   └─ AZ ap-northeast-2c
      ├─ Public Subnet 10.24.1.0/24
      └─ Private Subnet 10.24.11.0/24
         └─ DB Subnet Group 구성원

   ├─ Internet Gateway
   ├─ Public / Private Route Tables
   ├─ Security Groups
   ├─ IAM Role / Instance Profile
   ├─ Elastic IP
   ├─ SSM Session Manager
   ├─ CloudWatch
   └─ S3 (Terraform State / DB Backup 분리)
```

| 리소스 | 실제 구성 |
| --- | --- |
| Region | ap-northeast-2 |
| VPC | 10.24.0.0/16 |
| Availability Zones | ap-northeast-2a, ap-northeast-2c |
| Public Subnet | 2개 |
| Private Subnet | 2개 |
| EC2 | t3.medium, Ubuntu 24.04 LTS amd64 |
| EBS | gp3 20GB, 암호화 |
| RDS Engine | PostgreSQL 16.13 확인 |
| RDS Instance | db.t4g.micro |
| RDS Storage | gp3 20GB, 암호화 |
| RDS Deployment | Single-AZ |
| RDS Public Access | Disabled |
| DB Port | TCP 5432, EC2 Security Group에서만 허용 |
| Admin Access | SSM Session Manager |
| SSH | TCP 22 인바운드 미개방 |

두 Private Subnet은 RDS DB Subnet Group에 포함하지만 RDS 인스턴스는 Single-AZ로 배치했다. 따라서 Multi-AZ 고가용성 구성은 아니다. ALB, Auto Scaling, NAT Gateway는 초기 구성에 포함하지 않았다.

### 10.2 인프라 구축과 애플리케이션 배포 상태 구분

| 항목 | 상태 |
| --- | --- |
| VPC·Subnet·Route·IGW | Terraform 구축 완료 |
| Security Group | Terraform 구축 완료 |
| IAM Role·Instance Profile | Terraform 구축 완료 |
| EC2·EBS·Elastic IP | Terraform 구축 완료 |
| RDS·DB Subnet Group | Terraform 구축 완료 |
| State 및 백업용 S3 버킷 | Terraform 구축 완료 |
| SSM Online 및 접속 | 확인 완료 |
| EC2에서 운영 앱 기동 | FastAPI 0.7.1 배포 및 `/health` 정상 확인 |
| FastAPI에서 RDS 연결 | TLS `verify-full` 연결 확인 |
| 운영 RDS에 최종 데이터 적재 | 용어 1,049개·관계 11,112개 확인 |
| 외부 HTTPS 서비스 | 미구축, SSM Port Forwarding으로 시연 |
| AWS 환경 모니터링 | Prometheus·Grafana 및 CloudWatch EC2/RDS 지표 확인 |
| 운영 종료 | Production 35개·Bootstrap 6개 철거 완료 |

**RDS 인스턴스가 EC2 안에 설치된 것은 아니다.** EC2와 RDS는 같은 VPC 안의 별도 AWS 관리 리소스이며, EC2의 FastAPI 컨테이너가 VPC 내부 네트워크를 통해 RDS endpoint의 TCP 5432로 접속하는 구조다.

### 10.3 네트워크 및 접근 제어

```text
Administrator / Demo Browser
   │ AWS Systems Manager / SSM Port Forwarding
   ▼
Public EC2 / Elastic IP
   ├─ FastAPI 127.0.0.1:8000
   ├─ Grafana 127.0.0.1:3000
   └─ FastAPI → VPC internal TCP 5432 / TLS
                  │
                  ▼
              RDS Security Group
                  │
                  ▼
              Private RDS PostgreSQL
```

- RDS Public Access 비활성화, TCP 5432는 애플리케이션 EC2 Security Group에서만 허용했다.
- SSH TCP 22 인바운드는 개방하지 않고 IAM Role과 SSM Session Manager를 사용했다.
- Backend와 Grafana는 loopback에서 SSM Port Forwarding으로 접근했다.
- Prometheus 및 Exporter 포트는 인터넷에 공개하지 않았다.
- Security Group의 TCP 443 허용과 실제 HTTPS 서비스 제공은 구분한다. 공개 도메인·TLS 인증서·리버스 프록시는 구축하지 않았다.

## 11. Docker Compose 및 운영 DB 경계

### 11.1 로컬 개발 Compose

```text
docker-compose.yml
├─ database (PostgreSQL)
└─ backend (FastAPI)
```

로컬 개발과 오프라인 시연은 Docker Compose의 PostgreSQL을 사용한다.

### 11.2 AWS 운영 당시 Compose

```text
EC2 / Docker Compose
├─ backend (FastAPI) ──→ Private RDS PostgreSQL
├─ prometheus
├─ grafana
├─ node-exporter
└─ cadvisor
```

실제 AWS 운영 환경에서는 PostgreSQL 컨테이너를 제외하고 위 5개 서비스를 실행했다. FastAPI의 `DATABASE_URL`은 Private RDS를 대상으로 설정했고 TLS `verify-full` 및 `/health` 정상 응답을 확인했다. Backend와 Grafana는 loopback에서 접근했다.

현재 저장소의 `docker-compose.prod.yml`은 컨테이너 DB 구성을 유지하며 `database` 서비스와 Backend의 해당 의존성이 남아 있다. 따라서 이 파일 자체를 AWS에서 검증된 5개 서비스 구성과 동일하다고 간주하지 않는다. AWS 재배포 시 RDS 연결용 Compose 및 비밀정보 설정을 다시 적용하고 검증해야 한다. 로컬 개발 Compose의 PostgreSQL은 유지한다.

## 12. 모니터링 구조

AWS 운영 당시 모니터링 구조:

```text
EC2 / RDS ───────────────────────→ CloudWatch

FastAPI /metrics ────────┐
Node Exporter ───────────┼───────→ Prometheus ─────→ Grafana
cAdvisor ────────────────┘                              │
                                                       ▼
                                              SSM Port Forwarding
```

| 구성 | 역할 | 운영 검증 상태 |
| --- | --- | --- |
| CloudWatch | EC2·RDS 인프라 지표 | EC2/RDS 지표 확인, Logs 그룹 미구성 |
| Prometheus | 메트릭 수집 및 시계열 저장 | Target 4개 UP |
| Grafana | 대시보드 시각화 | SSM 접근 및 대시보드 지표 확인 |
| Node Exporter | 호스트 CPU·메모리·파일시스템 | Target UP, 호스트 CPU·메모리 지표 확인 |
| cAdvisor | 컨테이너 자원 상태 | Target UP |
| Docker healthcheck | 컨테이너 상태 확인 | Backend 정상 확인 |
| FastAPI `/health` | 애플리케이션 및 DB readiness | 로컬·AWS RDS 연결 상태에서 정상 응답 확인 |

Grafana 관측 구간에서 p95 응답 시간 약 4.93ms, 호스트 CPU 약 2~5%, 메모리 약 27~29%를 확인했다. 5xx 패널의 No data는 오류 0건을 입증하지 않는다. CloudWatch Logs 대신 Docker 보존 로그를 확인했으며 부하 테스트 및 알림 검증은 수행하지 않았다.

## 13. Health Check

`GET /health`는 애플리케이션 프로세스뿐 아니라 DB 연결도 확인한다.

정상 응답 예시:

```json
{"status":"ok","database":"ok","version":"0.7.1"}
```

DB 연결 실패 시 HTTP 503과 `status=degraded`, `database=unavailable` 상태를 반환한다. Docker Backend healthcheck도 이 endpoint를 사용한다. 로컬 환경과 AWS 운영 RDS 연결 상태 모두에서 `status=ok`, `database=ok`, `version=0.7.1`을 확인했다.

## 14. Infrastructure as Code 및 Remote State

Terraform은 Bootstrap과 Production 두 루트로 분리한다.

```text
infra/terraform/
├─ bootstrap/
│  ├─ main.tf
│  ├─ providers.tf
│  ├─ variables.tf
│  ├─ outputs.tf
│  └─ backend.hcl (로컬 비공개 설정)
└─ aws/
   ├─ network.tf
   ├─ security.tf
   ├─ iam.tf
   ├─ ec2.tf
   ├─ rds.tf
   ├─ s3.tf
   ├─ outputs.tf
   └─ backend.hcl (로컬 비공개 설정)
```

운영 당시 두 State는 동일한 전용 S3 버킷의 서로 다른 key를 사용했다.

| 구분 | Bucket | Key |
| --- | --- | --- |
| Bootstrap | `connected-it-learning-state-717418040320-ap-northeast-2` | `bootstrap/terraform.tfstate` |
| Production | `connected-it-learning-state-717418040320-ap-northeast-2` | `production/terraform.tfstate` |

State 버킷 구성:

- S3 Versioning 활성화
- SSE-S3 암호화
- Public Access Block
- S3 네이티브 State Locking (`use_lockfile = true`)
- DynamoDB Lock Table 미사용
- Bootstrap과 Production State Key 분리
- `terraform.tfvars`, `backend.hcl`, State 및 plan 파일은 Git 제외
- Provider 잠금 파일 `.terraform.lock.hcl`과 예시 설정 파일은 Git 관리

### 14.1 실제 검증 결과

| 항목 | 결과 |
| --- | --- |
| Bootstrap 관리 리소스 | 6개 |
| Production 관리 리소스 | 35개 |
| AWS Provider | 6.75.0 |
| 데스크톱 Terraform | 1.17.3 |
| 데스크톱 Bootstrap Remote State | 연결 성공 |
| 데스크톱 Production Remote State | 연결 성공 |
| Bootstrap validate / plan | 성공 / No changes |
| Production validate / plan | 성공 / No changes |
| 두 PC 동일 State 접근 | 확인 완료 |

Terraform Plan에서 기존 EC2가 최신 AMI로 교체되는 계획이 발생했다. 운영 EC2에 사용된 Canonical Ubuntu AMI `ami-05df49a0c77d88a32`를 로컬 비공개 `terraform.tfvars`의 `ubuntu_ami_id`로 고정한 뒤 Production Plan에서 No changes를 확인했다. AMI가 새로 출시되었다는 이유만으로 기존 EC2가 교체되지 않도록 운영 AMI를 명시적으로 관리한다.

Terraform은 인프라 생명주기를, Docker Compose는 애플리케이션과 모니터링 실행을 담당한다. 실제 변경은 Plan 검토와 별도 승인 후 Apply한다. 최종 백업·복원 검증 이후 Production 35개 및 Bootstrap 6개 관리 리소스를 철거하고 각 State가 비어 있음을 확인했다. 두 State의 로컬 백업을 확보했으며, 재배포 시 Bootstrap부터 다시 구축해야 한다.

## 15. EC2 초기화 자동화 및 AMI

### 15.1 cloud-init / user_data

Terraform `user_data`에 `infra/terraform/aws/bootstrap-ec2.sh`를 연결해 Ubuntu 24.04 초기 부팅 시 다음 도구를 설치한다.

- Git
- Docker Engine
- Docker Compose Plugin
- AWS CLI v2
- PostgreSQL Client 16
- 기본 인증서 및 네트워크 도구

인터넷 연결 대기 및 EIP 연결 지연 재시도 로직을 포함한다.

| 검증 | 결과 |
| --- | --- |
| 기본 Ubuntu 자동 설치 | 성공 |
| cloud-init 완료 | 오류 및 복구 오류 없음 |
| 부팅 후 설치 완료 | 약 213초 |
| EIP 지연 연결 | 네트워크 재시도 후 성공 |
| Docker 서비스 | active / enabled |
| Git / Docker / Compose / AWS CLI / psql | 설치 및 버전 확인 |

213초는 AMI 생성 시간이나 Terraform 전체 성능이 아니라 해당 EC2의 cloud-init 기반 초기화 스크립트가 도구 설치를 완료하는 데 걸린 시간이다.

### 15.2 기본 환경 및 최종 서비스 AMI 백업·복원

기본 서버 환경 AMI(약 1.86GiB)를 로컬 보관하고 재업로드·복원·부팅·SSM 접속을 검증했다.

최종 서비스 AMI도 생성해 4,740,438,191bytes(약 4.42GiB) 파일로 로컬 보관했다. SHA-256 일치, 재업로드·복원, 임시 EC2 상태 검사 정상, SSM 접속, Docker/Compose, 이미지 5개 및 정적 파일을 확인했다. 복원 루트 EBS에는 암호화를 재적용했다.

복원 EC2의 운영 RDS 접근을 차단했으므로 Backend readiness 및 통합 서비스 복원은 검증하지 않았다. AMI에는 운영 환경변수 파일이 존재하므로 공개하지 않으며 접근 제한 및 필요한 자격 증명 회전이 필요하다. 로컬 저장소 암호화 및 자격 증명 폐기 여부는 확인되지 않았다. AMI와 DB 백업은 별도로 보존한다.

## 16. 데이터 영속성 및 백업

| 데이터 | AWS 운영 당시 저장 위치 | 검증·보존 상태 |
| --- | --- | --- |
| 용어·관계·사용자 학습 상태·Review Log·FSRS | Private RDS PostgreSQL | 적재 및 데이터 일관성 확인 |
| 애플리케이션 및 정적 파일 | EC2 EBS | 배포 및 AMI 복원 후 파일 확인 |
| Prometheus 및 Grafana 상태 | EBS 기반 Docker Volume | 운영 지표 확인 |
| Terraform State | 전용 S3 버킷 | Versioning·암호화·Locking 확인, 철거 전 로컬 백업 |
| PostgreSQL 논리 백업 | 로컬 보존 파일 | 797,674bytes, SHA-256 일치, 별도 PostgreSQL 16 복원 성공 |
| RDS 최종 스냅샷 | RDS Snapshot | 암호화 20GiB, available 확인 후 철거 시 삭제 |
| 최종 서비스 AMI | 로컬 보존 파일 | 약 4.42GiB, SHA-256 및 복원 부팅 확인 |

논리 백업의 `pg_restore` 종료 코드 0 및 8개 집계 일치를 확인했다. 운영 데이터는 users 2, glossary 1,049, glossary_links 11,112, relation_types 8, user_term_progress 50, review_logs 72, user_unlocks 9였고 학습 데이터 일관성 검사에서 이상 0건을 확인했다. 시연용 학습 이력은 실제 사용자 학습 성과가 아니다. AMI에는 RDS 데이터가 포함되지 않으며 독립 DB 복원과 AMI 부팅 검증을 통합 서비스 복원 성공으로 해석하지 않는다. RDS 스냅샷에서 새 RDS를 생성하는 복원은 검증하지 않았다.

## 17. 주요 책임 경계

- 관계 데이터: 신규 학습 연결과 관계 기반 후보 순서
- 학습 단계: 카드에 표시할 정보 깊이
- FSRS: 다음 복습 시점 및 기억 상태
- 서비스 학습 큐: 오늘 신규 카드와 화면 노출 순서
- PostgreSQL: 사용자·학습·관계 데이터 영속화
- Excel master: glossary 콘텐츠 canonical source
- TTS MP3: 사전 생성 발음 리소스
- Terraform: 클라우드 인프라 재현과 변경 관리
- Docker Compose: 애플리케이션 및 모니터링 컨테이너 실행
- IAM / SSM: 관리자 접근 및 권한 관리
- CloudWatch: AWS 인프라 관측
- Prometheus / Grafana: 호스트·컨테이너·애플리케이션 모니터링
- S3: Terraform State 및 DB 백업의 별도 보관

## 18. 구현 및 검증 현황

### 완료

- [x] FastAPI + Jinja2 + PostgreSQL 로컬 서비스
- [x] 신규 학습·3단계 학습·FSRS 복습 흐름
- [x] 용어·분류·태그 및 관계 데이터 로컬 적재 확인
- [x] 디자인 핸드오프 v4 통합 및 로컬 시연
- [x] MP3 1,543개 및 정적 음원 경로 연결 확인
- [x] 인증샷 PNG 및 이벤트·오너먼트 기능 구현
- [x] AWS VPC·Subnet·EC2·RDS·IAM·S3 인프라 구축
- [x] Terraform Bootstrap 6개 및 Production 35개 리소스 관리
- [x] 두 PC Remote State 연결 및 Bootstrap·Production No changes 확인
- [x] EC2 cloud-init 초기화 자동화 및 기본 AMI 백업·복원 검증

### AWS 운영·검증 및 종료 완료

- [x] EC2에 FastAPI 0.7.1과 모니터링 서비스(총 5개 컨테이너) 배포, Private RDS TLS 연결 및 `/health` 확인
- [x] 운영 RDS 용어 1,049개·관계 11,112개 적재 및 학습 데이터 일관성 검증
- [x] SSM Port Forwarding으로 로그인·신규 학습·평가 저장 검증
- [x] Prometheus Target 4개 UP, Grafana 대시보드 및 CloudWatch EC2/RDS 지표 확인
- [x] PostgreSQL 논리 백업의 SHA-256 및 독립 DB 복원(8개 집계 일치) 검증
- [x] RDS 최종 스냅샷 생성 및 available 확인
- [x] 최종 서비스 AMI 로컬 보관·SHA-256·재업로드·복원 EC2 부팅·SSM 접속 검증
- [x] Terraform State 로컬 백업 및 Production 35개·Bootstrap 6개 철거

### 미구축·미검증 및 후속 과제

- [ ] 공개 도메인·HTTPS·리버스 프록시 구성 및 외부 접속 검증
- [ ] AWS 환경 전체 기능 회귀(음원·인증샷·이벤트 등) 및 학습 직후 통계 화면 이동 문제
- [ ] 부하 테스트·CloudWatch Logs 및 알림 검증
- [ ] RDS 스냅샷 기반 복원 및 AMI와 DB를 연결한 통합 서비스 복원

현재 AWS 운영은 종료했고 로컬 환경으로 시연한다. 위 미검증 항목은 완료된 AWS 운영 검증과 구분한다.

상세 검증 기록은 [배포 및 운영](deployment-operations.md), [AWS 인프라](aws-infrastructure.md), [AMI 및 DB 백업·복원](ami-backup-restore.md), [포트폴리오 증빙](portfolio-evidence.md)을 참조한다.
