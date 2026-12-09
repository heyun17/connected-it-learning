# Troubleshooting

## 1. 확인 순서

문제가 발생하면 먼저 어느 계층에서 실패했는지 분리한다.

```text
1. Docker / container 상태
2. /health
3. PostgreSQL
4. Backend log
5. Browser / API
6. OCI Monitoring metric
7. OCI Health Check 상태
```

## 2. Docker Compose가 기동되지 않을 때

운영 설정 자체를 먼저 검증한다.

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml config
```

주요 확인 항목:

- `.env.production` 존재 여부
- 필수 환경변수 누락
- bind mount 대상 디렉터리 권한
- Docker daemon 실행 상태
- 사용 중인 host port 충돌

컨테이너 상태:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

로그:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200
```

특정 서비스:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200 backend
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200 database
```

## 3. Backend가 unhealthy일 때

먼저 health endpoint를 확인한다.

```bash
curl -i http://127.0.0.1:8000/health
```

정상은 HTTP 200과 `database=ok`다.

HTTP 503이면 FastAPI 프로세스는 동작하지만 DB 확인이 실패한 상태다.

확인:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps database
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200 database
```

DB readiness:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml exec database \
  pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```

## 4. PostgreSQL 인증 오류

증상 예:

- password authentication failed
- backend `/health` 503
- database container 자체는 healthy

확인할 값:

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`
- `DATABASE_URL`

`DATABASE_URL`의 사용자/비밀번호/DB명이 위 세 값과 일치해야 한다.

비밀번호에 URL 특수문자가 있으면 `DATABASE_URL` 안에서는 URL encoding이 필요하다.

## 5. PostgreSQL 데이터가 사라진 것처럼 보일 때

운영 Compose는 다음 host 경로를 사용한다.

```text
POSTGRES_DATA_DIR
기본값: /srv/connected-it-learning/postgres
```

확인:

```bash
grep POSTGRES_DATA_DIR .env.production
ls -ld /srv/connected-it-learning/postgres
```

운영 DB 컨테이너를 새로 만들더라도 같은 host path를 mount하면 데이터가 유지되어야 한다.

실제 OCI에서는 이 경로가 의도한 Block Volume mount point에 포함되는지도 확인한다.

## 6. 백업 파일이 생성되지 않을 때

실행:

```bash
./scripts/backup_postgres.sh
```

확인:

- `.env.production` 존재
- database container 실행
- `POSTGRES_BACKUP_DIR` 쓰기 권한
- host disk 여유 공간

기본 백업 경로:

```text
/srv/connected-it-learning/backups
```

성공 시:

- `*.dump`
- `*.dump.sha256`

두 파일이 생성된다.

## 7. OCI Object Storage 업로드가 실패할 때

`OCI_BACKUP_BUCKET`을 비워두면 외부 업로드는 수행하지 않는다.

값을 설정했다면 다음을 확인한다.

```bash
command -v oci
oci os bucket get --bucket-name "$OCI_BACKUP_BUCKET"
```

확인 항목:

- OCI CLI 설치
- OCI CLI 인증 설정
- bucket 이름
- Object Storage 권한

로컬 dump 생성과 Object Storage 업로드는 별도 단계이므로, 업로드가 실패했을 때 로컬 dump 파일 존재 여부도 확인한다.

## 8. 복구가 실패할 때

복구 스크립트:

```bash
./scripts/restore_postgres.sh /path/to/backup.dump
```

스크립트는 checksum 파일이 있으면 먼저 검증한다.

다음 조건을 확인한다.

- dump 파일이 비어 있지 않음
- 같은 경로에 `.sha256`이 있다면 checksum 일치
- database container가 기동 가능
- `POSTGRES_USER`가 DB drop/create/restore 가능한 계정

복구 중 Backend는 중지되고 완료 후 다시 기동된다.

## 9. 실제 Excel 동기화 결과가 예상과 다를 때

먼저 반드시 dry-run으로 확인한다.

```bash
cd backend
python -m server.db.content_sync path/to/master.xlsx
```

출력 분류:

- NEW
- CHANGED
- SAME
- MISSING

MISSING은 자동 DELETE되지 않는다.

다음 오류를 특히 확인한다.

- `term_id` 누락/중복
- 양수가 아닌 `term_id`
- 같은 용어명에 다른 `term_id`
- 필수 컬럼 누락

dry-run 결과가 의도와 일치할 때만 `--apply`를 사용한다.

## 10. 관계 후보 생성이 실패할 때

실행 위치는 `backend`다.

```bash
python scripts/generate_relation_candidates.py
```

확인 항목:

- PostgreSQL 연결
- glossary에 최소 2개 용어 존재
- Gemini API 사용에 필요한 환경 설정
- embedding cache 경로 쓰기 권한

기본 생성 파일:

```text
data/generated/relation_embeddings.json
data/generated/relation_candidates.json
```

이 명령은 DB를 변경하지 않는다.

## 11. 관계 판정 결과 검증이 실패할 때

```bash
python scripts/validate_relation_results.py path/to/relations.json
```

주요 error:

- 자기 자신 관계
- 존재하지 않는 `term_id`
- 동일 관계 중복
- 양방향 관계 canonicalization 위반
- `선행 → 후행` cycle

warning:

- 고립 노드
- 과도한 hub
- 관계 유형 편중
- 강한 관계 과밀

검증 명령은 `glossary_links`를 변경하지 않는다.

## 12. OCI Monitoring metric이 수집되지 않을 때

OCI Console에서 Compute instance의 최근 metric이 보이지 않으면 다음을 확인한다.

- Compute instance가 실행 중인지
- Oracle Cloud Agent가 정상 동작하는지
- Compute Instance Monitoring plugin이 활성 상태인지
- OCI Monitoring에서 올바른 compartment와 instance를 조회하고 있는지
- 최근 시간 범위에 CPU, Memory, Network metric이 존재하는지

VM 내부 애플리케이션 로그와 OCI Monitoring metric은 서로 다른 계층이므로,
애플리케이션이 정상이어도 monitoring plugin 문제로 metric이 누락될 수 있다.

## 13. OCI Health Check가 실패할 때

먼저 VM 내부에서 health endpoint를 확인한다.

```bash
curl -i http://127.0.0.1:8000/health
```

내부 요청이 정상인데 OCI Health Check가 실패하면 외부 접근 경로를 확인한다.

확인 순서:

1. OCI Health Check 대상 host / port / path
2. VCN security rule 또는 Network Security Group
3. VM firewall
4. 공개 서비스 port
5. FastAPI `/health`
6. PostgreSQL readiness

내부 `/health`도 실패하면 Backend 또는 PostgreSQL 문제로 분리해 확인한다.

OCI Alarm이 발생했는데 Notification이 오지 않으면 Alarm 상태뿐 아니라 연결된 Notification topic과 subscription 상태를 함께 확인한다.

## 14. pytest가 실패할 때

로컬 Docker 테스트:

```bash
docker compose -f docker-compose.test.yml run --build --rm tests
```

테스트는 실제 PostgreSQL 대신 격리된 SQLite를 사용한다.

운영 설정 검증은 별도다.

```bash
docker compose --env-file .env.production.example -f docker-compose.prod.yml config >/dev/null
```

GitHub Actions에서는 pytest와 운영 Compose 설정 검증을 각각 확인한다.

## 15. 브라우저에서 학습 상태가 이상할 때

확인 순서:

1. 현재 사용자 세션 확인: `GET /api/session`
2. 학습 설정 확인
3. 현재 카드: `GET /api/learning/current`
4. 같은 용어 당일 평가 횟수 확인
5. DB의 `user_term_progress`
6. 관련 `review_logs`

주의:

- 답만 열고 평가하지 않은 카드는 학습 완료로 저장하지 않음
- 같은 용어는 하루 최대 5회
- 신규 카드 최초 노출 중에는 due 카드가 화면에 보이지 않을 수 있음
- 20분 이내 Learning/Relearning은 Learn Ahead로 표시될 수 있음

## 실제 장애 분석 사례

- [동일한 절대 경로, 서로 다른 파일](troubleshooting/ai-workspace-persistence.md) — AI 모델 전환에 따른 작업 환경 불일치와 관계 판정 데이터 복구
