# Deployment and Operations

## 1. 첫 AWS 배포 범위

첫 시연 환경은 **AWS 서울 리전(`ap-northeast-2`)의 EC2**에 배포한다. 단일 Ubuntu EC2 인스턴스에서 기존 Docker Compose로 FastAPI와 PostgreSQL을 실행한다. 인스턴스 유형과 사양은 배포 시 확정한다.

부트캠프 계정의 배포 권한을 확인한 뒤 VM을 만든다. 기본 배포 범위는 애플리케이션과 DB이며, 도메인과 HTTPS, 외부 백업, 운영 알림은 아래 항목별로 검증 상태를 기록한다.

## 2. 로컬 실행과 회귀 테스트

저장소 루트에서 실행한다. 새 개발 환경이면 `.env.example`을 `.env`로 복사하고 DB 접속 정보와 세션 시크릿을 설정한다.

```bash
docker compose up --build -d
curl -fsS http://127.0.0.1:8000/health

docker compose -f docker-compose.test.yml run --build --rm tests
```

## 3. AWS 호스트 준비

1. AWS 서울 리전에 VPC와 Subnet을 구성하고 Internet Gateway를 연결한다. 공개 Subnet의 Route Table에 인터넷 기본 경로를 설정한다. Ubuntu EC2 인스턴스와 EBS를 준비하고 퍼블릭 IPv4를 할당한다. 주소 유지가 필요하면 Elastic IP 사용을 검토한다.
2. Security Group에서 SSH는 배포 담당자의 IP로 제한한다. HTTPS 프록시를 사용할 때는 80·443번 포트를 열고 PostgreSQL 5432와 Grafana 3000은 외부에 공개하지 않는다.
3. Ubuntu에 Docker Engine과 Compose 플러그인을 설치하고, 배포 계정에서 `docker version`과 `docker compose version`이 동작하는지 확인한다.
4. VM에 프로젝트 저장소를 내려받고 배포할 커밋으로 이동한다. 이후 명령은 저장소 루트에서 같은 셸 세션으로 실행한다.

설치·구성 참조 [EC2 사용자 가이드](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html), [VPC 사용자 가이드](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html), [Ubuntu Docker 설치](https://docs.docker.com/engine/install/ubuntu/)

## 4. 환경변수와 데이터 디렉터리

새 배포에서만 `.env.production.example`을 복사한다. 파일을 저장소에 올리지 않는다.

```bash
(umask 077; cp -n .env.production.example .env.production)
chmod 600 .env.production
sudo install -d /srv/connected-it-learning/postgres
sudo install -d -m 750 -o "$(id -u)" -g "$(id -g)" /srv/connected-it-learning/backups
```

- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`를 정하고, `DATABASE_URL`에도 같은 DB명과 접속 정보를 지정한다. 컨테이너 내부 DB 호스트는 `database`다. URL에 들어가는 비밀번호의 특수문자는 URL 인코딩한다.
- `SESSION_SECRET`은 충분히 긴 랜덤 값으로 설정한다. `APP_PORT`는 아래 예시에서 기본값 8000을 사용한다.
- `POSTGRES_DATA_DIR`은 EBS의 영속 디스크 경로로 설정한다. 기본값은 `/srv/connected-it-learning/postgres`이며 DB 컨테이너의 데이터 디렉터리에 마운트된다.
- `POSTGRES_BACKUP_DIR`은 배포 계정이 쓸 수 있는 경로로 설정한다. 별도 EBS를 사용한다면 파일시스템 마운트 및 재부팅 후 마운트 유지 여부를 먼저 확인한다. 아래 백업 명령은 기본 경로 `/srv/connected-it-learning/backups`를 기준으로 한다.
- AWS 배포에서는 `OCI_BACKUP_BUCKET`을 빈 값으로 둔다. 현행 스크립트의 외부 업로드는 OCI 전용이다.

## 5. 애플리케이션 기동과 접속

```bash
prod() { docker compose --env-file .env.production -f docker-compose.prod.yml "$@"; }

prod config >/dev/null
prod up -d --build database backend
prod ps
curl -fsS http://127.0.0.1:8000/health
git rev-parse HEAD
```

`/health`에서 HTTP 200과 DB 정상 응답을 확인한다. 운영 Compose에 정의된 Prometheus, Grafana와 수집기는 필요한 경우 별도로 기동한다.

HTTPS로 공개할 때는 도메인을 서버 주소에 연결하고 80·443번 포트에서 요청을 받는 리버스 프록시를 앞에 둔다. 예를 들어 호스트에서 Caddy를 사용하면 사이트 주소 아래에 `reverse_proxy 127.0.0.1:8000`을 지정한다. 이 경우 EC2 Security Group에서 8000번 포트는 막고, 외부 네트워크에서 공개 도메인의 `/health`와 화면을 확인한다. 도메인이 준비되기 전에는 아래 SSH 포워딩으로 원격 VM의 화면을 점검할 수 있다. 이 점검과 공개 HTTPS 시연 검증은 각각 기록한다. [Caddy 리버스 프록시 설정](https://caddyserver.com/docs/quick-starts/reverse-proxy)

```bash
# 배포 담당자의 로컬 컴퓨터에서 실행한다.
ssh -N -L 18000:127.0.0.1:8000 ubuntu@SERVER_IP
# 브라우저에서 http://127.0.0.1:18000/ 접속
```

## 6. 용어와 관계 데이터 적용

VM에 v239 원장과 검증할 관계 판정 파일을 준비한다. 아래의 `./v239.xlsx`와 `./relations.json`은 각 파일이 놓인 실제 경로로 바꾼다.

```bash
prod cp ./v239.xlsx backend:/tmp/v239.xlsx
prod exec backend python -m server.db.content_sync /tmp/v239.xlsx --sheet Cards
```

dry-run에서 신규·변경·동일·누락 개수와 `term_id`를 확인한다. 예상과 일치하면 같은 명령에 `--apply`를 붙여 반영한다. 신규 DB라면 원장 기준 용어 1,049개가 대응하는지 확인한다.

관계 판정 파일에 35쌍 복원 결과를 반영한 뒤, 실제 배포 DB의 용어와 대조한다. 채택 후보 전체는 11,112쌍이며 약한 관계 735쌍이 포함된다. 실제 적재 범위를 결정한 뒤 해당 범위로 검증한다.

```bash
prod cp ./relations.json backend:/tmp/relations.json
prod exec backend python scripts/validate_relation_results.py /tmp/relations.json \
  --normalized-output /tmp/relations.normalized.json \
  --report-output /tmp/relation_validation_report.json
```

현재 검증 스크립트의 출력은 정규화 결과와 검증 보고서다. `glossary_links` 적재 절차를 별도로 확정하고, 적용 뒤 DB 행 수와 실제 카드의 관련 개념 이동을 확인한다.

## 7. 시연 전 체크리스트

- [ ] 외부 네트워크에서 서비스 URL과 `/health`에 접속할 수 있다.
- [ ] 시연 계정으로 로그인하고 필수 / 전체 범위를 선택할 수 있다.
- [ ] 실제 v239 카드에서 관련 개념으로 이동할 수 있다.
- [ ] 신규 학습과 평가 후 복습 상태가 저장되며, 로그아웃·재접속과 백엔드 재기동 후에도 학습 상태를 확인할 수 있다.
- [ ] 배포 커밋, 접속 주소, DB 데이터 확인 결과, 백업 파일을 기록했다.

## 8. 운영 점검과 업데이트

```bash
prod ps
prod logs --tail=200 backend database

# 변경을 적용하기 전에 배포 커밋과 환경변수를 확인하고 DB를 백업한다.
prod config >/dev/null
prod up -d --build database backend
curl -fsS http://127.0.0.1:8000/health
```

애플리케이션 로그, 외부 HTTPS 응답, 인스턴스 상태를 각각 확인한다. EC2 기본 CloudWatch 지표를 확인하고 메모리·디스크 지표를 위한 CloudWatch Agent 및 알림, 외부 가용성 점검 방식은 후속 검토한다. 종료할 때는 `prod down`을 사용한다. DB 데이터는 호스트의 `POSTGRES_DATA_DIR`에서 관리한다.

## 9. PostgreSQL 백업과 복구

```bash
bash scripts/backup_postgres.sh
```

스크립트는 PostgreSQL 커스텀 형식 덤프와 SHA-256 검증 파일을 생성한다. 기본 로컬 보관 경로의 보관 기간은 14일이다. VM 밖에 백업할 때는 덤프와 검증 파일을 함께 복사한다. AWS S3 자동 업로드와 백업 스케줄은 별도의 후속 작업이다.

복구는 먼저 테스트 DB에서 검증한다. 현재 복구 스크립트는 대상 DB를 삭제한 뒤 다시 생성하므로, 운영에서 실행할 때는 대상 DB명과 별도 백업을 확인하고 점검 시간에 실행한다.

```bash
bash scripts/restore_postgres.sh /path/to/connected_it_learning_YYYYMMDDTHHMMSSZ.dump
```

복구 후 `/health`, 용어·관계 행 수, 학습 기록 조회를 확인한다. Terraform 재현은 첫 AWS 배포 구성이 검증된 뒤 `infra/terraform/aws`에서 진행한다. VPC, Subnet, Internet Gateway, Route Table, Security Group, EC2, EBS 및 실제 채택한 운영 리소스를 대상으로 한다. state와 secret은 Git에 저장하지 않는다.