# Connected IT Learning

IT 용어의 이름과 뜻부터 시작해 개념 간 관계를 따라 학습하고, 기억 상태에 맞춰 복습하는 초보자용 학습 서비스다. 용어를 처음 접한 학습자도 이름, 기능, 사용 맥락을 순서대로 연결할 수 있도록 3단계 학습과 관계 기반 신규 학습, FSRS 간격 반복을 결합했다.

## 핵심 기능

1. **학습 범위와 분량 선택** — 필수 용어 또는 전체 용어를 선택하고 하루 신규 학습량을 설정한다.
2. **관계 기반 신규 학습** — 기본 순서는 원장의 `learning_order`를 따르며, 학습 범위 안의 강한 관계를 활용해 연결된 신규 용어를 가까운 순서로 학습한다.
3. **3단계 학습** — 이름과 정체 파악 → IT 개념과 맥락 이해 → 핵심 내용과 실제 사용 이해 순으로 정보 깊이를 확장한다.
4. **FSRS 복습** — `다시 / 보통 / 쉬움` 평가를 `py-fsrs`에 반영해 다음 복습 시점을 계산한다. 신규 카드를 각각 최초 1회 학습한 뒤 복습을 진행한다.
5. **개인화 화면** — 표시 정보, 글자 크기, 해금한 폰트를 사용자별로 설정한다.
6. **발음 학습** — 미리 생성한 MP3를 제공해 학습 중 실시간 TTS 호출 없이 발음을 재생한다.
7. **학습 기록 및 시각화** — 통계, 학습 인증샷 PNG 저장, 크리스마스 이벤트 및 오너먼트 기능을 제공한다.

## 학습 데이터와 관계 그래프

현재 기준 원장은 v239 Excel이다. 전체 원장과 관계 판정 데이터는 핵심 콘텐츠 자산으로 공개 저장소에 배포하지 않는다.

| 항목 | 수량 |
| --- | ---: |
| 전체 용어 | 1,049개 |
| 필수 용어 | 605개 |
| 최종 채택 관계 | 11,112쌍 |
| TTS 용어 음원 | 1,049개 |
| TTS 풀네임 음원 | 494개 |
| MP3 합계 | 1,543개 |

용어별 영구 `term_id`를 사용한다. Excel 원장의 ID를 PostgreSQL `glossary.term_id`에 그대로 적용하므로 원장 수정 시에도 동일 용어의 학습 상태와 복습 기록을 이어갈 수 있다.

관계 후보 생성에는 Gemini Embedding 2 벡터 검색과 BM25를 사용하고 RRF로 순위를 결합했다. Gemini Embedding 2, OpenAI `text-embedding-3-large`, `multilingual-e5-large`를 동일한 검색 조건에서 비교해 Gemini Embedding 2를 선정했다. 전체 13,663쌍을 판정하고 제외 후보 2,586쌍을 재검토해 35쌍을 복원했다. 최종 채택 관계는 11,112쌍이다. 관계 그래프 검증에서 오류와 경고 각 0건을 확인했다.

관계 데이터 11,112행은 부트캠프 로컬 PostgreSQL 적재를 확인했다. 운영 RDS에도 용어 및 관계 데이터를 적재하고 행 수를 확인했다.

## 발음 음원

서비스는 Kokoro 0.3.1 및 Misaki 0.6.3을 사용해 사전 생성한 MP3를 제공한다. 일반 텍스트 합성과 직접 음소 합성을 병행하고, IT 약어·명령어 등 발음 오류가 있는 항목은 청취 검수 후 보정·재합성했다.

- 용어 음원 1,049개, 풀네임 음원 494개
- 파일은 영구 `term_id` 기준으로 관리
- `audio_manifest.csv`로 음원 경로와 메타데이터 관리
- 한글 또는 한글·영어 혼용 용어 중 부자연스러운 TTS 항목은 재생 대상에서 제외
- 음원 파일은 `backend/server/static/audio/`에 저장

세부 제작 과정은 [발음 음원 제작 및 품질 검증](docs/audio-production.md), 공개된 자체 배치 생성·검수 도구는 [Kokoro 도구](tools/kokoro/README.md)를 참조한다. Kokoro 모델과 Windows 번들 자체는 외부 제공 리소스이며 재배포하지 않는다.

## 기술 구성

| 영역 | 기술 | 사용 목적 |
| --- | --- | --- |
| Backend | Python, FastAPI | 페이지·API 및 학습 로직 |
| Template | Jinja2 | 서버 렌더링 HTML |
| Frontend | HTML, CSS, Vanilla JavaScript, Fetch API | 학습 UI와 브라우저 상호작용 |
| Database | PostgreSQL | 용어, 관계, 사용자 학습 상태 및 기록 저장 |
| Spaced repetition | FSRS (`py-fsrs`) | 기억 상태 기반 다음 복습 시점 계산 |
| Hybrid retrieval | Gemini Embedding 2, BM25, RRF | 의미·키워드 기반 관계 후보 검색 |
| TTS | Kokoro, Misaki | 사전 생성 발음 음원 |
| Local runtime | Docker, Docker Compose | Backend와 PostgreSQL 실행 |
| Test / CI | pytest, GitHub Actions | 회귀 테스트 자동화 |
| IaC | Terraform | AWS 인프라 선언 및 변경 관리 |
| Cloud | AWS EC2, RDS, VPC, EBS, S3 | 애플리케이션·DB·네트워크·백업 |
| Access / security | IAM, SSM Session Manager, Security Groups, Secrets Manager | 최소 권한, 관리자 접속, 네트워크 및 비밀정보 관리 |
| Monitoring | CloudWatch, Prometheus, Grafana, Node Exporter, cAdvisor | AWS·호스트·컨테이너 및 애플리케이션 지표 관측 |

## 아키텍처

### 로컬 개발 및 시연

```text
Browser
   │ HTTP
   ▼
FastAPI (Docker)
   │
   ▼
PostgreSQL (Docker)

Static assets: HTML / CSS / JavaScript / Fonts / MP3
```

로컬 환경에서 Backend와 PostgreSQL을 Docker Compose로 실행한다. 최종 프론트엔드 디자인과 학습 흐름을 부트캠프 노트북에서 로컬 시연했다. 시연 계정의 학습 이력·연속 학습·이벤트 수량은 시연을 위해 구성한 데이터이므로 실제 학습 성과나 운영 정책으로 해석하면 안 된다.

### AWS 운영 당시 구조

```text
Administrator / Demo Browser
   │ AWS SSM Session Manager / Port Forwarding
   ▼
EC2 / Docker Compose
   ├─ FastAPI (127.0.0.1:8000) ── TLS verify-full / TCP 5432 ── Private RDS PostgreSQL
   ├─ Prometheus
   ├─ Grafana (127.0.0.1:3000)
   ├─ Node Exporter
   └─ cAdvisor

Terraform CLI ── S3 Remote State
PostgreSQL logical backup ── local backup / independent restore
```

AWS 리소스는 서울 리전(`ap-northeast-2`)에 구성했다. VPC 1개, 2개 AZ에 걸친 Public Subnet 2개와 Private Subnet 2개를 사용한다. EC2는 `t3.medium`, RDS는 PostgreSQL 16 계열 `db.t4g.micro`의 Single-AZ 구성이다. RDS는 Public Access를 비활성화하고 EC2 보안 그룹에서만 TCP 5432 접근을 허용한다. SSH 22 대신 SSM Session Manager를 관리자 접속 경로로 사용한다. ALB, NAT Gateway, Auto Scaling 및 RDS Multi-AZ는 초기 비용과 규모를 고려해 사용하지 않았다.

## Terraform 및 인프라 구축 결과

Terraform으로 AWS 인프라를 코드화하고 운영 당시 S3 Remote Backend를 사용했다.

- Bootstrap State와 Production State를 별도 Key로 관리
- S3 Versioning, SSE-S3, Public Access Block 적용
- S3 네이티브 State Locking(`use_lockfile = true`) 사용
- 두 작업 PC에서 동일한 Remote State에 연결
- 운영 인프라 Terraform 적용 시 35개 리소스 생성
- 재계획 결과 `No changes` 확인
- EC2 `user_data` / cloud-init으로 Git, Docker, Compose, AWS CLI, PostgreSQL Client 설치 자동화
- 초기 부팅 후 설치 완료까지 약 213초 소요된 기록 확인
- 기본 EC2 환경을 AMI로 저장하고 로컬 파일로 내려받아 재업로드·복원·부팅·SSM 접속 검증

이후 실제 서비스 배포 및 검증을 완료하고 AWS 인프라를 철거했다. 최종 결과는 아래 운영 기록을 참조한다.


## 최종 운영 결과 (2026-12-18 KST)

AWS에서 FastAPI 0.7.1과 Private RDS PostgreSQL을 연결하고 SSM Port Forwarding으로 로그인·신규 학습·평가 저장 및 Health Check를 검증했다. 운영 데이터는 용어 1,049개(필수 605개), 관계 11,112개(8종), 음원 1,543개 기준이다.

| 검증 | 결과 |
|---|---|
| 필수 범위 인접 강관계 비율 | 44.44% → 95.96% |
| 전체 범위 인접 강관계 비율 | 47.47% → 96.97% |
| 학습 데이터 무결성 검사 | 검사 대상 이상 0건 |
| PostgreSQL 독립 복원 | 8개 집계 일치 |
| 최종 AMI | 약 4.42 GiB, SHA-256 및 복원 부팅 검증 성공 |
| Terraform 철거 | 운영 35개 + Bootstrap 6개 |
| 잔존 리소스 | 서울 리전 및 계정 전체 S3 조회 15항목 모두 0개 |

관계 비율은 학습 순서의 구조적 지표이며 실제 학습 효과를 입증하지 않는다. Prometheus·Grafana·CloudWatch 지표를 확인했으며 공개 도메인/HTTPS, 통합 복원 서비스 테스트는 수행하지 않았다. 학습 직후 통계 화면 이동 문제는 후속 과제로 남았다. AWS 운영은 종료했으며 현재 시연은 로컬 환경을 사용한다.

### 대표 운영 증빙

![Docker 서비스 및 Health Check](portfolio/evidence/aws/01-docker-service-health.jpg)

![Grafana 운영 모니터링](portfolio/evidence/monitoring/03-grafana-active.jpg)

[전체 구축·검증·백업·복원 증빙 보기](docs/portfolio-evidence.md)

## 로컬 실행

사전 준비: Git, Docker Desktop 및 Docker Compose.

1. 저장소를 Clone한다.
2. 저장소 루트의 `.env.example`을 `.env`로 복사한다.
3. 로컬 DB 비밀번호와 `DATABASE_URL`을 일치시키고 `SESSION_SECRET`을 설정한다.
4. 아래 명령으로 서비스를 실행한다.

```powershell
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8000/health
```

브라우저에서 [http://localhost:8000](http://localhost:8000)을 연다. 새 DB에 실제 원장을 적재할 때는 Excel 원장과 동기화 CLI의 dry-run 결과를 먼저 확인한 뒤 적용한다. 원장 동기화와 운영 데이터 준비 방법은 [배포 및 운영 문서](docs/deployment-operations.md)와 [문제 해결 가이드](docs/troubleshooting.md)를 참조한다.

## 프로젝트 문서

### 제품 및 설계
- [개발 계획](docs/plan.md)
- [기능 명세](docs/feature-spec.md)
- [시스템 아키텍처](docs/architecture.md)
- [설계 결정 기록](docs/decisions.md)
- [데이터 모델](docs/data-model.md)
- [디자인 인계 및 통합](docs/design-handoff-v4/README.md)

### 데이터·음원 및 검증
- [임베딩 모델 비교 실험](docs/embedding-benchmark.md)
- [학습 순서 및 FSRS 검증](docs/learning-validation.md)
- [발음 음원 제작 및 품질 검증](docs/audio-production.md)
- [Kokoro 배치 생성·검수 도구](tools/kokoro/README.md)
- [폰트 라이선스·공식 배포 출처 및 저작권 고지](docs/FONT_LICENSES.md)

### 인프라·운영
- [Terraform 구축 절차](infra/terraform/README.md)
- [AWS 인프라 구축 및 검증 기록](docs/aws-infrastructure.md)
- [AMI 백업 및 복원](docs/ami-backup-restore.md)
- [배포 및 운영](docs/deployment-operations.md)
- [문제 해결 가이드](docs/troubleshooting.md)

### 시연 및 포트폴리오
- [시연 가이드](docs/demo-guide.md)
- [포트폴리오 증빙 자료 — 스크린샷 23개 및 AWS CLI JSON 8개](docs/portfolio-evidence.md)
- [개발 기록 블로그](https://heyunctl.tistory.com/)
