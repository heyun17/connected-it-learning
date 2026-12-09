# Deployment and Operations

## 운영 목표

AWS 서울(ap-northeast-2), VPC 1개, 2 AZ, Public Subnet 2개 및 Private Subnet 2개. EC2 t3.medium (Ubuntu, EBS gp3 20GB) 1대와 Private RDS PostgreSQL db.t4g.micro (gp3 20GB, Single-AZ, Public Access Disabled)를 초기 동일 AZ에 배치한다. 두 Private Subnet은 DB Subnet Group에 포함한다. ALB, Auto Scaling, Multi-AZ, NAT Gateway는 도입하지 않는다. SSM Session Manager 및 IAM Role을 사용하고 SSH 22는 개방하지 않는다. RDS 5432는 EC2 Security Group에서만 허용한다. HTTPS 웹 포트만 외부 공개하고 Grafana는 SSM Port Forwarding으로 접근한다. CloudWatch와 Prometheus, Grafana, Node Exporter, cAdvisor를 병행한다. RDS 자동 백업 및 S3 논리 백업을 계획한다.

운영 Compose와 백업 스크립트는 아직 RDS 전환 전이다.

## 2. 로컬 실행과 회귀 테스트

저장소 루트에서 실행한다. 새 개발 환경이면 `.env.example`을 `.env`로 복사하고 DB 접속 정보와 세션 시크릿을 설정한다.

```bash
docker compose up --build -d
curl -fsS http://127.0.0.1:8000/health

docker compose -f docker-compose.test.yml run --build --rm tests
```


## Terraform 기반 구축 및 State 관리

Terraform은 최초 인프라 구축부터 적용한다. CLI 및 AWS Provider는 무료이며 HCP Terraform/Enterprise는 사용하지 않는다. State 전용 S3 버킷과 DB 백업 버킷을 분리한다. State 버킷은 Versioning, SSE-S3, Public Access Block, IAM 최소 권한, S3 네이티브 locking(use_lockfile=true, DynamoDB 미사용)을 적용한다. infra/terraform/bootstrap에서 로컬 state로 버킷을 생성한 뒤 bootstrap state도 별도 key로 원격 이전한다. 서비스 구성은 infra/terraform/aws에서 별도 key를 사용한다. State 저장소는 서비스 인프라와 생명주기를 분리한다. state, secret, tfvars, plan 파일은 Git에서 제외하고 .terraform.lock.hcl과 변수 예시는 보존한다. 두 작업 PC에서 동일 backend를 참조한다. AWS Console은 상태 확인 및 운영 점검에 사용한다.

초기 파일 구성안: bootstrap/{versions,providers,main,variables,outputs}.tf 및 aws/{versions,providers,backend,variables,network,security,iam,ec2,rds,s3,outputs}.tf, terraform.tfvars.example.

### Bootstrap

```bash
terraform version
aws --version
aws sts get-caller-identity
cd infra/terraform/bootstrap
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

버킷 생성 후 bootstrap backend를 설정하고 terraform init -migrate-state로 별도 key에 이전한다. 운영 backend 예시:

```hcl
terraform {
  backend "s3" {
    bucket = "PROJECT_STATE_BUCKET"
    key = "production/terraform.tfstate"
    region = "ap-northeast-2"
    encrypt = true
    use_lockfile = true
  }
}
```

### 운영 인프라

저장소 루트에서 실행한다.

```bash
cd infra/terraform/aws
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
# 계획 검토 후
terraform apply tfplan
terraform output
```

적용 전 리전, 서브넷, EC2/RDS 수량, RDS 비공개, SSM IAM, 포트 제한, 불필요한 NAT/ALB 미생성, 예상하지 않은 삭제/교체를 확인한다. plan은 비용 견적이 아니다. 다른 PC에서는 동일 계정과 backend 설정으로 terraform init, terraform state list, terraform plan을 실행한다. 활성 작업의 lock을 강제 해제하지 않는다. 운영 DB 및 State 버킷을 보호하고 destroy를 일반 종료 수단으로 사용하지 않는다.

월 기본 운영비 추정 $64.40, S3 Remote Backend 추가 $0.10 미만, 합계 약 $64.50. 실제 청구액은 세금, 트래픽, 백업, 로그 및 CPU 크레딧 등에 따라 달라진다.

현재 Terraform 코드는 구현 예정이며 아래 명령은 구현 이후 적용한다.

## SSM 및 RDS 연결

SSM Agent와 AmazonSSMManagedInstanceCore 정책을 구성하고 관리자 IAM 권한 및 아웃바운드 HTTPS를 확인한다. EC2는 Public IPv4 및 인터넷 경로를 사용한다. RDS는 비공개이며 DB Security Group은 EC2 SG의 5432만 허용한다.

```bash
aws ssm start-session --target i-INSTANCE_ID --region ap-northeast-2
```

EC2에서 실제 RDS endpoint를 지정하고 확인한다.

```bash
getent hosts "$RDS_ENDPOINT"
nc -vz "$RDS_ENDPOINT" 5432
```

## 운영 환경 준비 및 Compose 전환

Ubuntu에 Docker Engine과 Compose Plugin을 설치하고 저장소를 clone한다. .env.production.example을 복사하여 권한 600으로 제한한다. DATABASE_URL은 실제 RDS endpoint, DB명, 앱 계정 및 URL 인코딩한 비밀번호를 사용한다. RDS CA 인증서 및 sslmode=verify-full 설정을 검증한다. SESSION_SECRET 및 Grafana 관리자 비밀번호를 설정한다. Grafana는 localhost 바인딩을 유지한다. 운영 database 서비스와 backend 의존성, DB bind mount를 제거하고 backend 및 모니터링 서비스와 healthcheck를 유지한다. 개발 Compose는 유지한다. 아래는 전환 후 명령이다.

```bash
prod() { docker compose --env-file .env.production -f docker-compose.prod.yml "$@"; }
prod config >/dev/null
prod up -d --build
prod ps
curl -fsS http://127.0.0.1:8000/health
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


## 외부 접속 및 모니터링

HTTPS 도메인, 인증서 및 리버스 프록시는 배포 단계에서 검증한다. 8000, 3000 및 exporter 포트는 인터넷에 공개하지 않는다. 내부 /health와 외부 HTTPS 응답을 별도로 확인한다. Grafana 접근 예시:

```bash
aws ssm start-session --target i-INSTANCE_ID --document-name AWS-StartPortForwardingSession --parameters '{"portNumber":["3000"],"localPortNumber":["13000"]}' --region ap-northeast-2
```

브라우저 localhost:13000에서 Grafana 확인. 앱 임시 점검은 portNumber 8000, localPortNumber 18000을 사용한다. CloudWatch EC2/RDS 기본 지표, Prometheus targets, FastAPI 요청량/응답 시간/오류율, Node Exporter 및 cAdvisor 지표를 검증한다. 알림 세부 구성은 후속 결정한다.

## 백업 및 복구

RDS 자동 백업, 스냅샷 및 시점 복구를 설정한다. 논리 백업은 custom-format dump와 SHA-256을 비공개 S3에 IAM 최소 권한으로 보관한다. 기존 backup_postgres.sh 및 restore_postgres.sh는 컨테이너 DB/OCI 전용이므로 RDS 전환 전 운영에 사용하지 않는다. 복구는 별도 테스트 DB에서 수행하고 endpoint, checksum, 용어·관계 행 수, 학습 기록 및 /health를 검증한다.

## 업데이트 및 시연

배포 커밋 확인, DB 백업, prod config, prod up -d --build, prod ps, prod logs --tail=200 backend, /health 및 실제 학습을 확인한다. prod down은 RDS를 삭제하지 않는다.

- [ ] SSM 및 RDS 연결 정상
- [ ] RDS 비공개 확인
- [ ] 외부 HTTPS 및 /health 정상
- [ ] 실제 데이터 적재 및 신규 학습/FSRS 검증
- [ ] 재접속 및 컨테이너 재기동 후 학습 기록 유지
- [ ] CloudWatch, Prometheus, Grafana 검증
- [ ] 배포 커밋 및 검증 결과 기록

Billing/Cost Explorer에서 실제 비용을 확인한다. EC2 중지 후에도 EBS, RDS, 스냅샷 등 비용이 남을 수 있다. [운영 점검](troubleshooting.md)
