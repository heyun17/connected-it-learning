# Connected IT Learning

IT 용어의 이름과 뜻부터 시작해 개념 간 관계를 따라 학습하고, 기억 상태에 맞춰 복습하는 초보자용 학습 서비스다.

`cat`이라는 명령어를 예로 들면, 먼저 이름이 `concatenate`에서 왔다는 점을 이해한다. 그다음 표준 출력으로 내용을 내보낸다는 사실을 배우고, 파이프를 통해 다른 명령에 결과를 전달하는 개념으로 이어갈 수 있다. 용어를 처음 접한 학습자도 이름, 기능, 사용 맥락을 순서대로 연결할 수 있도록 설계했다.

## 핵심 학습 흐름

1. **학습 범위와 분량을 고른다.** 필수 용어와 전체 용어 중 하나를 선택하고 하루 신규 학습량을 설정한다.
2. **신규 카드를 처음 한 번씩 학습한다.** 기본 순서는 원장의 `learning_order`를 따른다. 학습 범위 안에 강하게 연결된 신규 용어가 있으면 가까운 시점에 학습할 수 있도록 순서를 구성한다.
3. **학습 단계에 맞춰 내용을 확장한다.** 처음에는 이름과 기본 의미를 익히고, 다음 단계에서 IT 정의와 맥락, 핵심 내용과 실제 사용 예시를 학습한다.
4. **기억 상태에 맞춰 복습한다.** 당일 신규 카드를 각각 한 번씩 본 뒤 복습을 시작한다. `다시 / 보통 / 쉬움` 평가를 `py-fsrs`에 반영해 다음 복습 시점을 계산한다. 개념 관계는 신규 학습 순서에 사용하며, 복습 순서는 FSRS 일정에 따른다.

학습이 진행되면 카드에 표시할 정보와 글자 크기를 조정하고 해금한 학습용 폰트를 선택할 수 있다. 카드에서는 분류와 도메인 태그를 확인하고 연결된 개념으로 이동할 수 있다.

## 학습 데이터와 관계 그래프

현재 작업 기준은 v239 Excel 원장이다. **전체 1,049개 용어 중 605개가 필수 학습 대상**이다. 용어별 영구 `term_id`를 기준으로 Excel을 PostgreSQL에 동기화한다. 원장을 수정해도 같은 `term_id`에 연결된 학습 상태, 평가 기록, 복습 일정을 이어갈 수 있다.

관계 후보는 Gemini Embedding 2 벡터 검색과 BM25 검색을 RRF로 결합해 구성했다. Gemini, OpenAI `text-embedding-3-large`, `multilingual-e5-large`를 같은 검색 조건에서 비교했고, Recall@20과 기존 후보 생성 코드의 호환성을 기준으로 Gemini Embedding 2를 선정했다.

전체 13,663쌍을 1차 판정한 뒤, 제외된 2,586쌍을 모두 재검토했다. 그중 35쌍은 관계를 복원하기로 했다.

| 항목 | 1차 판정 파일 | 35쌍 복원 반영 기준 |
| --- | ---: | ---: |
| 전체 판정 | 13,663쌍 | 13,663쌍 |
| 채택 | 11,077쌍 | 11,112쌍 |
| 제외 | 2,586쌍 | 2,551쌍 |
| 채택 중 약한 관계 | 723쌍 | 735쌍 |

1차 판정 파일에서 미판정·중복은 각각 0쌍이었다. 35쌍을 포함한 그래프도 별도로 검증해 오류·경고가 각각 0건인 것을 확인했다. 복원 결과의 판정 파일 반영, 서비스에 사용할 관계 강도 범위 확정, PostgreSQL 적재는 후속 단계다.

판정 중 실행 환경을 전환하며 최신 파일에 접근할 수 없었던 문제는 실제 셸 출력으로 재현했다. 기존 판정 13,584쌍을 확보한 뒤, 누락 79쌍만 추가 처리했다. [작업 환경 불일치 분석 및 데이터 복구](docs/troubleshooting/ai-workspace-persistence.md)

## 현재 진행 상태

| 영역 | 확인된 상태 |
| --- | --- |
| 로컬 MVP | 사용자 선택, 3단계 카드 학습, FSRS 복습, 사용자별 표시 설정 구현 |
| 용어 원장 | v239 작업본을 로컬 PostgreSQL에 적재하고 기본 동작을 확인한 기록이 있음 |
| 관계 데이터 | 전체 1차 판정과 제외 건 재검토 완료. 35쌍 복원 반영, 적재 범위 확정, PostgreSQL 적재 및 실제 학습 경로 확인 예정 |
| 서비스 검증 | 실제 오디오 재생, 최종 화면 및 실제 데이터 기준 전체 학습 흐름 검증이 남아 있음 |
| 배포 | AWS EC2 + Private RDS 및 Terraform 구축 방식 확정. 실제 배포 및 외부 접속 검증 예정 |
| CI | GitHub Actions에서 회귀 테스트 실행. [확인한 실행 결과](https://github.com/heyun17/connected-it-learning/actions/runs/48233535716) |

## 로컬 실행

Docker Compose가 설치된 환경에서 저장소 루트의 `.env.example`을 `.env`로 복사한다. `POSTGRES_PASSWORD`와 `DATABASE_URL`의 비밀번호를 같은 값으로 맞추고 `SESSION_SECRET`을 로컬 실행용 값으로 설정한다.

```bash
docker compose up --build -d
curl -fsS http://localhost:8000/health
```

브라우저에서 [http://localhost:8000](http://localhost:8000)을 연다. 새 데이터베이스에서 실제 데이터로 학습하려면 v239 Excel 원장이 필요하다. 원장을 백엔드 컨테이너에 복사한 뒤 먼저 dry-run으로 변경 내역을 확인한다.

```bash
docker compose cp ./v239.xlsx backend:/tmp/v239.xlsx
docker compose exec backend python -m server.db.content_sync /tmp/v239.xlsx --sheet Cards
```

명령의 `./v239.xlsx`는 갖고 있는 원장 경로에 맞춰 바꾼다. 변경 내역이 예상과 일치하면 마지막 명령에 `--apply`를 붙여 적재한다. [Excel 동기화와 관계 데이터 검증](docs/troubleshooting.md)

## 기술 구성

| 영역 | 기술 |
| --- | --- |
| 웹 및 API | FastAPI, Jinja2, HTML/CSS, Vanilla JavaScript, Fetch API |
| 저장 및 복습 | PostgreSQL, FSRS (`py-fsrs`) |
| 관계 후보 검색 | Gemini Embedding 2, 벡터 검색, BM25, RRF |
| 로컬 실행 및 테스트 | Docker Compose, pytest, GitHub Actions |
| 운영 DB | Amazon RDS for PostgreSQL |
| 클라우드 | EC2, VPC, EBS, S3 |
| 관리자 접근 | SSM, IAM, Security Group |
| 모니터링 | CloudWatch, Prometheus, Grafana, Node Exporter, cAdvisor |
| IaC | Terraform, S3 Remote Backend, Versioning, State Locking |

## 운영 배포 아키텍처

AWS 서울(ap-northeast-2), VPC 1개, 2 AZ, Public Subnet 2개 및 Private Subnet 2개. EC2 t3.medium (Ubuntu, EBS gp3 20GB) 1대와 Private RDS PostgreSQL db.t4g.micro (gp3 20GB, Single-AZ, Public Access Disabled)를 초기 동일 AZ에 배치한다. 두 Private Subnet은 DB Subnet Group에 포함한다. ALB, Auto Scaling, Multi-AZ, NAT Gateway는 도입하지 않는다. SSM Session Manager 및 IAM Role을 사용하고 SSH 22는 개방하지 않는다. RDS 5432는 EC2 Security Group에서만 허용한다. HTTPS 웹 포트만 외부 공개하고 Grafana는 SSM Port Forwarding으로 접근한다. CloudWatch와 Prometheus, Grafana, Node Exporter, cAdvisor를 병행한다. RDS 자동 백업 및 S3 논리 백업을 계획한다.

Terraform은 최초 인프라 구축부터 적용한다. CLI 및 AWS Provider는 무료이며 HCP Terraform/Enterprise는 사용하지 않는다. State 전용 S3 버킷과 DB 백업 버킷을 분리한다. State 버킷은 Versioning, SSE-S3, Public Access Block, IAM 최소 권한, S3 네이티브 locking(use_lockfile=true, DynamoDB 미사용)을 적용한다. infra/terraform/bootstrap에서 로컬 state로 버킷을 생성한 뒤 bootstrap state도 별도 key로 원격 이전한다. 서비스 구성은 infra/terraform/aws에서 별도 key를 사용한다. State 저장소는 서비스 인프라와 생명주기를 분리한다. state, secret, tfvars, plan 파일은 Git에서 제외하고 .terraform.lock.hcl과 변수 예시는 보존한다. 두 작업 PC에서 동일 backend를 참조한다. AWS Console은 상태 확인 및 운영 점검에 사용한다.

실제 구축 및 검증은 진행 예정이다. 선정 근거는 [설계 결정](docs/decisions.md)을 참조한다.

## 프로젝트 문서

- [개발 계획](docs/plan.md)
- [기능 명세](docs/feature-spec.md)
- [시스템 구조](docs/architecture.md)
- [설계 결정](docs/decisions.md)
- [데이터 모델](docs/data-model.md)
- [배포 및 운영](docs/deployment-operations.md)
- [운영 점검 가이드](docs/troubleshooting.md)
- [프로젝트 개발 블로그](https://heyunctl.tistory.com/pages/connected-it-learning-%EA%B0%80%EC%B9%AD)
