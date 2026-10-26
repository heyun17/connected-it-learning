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
3. Prometheus config 검증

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
- `GRAFANA_ADMIN_USER`
- `GRAFANA_ADMIN_PASSWORD`
- `GRAFANA_BIND_ADDRESS`
- `GRAFANA_PORT`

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

Prometheus 설정:

```bash
docker run --rm --entrypoint /bin/promtool \
  -v "$PWD/monitoring/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro" \
  prom/prometheus:v3.15.1 \
  check config /etc/prometheus/prometheus.yml
```

두 검증을 통과한 뒤 기동한다.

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
- `prometheus`
- `grafana`
- `node-exporter`
- `cadvisor`

외부 host port:

- Backend: `APP_PORT`
- Grafana: 기본 `127.0.0.1:GRAFANA_PORT`

PostgreSQL, Prometheus, Node Exporter, cAdvisor는 host port를 공개하지 않는다.

## 10. Grafana 접근

기본 설정은:

```text
GRAFANA_BIND_ADDRESS=127.0.0.1
GRAFANA_PORT=3000
```

원격 PC에서 확인할 때는 SSH tunnel을 사용한다.

예:

```bash
ssh -L 3000:127.0.0.1:3000 USER@SERVER
```

그 뒤 로컬 브라우저에서:

```text
http://127.0.0.1:3000
```

으로 접속한다.

Grafana는 시작 시:

- Prometheus datasource
- Connected IT Learning 운영 dashboard

를 자동 provisioning한다.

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

## 12. 메트릭

Backend:

```text
GET /metrics
```

Prometheus scrape 대상:

- Backend
- Prometheus
- Node Exporter
- cAdvisor

Grafana 기본 dashboard:

- Backend up
- request rate
- 5xx rate
- p95 latency
- host CPU
- host memory
- container CPU
- container memory

## 13. PostgreSQL 백업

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

## 14. PostgreSQL 복구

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

## 15. 애플리케이션 업데이트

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

## 16. 로그 확인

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

Monitoring:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs -f prometheus grafana
```

## 17. 실제 학습 데이터 적용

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

## 18. 관계 데이터 작업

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

## 19. 종료

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

운영 DB 데이터는 host persistent path에 있으므로 일반 `down`만으로 삭제되지 않는다.

운영 PostgreSQL 경로나 Block Volume을 직접 삭제하는 명령은 배포 절차에 포함하지 않는다.
