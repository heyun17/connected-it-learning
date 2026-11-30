# Deployment and Operations

## 1. 대상 환경

1차 운영 배포 대상:

```text
Oracle Cloud Infrastructure
South Korea Central (Seoul)
A1 Compute
1 OCPU / 4 GB RAM
Ubuntu
Docker Compose
```

첫 운영 인프라는 OCI Console에서 직접 생성하고 서비스·스토리지·모니터링이 정상 동작하는지 검증한다.
검증 후 동일한 OCI 인프라를 Terraform으로 코드화해 재현 가능한 상태를 만든다.

운영 구성은 `docker-compose.prod.yml`을 기준으로 한다.

## 2. 환경별 Compose

| 용도 | 파일 |
| --- | --- |
| 로컬 개발 | `docker-compose.yml` |
| 자동/격리 테스트 | `docker-compose.test.yml` |
| 운영 | `docker-compose.prod.yml` |

## 3. 로컬 개발 실행

`.env.example`을 기준으로 로컬 `.env`를 준비한다.

```bash
cp .env.example .env
docker compose up --build
```

기본 접근:

- FastAPI: `http://localhost:8000`
- PostgreSQL: host `5432`

개발 Backend는 bind mount와 Uvicorn reload를 사용한다.

종료:

```bash
docker compose down
```

개발 DB volume을 삭제하려는 경우에만 명시적으로 `-v`를 사용한다.

## 4. 테스트

```bash
docker compose -f docker-compose.test.yml run --build --rm tests
```

테스트 stack은 애플리케이션 PostgreSQL volume을 사용하지 않는다.

GitHub Actions는 push/PR 시:

1. pytest
2. production Compose config 검증

을 실행한다.

## 5. 운영 환경변수

예시 파일:

```text
.env.production.example
```

실제 파일:

```text
.env.production
```

실제 `.env.production`은 Git에 커밋하지 않는다.

필수/주요 변수:

- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `DATABASE_URL`
- `SESSION_SECRET`
- `POSTGRES_DATA_DIR`
- `POSTGRES_BACKUP_DIR`
- `POSTGRES_BACKUP_RETENTION_DAYS`
- `APP_PORT`

선택:

- `OCI_BACKUP_BUCKET`

## 6. 운영 host 디렉터리

기본 경로:

```bash
sudo mkdir -p /srv/connected-it-learning/postgres
sudo mkdir -p /srv/connected-it-learning/backups
```

PostgreSQL 데이터:

```text
/srv/connected-it-learning/postgres
→ database:/var/lib/postgresql/data
```

실제 OCI에서는 `POSTGRES_DATA_DIR`을 별도 Block Volume에 위치시키는 구성을 사용한다.

## 7. 운영 Compose 검증

배포 전:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml config >/dev/null
```

운영 Compose 설정 검증을 통과한 뒤 기동한다.

## 8. 운영 기동

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
```

상태 확인:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

Backend readiness:

```bash
curl -fsS http://127.0.0.1:${APP_PORT:-8000}/health
```

## 9. 운영 서비스

운영 Compose:

- `database`
- `backend`

외부 host port:

- Backend: `APP_PORT`

PostgreSQL은 운영 환경에서 host port를 공개하지 않는다.
Prometheus, Grafana, Node Exporter, cAdvisor는 최종 운영 Compose에 포함하지 않는다.

## 10. OCI Monitoring 및 Alarm

OCI Compute instance의 자원 상태는 OCI Monitoring에서 확인한다.

주요 확인 대상:

- CPU utilization
- Memory utilization
- Network traffic
- Compute instance의 최근 자원 사용 추이

운영 배포 후 Oracle Cloud Agent의 Compute Instance Monitoring plugin이 활성 상태인지 확인하고,
OCI Console에서 실제 metric이 수집되는지 검증한다.

필요한 자원 임계치와 상태 변화에는 OCI Alarms를 설정하고 Notifications를 연결한다.
이 모니터링은 OCI가 수집하는 Compute metric을 기준으로 인프라 상태와 idle/reclamation 위험을 확인하는 용도로 사용한다.

## 11. Health Check

```bash
curl -i http://127.0.0.1:${APP_PORT:-8000}/health
```

정상:

- HTTP 200
- application status ok
- database status ok

DB 연결 실패:

- HTTP 503
- degraded

Docker의 Backend healthcheck도 같은 endpoint를 사용한다.

## 12. OCI Health Checks

외부 서비스 가용성 확인에는 OCI Health Checks를 사용한다.

대상 endpoint:

```text
https://<service-host>/health
```

정상 조건:

- 외부 네트워크에서 endpoint 접근 가능
- HTTP 200
- application status ok
- database status ok

Docker healthcheck는 VM 내부 readiness를 확인하고,
OCI Health Checks는 VM 외부에서 실제 서비스 접근 가능 여부를 확인한다.

Health Check가 실패하면 OCI network/security rule, 공개 서비스 port, FastAPI, PostgreSQL 순서로 원인을 분리한다.

## 13. Terraform IaC 재현

Terraform 작업은 첫 OCI 운영 배포와 운영 검증이 끝난 뒤 수행한다.

기본 순서:

```text
1. OCI Console에서 실제 인프라 구성
2. Docker Compose 서비스 배포
3. DB 영속성 및 backup/restore 검증
4. OCI Monitoring / Alarm / Health Checks 검증
5. 검증된 구성을 Terraform으로 코드화
6. terraform plan 확인
7. 안전한 검증 환경에서 terraform apply 기준 재현 가능성 확인
```

기본 디렉터리:

```text
infra/
└─ terraform/
   └─ oci/
```

Terraform 대상은 실제 배포에서 사용한 OCI 리소스를 기준으로 한다.

- VCN / Subnet
- Internet Gateway / Route
- Security List 또는 NSG
- A1 Compute
- Block Volume 및 attachment
- Object Storage
- OCI Monitoring / Alarm / Notification
- OCI Health Checks

애플리케이션 실행 자체는 Terraform으로 옮기지 않고,
생성된 VM에서 기존 `docker-compose.prod.yml`을 사용한다.

Terraform state와 실제 secret 값은 Git에 커밋하지 않는다.

```text
.terraform/
*.tfstate
*.tfstate.*
terraform.tfvars
```

공유가 필요한 입력 예시는 `terraform.tfvars.example`로 관리한다.

OCI에서 AWS 등으로 이전할 경우 OCI용 `.tf` 리소스를 그대로 재사용한다고 가정하지 않는다.
`infra/terraform/aws`를 별도로 두고, OCI IaC에 기록된 네트워크·Compute·Storage·Monitoring 요구사항을 AWS 리소스로 대응시킨다.

## 14. PostgreSQL 백업

수동 실행:

```bash
./scripts/backup_postgres.sh
```

백업 내용:

- PostgreSQL custom-format dump
- SHA-256 checksum
- retention 적용
- `OCI_BACKUP_BUCKET` 설정 시 OCI Object Storage 업로드

기본 로컬 경로:

```text
/srv/connected-it-learning/backups
```

기본 보관 기간:

```text
14일
```

자동 주기 실행은 host의 cron/systemd timer 등 운영 환경에서 별도로 등록한다. 현재 repository에는 scheduler 자체는 포함하지 않는다.

## 15. PostgreSQL 복구

```bash
./scripts/restore_postgres.sh /path/to/connected_it_learning_YYYYMMDDTHHMMSSZ.dump
```

복구 순서:

1. env 및 dump 확인
2. checksum이 있으면 검증
3. database 기동
4. dump archive 검증
5. backend 중지
6. 기존 DB drop
7. DB recreate
8. restore
9. backend 재기동

복구는 기존 운영 DB를 교체하므로 실행 전 대상 dump와 환경을 확인해야 한다.

## 16. 애플리케이션 업데이트

코드 갱신 후:

```bash
git pull --ff-only
docker compose --env-file .env.production -f docker-compose.prod.yml config >/dev/null
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
```

확인:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
curl -fsS http://127.0.0.1:${APP_PORT:-8000}/health
```

변경 전 DB 백업이 필요한 배포라면 먼저 `backup_postgres.sh`를 실행한다.

## 17. 로그 확인

전체:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200
```

Backend:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs -f backend
```

Database:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs -f database
```

## 18. 실제 학습 데이터 적용

최종 Excel 데이터 준비 후 먼저 dry-run한다.

```bash
cd backend
python -m server.db.content_sync /path/to/master.xlsx
```

결과를 확인한 뒤:

```bash
python -m server.db.content_sync /path/to/master.xlsx --apply
```

실제 데이터 전환이 완료되면 개발용 `demo_seed.json`과 애플리케이션 시작 시 자동 seed 로더를 제거한다.

## 19. 관계 데이터 작업

후보 생성:

```bash
cd backend
python scripts/generate_relation_candidates.py
```

판정 결과 검증:

```bash
python scripts/validate_relation_results.py /path/to/relations.json \
  --normalized-output data/generated/relations.normalized.json \
  --report-output data/generated/relation_validation_report.json
```

두 명령 모두 현재 설계상 DB 관계를 직접 쓰지 않는다.

## 20. 종료

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

운영 DB 데이터는 host persistent path에 있으므로 일반 `down`만으로 삭제되지 않는다.

운영 PostgreSQL 경로나 Block Volume을 직접 삭제하는 명령은 배포 절차에 포함하지 않는다.
