# Deployment and Operations

## 1. 운영 목표 및 실제 구축 상태

AWS 서울 리전(`ap-northeast-2`)에 Terraform으로 인프라를 구축하고 FastAPI·Private RDS 운영 검증 및 독립 백업 복원을 수행했다. 2026-12-18 운영 리소스를 철거했으며 현재 시연은 로컬 환경을 사용한다. 아래 구축·재배포 절차는 운영 당시 구성과 향후 재현 방법을 설명한다.

### 1.1 실제 운영 아키텍처

- VPC 1개, 2 Availability Zones
- Public Subnet 2개 및 Private Subnet 2개
- EC2 `t3.medium`, Ubuntu 24.04 LTS, gp3 EBS 20GB
- Private RDS PostgreSQL `db.t4g.micro`, gp3 20GB, Single-AZ
- SSM Session Manager 및 EC2 IAM Role
- SSH TCP 22 미개방, RDS TCP 5432는 EC2 Security Group에서만 허용
- Backend 및 Grafana loopback 바인딩, SSM Port Forwarding으로 접근. 공개 도메인·HTTPS는 미구축
- CloudWatch EC2/RDS 기본 지표 및 Prometheus, Grafana, Node Exporter, cAdvisor
- RDS 자동 백업 설정, 최종 스냅샷, 논리 백업 로컬 보존 및 독립 복원

ALB, Auto Scaling, Multi-AZ 및 NAT Gateway는 초기 비용과 규모를 고려해 도입하지 않았다. 두 AZ에 서브넷을 두었지만 EC2와 RDS는 각각 단일 인스턴스이며 현재 고가용성 구성은 아니다.

### 1.2 최종 구축·운영 상태 (2026-12-18)

| 항목 | 상태 |
|---|---|
| VPC / Subnet / Route / IGW | Terraform 구축 완료 |
| EC2 t3.medium / EBS gp3 20GB / EIP | 구축 완료 |
| Private RDS PostgreSQL 16.13 / db.t4g.micro | 구축 완료 |
| RDS Single-AZ / Public Access Disabled | 확인 완료 |
| IAM Role / Instance Profile | 구축 완료 |
| SSM Online 및 실제 접속 | 확인 완료 |
| Terraform Bootstrap | 관리 리소스 6개 |
| Terraform Production | 관리 리소스 35개 |
| S3 Remote State | 두 PC에서 연결 확인 |
| Terraform Plan | Bootstrap / Production No changes |
| EC2 cloud-init | 자동 설치 성공, 약 213.52초 |
| 기본 환경 AMI | 로컬 보관·복원·SSM 접속 확인 |
| FastAPI 운영 배포 | FastAPI 0.7.1, 모니터링 포함 5개 컨테이너 |
| FastAPI → RDS 연결 | TLS verify-full 및 Health Check 정상 |
| 최종 용어·관계 데이터 RDS 적재 | 1,049개 / 11,112개 확인 |
| 도메인·HTTPS 서비스 | 미구축; SSM Port Forwarding으로 검증 |
| AWS 운영 모니터링 | Prometheus 4개 Target UP, Grafana 및 CloudWatch 지표 확인 |
| RDS 논리 백업·복원 | SHA-256 및 독립 DB 복원 8개 집계 일치 |
| 최종 AMI | 로컬 보존 및 복원 부팅·SSM 확인 |
| AWS 운영 종료 | Production 35개, Bootstrap 6개 철거 |

인프라 세부 내용과 구축 증거는 [AWS 인프라 구축 및 검증 기록](aws-infrastructure.md)을 참조한다.

## 2. 로컬 실행 및 회귀 테스트

로컬 개발 및 시연은 Docker Compose의 PostgreSQL 컨테이너를 사용한다. 운영 RDS와 별도 환경이다.

저장소 루트에서 PowerShell을 실행한다. 새 개발 환경이면 `.env.example`을 `.env`로 복사하고 DB 접속 정보와 세션 시크릿을 설정한다.

```powershell
docker compose up --build -d
Invoke-RestMethod http://localhost:8000/health

docker compose -f docker-compose.test.yml run --build --rm tests
```

정상 상태 예시:

```json
{"status":"ok","database":"ok","version":"0.7.1"}
```

개발 환경의 PostgreSQL 데이터는 Docker Volume에 저장한다. 테스트는 개발 DB와 분리된 격리 테스트 DB를 사용한다. 로컬 최종 디자인 및 학습 흐름 시연은 2026-12-11 완료했다.

## 3. Terraform 구축 및 State 관리

Terraform은 최초 인프라 구축부터 사용한다. CLI 및 AWS Provider를 사용하며 HCP Terraform/Enterprise는 사용하지 않는다. Bootstrap과 Production은 별도 Terraform 루트와 별도 State Key를 사용한다.

- Bootstrap: State 전용 S3 버킷 및 보호 설정, 관리 리소스 6개
- Production: VPC, Subnet, EC2, RDS, IAM, 백업 S3 등, 관리 리소스 35개
- State: S3 Versioning, SSE-S3, Public Access Block
- Locking: S3 Native Locking(`use_lockfile=true`), DynamoDB 미사용
- 두 작업 PC에서 동일한 Backend 및 State Key 사용
- State, Secret, 실제 tfvars, backend.hcl, plan 파일은 Git 제외
- `.terraform.lock.hcl`과 변수 예시 파일은 Git 관리

### 3.1 사전 확인

PowerShell에서 저장소 루트를 기준으로 실행한다.

```powershell
terraform version
aws --version
aws sts get-caller-identity
```

Terraform AWS Provider는 6.75.0, 데스크톱 Terraform CLI는 1.17.3으로 검증했다. 실제 계정 ID와 리전은 배포 전에 확인한다.

### 3.2 Bootstrap

```powershell
Set-Location infra/terraform/bootstrap
Copy-Item terraform.tfvars.example terraform.tfvars
notepad terraform.tfvars
```

실제 부트캠프 AWS 계정 ID를 입력하고 실행한다.

```powershell
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
```

계획에서 State 전용 버킷 및 보호 설정을 확인한 뒤 적용한다.

```powershell
terraform apply tfplan
terraform output -raw state_bucket
Copy-Item backend.tf.example backend.tf
Copy-Item backend.hcl.example backend.hcl
notepad backend.hcl
```

`backend.hcl`에 실제 버킷 이름과 허용 계정 ID를 설정한다. Versioning 활성화가 확인된 뒤 Bootstrap State를 원격 이전한다.

```powershell
terraform init -migrate-state "-backend-config=backend.hcl"
terraform state list
```

다른 PC에서는 같은 `backend.tf`, `backend.hcl`, `terraform.tfvars`를 준비한 뒤 `terraform init "-backend-config=backend.hcl"`로 기존 State에 연결한다. State Key는 Bootstrap의 `bootstrap/terraform.tfstate`, Production의 `production/terraform.tfstate`다. 제한된 State 사용자에게는 버킷 조회, 해당 State 객체 읽기·쓰기와 해당 `.tflock` 객체 읽기·쓰기·삭제 권한을 부여한다.

### 3.3 운영 인프라 계획 및 적용

```powershell
Set-Location ../aws
Copy-Item terraform.tfvars.example terraform.tfvars
Copy-Item backend.hcl.example backend.hcl
notepad terraform.tfvars
notepad backend.hcl
```

실제 계정 ID와 State 버킷을 설정한다. 최초 AMI 검색 후 운영 AMI를 고정할 경우 Canonical Ubuntu 24.04 LTS AMI ID를 `ubuntu_ami_id`에 입력한다.

```powershell
terraform init "-backend-config=backend.hcl"
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
```

Plan에서 EC2·RDS 수량, RDS 비공개, EIP, 인바운드 443, IAM/SSM 권한, 불필요한 NAT/ALB 미생성, 예상하지 않은 삭제·교체를 확인한 뒤 승인된 계획만 적용한다.

```powershell
terraform apply tfplan
terraform output
terraform state list
```

검증 시 Bootstrap 6개, Production 35개 관리 리소스를 확인했고 Bootstrap 및 Production 모두 No changes를 확인했다. Production State의 37개 조회 항목에는 관리 리소스 35개와 data source 2개가 포함된다.

Plan은 비용 견적이 아니다. 실제 비용은 사용 시간, EBS/RDS 할당 용량, EIP, S3, 백업, 트래픽, 로그 및 CPU 크레딧 등에 따라 달라진다. AWS Billing/Cost Explorer에서 실제 청구액을 확인한다. 운영 DB와 State 버킷을 보호하고 `terraform destroy`를 일반적인 서비스 종료 수단으로 사용하지 않는다. 활성 State Lock을 강제 해제하지 않는다.

## 4. SSM 및 RDS 연결

관리자는 SSM Session Manager로 EC2에 접속한다. SSH TCP 22는 열지 않는다.

```powershell
aws ssm start-session --target (terraform output -raw app_instance_id) --region ap-northeast-2
```

Terraform Output에서 RDS endpoint를 확인한다.

```powershell
terraform output -raw database_host
terraform output -raw database_name
terraform output -raw database_master_secret_arn
```

RDS는 Private Subnet에 있으며 Public Access가 비활성화되어 있다. DB Security Group은 EC2 Application Security Group에서 오는 TCP 5432만 허용한다.

### 4.1 RDS 연결 확인 및 재배포 절차

실제 AWS 운영에서 FastAPI의 Private RDS TLS verify-full 연결 및 Health Check를 검증했다. 재배포 시 다음 절차를 따른다.

1. RDS 관리형 Secret을 안전하게 조회한다.
2. 관리자 계정으로 애플리케이션 전용 DB 사용자와 최소 권한을 생성한다.
3. RDS CA 인증서를 준비한다.
4. Backend 환경변수의 `DATABASE_URL`을 RDS endpoint로 지정한다.
5. TLS hostname 검증을 포함한 `sslmode=verify-full` 연결 설정을 적용한다.
6. SSM으로 EC2에 접속해 DNS 및 TCP 연결을 확인한다.

```bash
getent hosts "$RDS_ENDPOINT"
nc -vz "$RDS_ENDPOINT" 5432
```

위 연결 검사는 네트워크 경로 확인일 뿐 DB 인증 및 애플리케이션 readiness 검증을 대체하지 않는다. 이후 `/health`와 실제 SQL 쿼리로 연결을 확인한다.

## 5. 운영 환경 준비 및 Compose 전환

### 5.1 초기 Compose 상태

현재 저장소의 `docker-compose.prod.yml`에는 다음 서비스가 정의되어 있다.

```text
docker-compose.prod.yml
├─ database (PostgreSQL 16)
├─ backend (FastAPI)
├─ prometheus
├─ grafana
├─ node-exporter
└─ cadvisor
```

Backend는 현재 `database` 서비스의 healthy 상태에 의존한다. 따라서 이 파일은 아직 Private RDS 전환이 완료된 운영 Compose가 아니다.

### 5.2 AWS 운영 당시 Compose 및 재배포

AWS에서 PostgreSQL 컨테이너와 Backend의 `depends_on: database`를 제거한 5개 서비스 구성을 실행했고 Backend를 Private RDS에 연결했다. 현재 저장소의 `docker-compose.prod.yml`은 컨테이너 DB 구성으로 유지되므로 재배포 시 RDS 전용 Compose 설정을 별도 준비해야 한다.

```text
EC2
├─ backend (FastAPI) ──→ Private RDS PostgreSQL
├─ prometheus
├─ grafana
├─ node-exporter
└─ cadvisor
```

개발용 `docker-compose.yml`과 로컬 PostgreSQL은 유지한다. 운영 환경에서는 다음을 적용한다.

- `DATABASE_URL`: Private RDS endpoint 및 전용 DB 계정
- RDS CA 및 `sslmode=verify-full`
- `SESSION_SECRET`: 안전한 난수 값
- Grafana 관리자 비밀번호: 안전한 비밀정보
- 운영 환경변수 파일 권한 제한(예: chmod 600)
- Secrets Manager 또는 안전한 Secret 주입 방식
- Backend와 Grafana를 localhost에 바인딩하고 SSM Port Forwarding으로 접근
- Backend Health Check는 실제 DB readiness를 확인

재배포 시 `docker-compose.prod.yml`을 참고해 RDS 전용 Compose 파일(아래 예시 이름 `docker-compose.rds.yml`; 저장소에 존재한다고 가정하지 않음)을 별도로 준비한다. DB 서비스·의존성 제거, TLS CA 및 연결 설정, loopback 바인딩을 확인한 후 아래 명령을 사용한다.

```bash
prod() {
  docker compose --env-file .env.production -f docker-compose.rds.yml "$@"
}

prod config
prod up -d --build
prod ps
prod logs --tail=200 backend
curl -fsS http://127.0.0.1:8000/health
```

현재 Compose를 수정 없이 실행하면 PostgreSQL 컨테이너가 별도로 기동하므로, 이를 RDS 운영 배포 명령으로 사용하지 않는다.

## 6. 용어 및 관계 데이터 적용

운영 DB에 최종 데이터를 적재할 때는 먼저 백업과 복구 경로를 준비하고, 원장 및 관계 파일의 버전·체크섬을 기록한다.

### 6.1 용어 원장

v239 원장 기준:

- 전체 용어 1,049개
- 필수 용어 605개
- 나머지 전체 범위 용어 444개
- 영구 `term_id` 유지

VM에 원장 파일을 준비하고 실제 경로로 바꿔 실행한다.

```bash
prod cp ./v239.xlsx backend:/tmp/v239.xlsx
prod exec backend python -m server.db.content_sync /tmp/v239.xlsx --sheet Cards
```

기본 실행은 dry-run이다. 신규·변경·동일·누락 개수와 `term_id`를 확인한다. 예상 결과가 맞으면 같은 명령에 `--apply`를 추가한다. 신규 운영 DB에서는 원장 기준 용어 1,049개가 정확히 반영됐는지 확인한다. MISSING 항목을 자동 삭제하지 않는 기존 동기화 정책을 유지한다.

### 6.2 관계 데이터

최종 관계 후보 13,663쌍을 의미 판정하고 제외 후보 2,586쌍을 재검토해 35쌍을 복원했다.

| 항목 | 수량 |
|---|---:|
| 최종 채택 관계 | 11,112쌍 |
| 최종 제외 | 2,551쌍 |
| 채택 관계 중 약한 관계 | 735쌍 |

복원 결과를 반영한 관계 판정 파일을 준비하고 배포 DB의 용어 ID와 대조한다.

```bash
prod cp ./relations.json backend:/tmp/relations.json
prod exec backend python scripts/validate_relation_results.py /tmp/relations.json \
  --normalized-output /tmp/relations.normalized.json \
  --report-output /tmp/relation_validation_report.json
```

위 스크립트는 정규화 결과와 검증 보고서를 생성한다. 이것만으로 `glossary_links`에 데이터가 적재되는 것은 아니다. 실제 운영 RDS에는 최종 관계 11,112행을 적재하고 강도별 집계 및 관계 기반 신규 학습 순서 구조를 검증했다. 재배포 시 검증된 관계 적재 SQL 등 별도 비공개 자료를 준비하고 관계 행 수, 중복·자기참조·알 수 없는 term_id 및 그래프 검증 결과를 확인한다.

## 7. 외부 접속 및 모니터링

### 7.1 공개 HTTPS (미구축; 향후 확장)

실제 운영 검증은 SSM Port Forwarding으로 수행했다. 공개 서비스로 확장할 경우 다음을 구성하고 검증한다.

- 도메인 DNS → Elastic IP
- TLS 인증서
- HTTPS Reverse Proxy
- 외부 TCP 443 접속
- Backend 8000 및 Grafana 3000의 직접 인터넷 노출 방지
- 외부 HTTPS 응답과 내부 `/health` 결과를 각각 확인

Terraform Security Group이 TCP 443을 허용하는 것과 실제 HTTPS 서비스 제공은 구분한다. 이번 운영에서는 도메인·인증서·Reverse Proxy를 구성하지 않았다.

### 7.2 Backend 및 Grafana SSM Port Forwarding

운영 당시 Backend와 Grafana는 EC2 localhost에 바인딩하고 SSM Port Forwarding으로 접근했다. 아래는 재배포 시 Grafana 접속 예시다.

```bash
aws ssm start-session \
  --target i-INSTANCE_ID \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["3000"],"localPortNumber":["13000"]}' \
  --region ap-northeast-2
```

브라우저에서 `http://localhost:13000`을 연다. Backend 임시 점검은 원격 포트 8000, 로컬 포트 18000으로 별도 포워딩한다.

### 7.3 운영 모니터링 검증

| 구성 | 검증 항목 |
|---|---|
| CloudWatch | EC2·RDS 기본 지표 및 로그 |
| Prometheus | Targets 및 scrape 성공 |
| Grafana | Dashboard 및 데이터 소스 |
| Node Exporter | CPU·메모리·파일시스템 |
| cAdvisor | 컨테이너별 자원 사용량 |
| FastAPI | 요청량·응답 시간·오류율 메트릭 |
| Docker Health Check | Backend 및 의존 서비스 상태 |

실제 운영에서 Prometheus Target 4개 UP, Grafana 대시보드 및 CloudWatch EC2/RDS 지표를 확인했다. CloudWatch Logs 그룹은 없었으며 Docker 보존 로그를 확인했다. 부하 테스트와 알림 검증은 미실시다. 실측 수치는 13절을 참조한다.

## 8. 백업 및 복구

RDS 자동 백업 보존 기간은 Terraform에서 7일로 설정했고, 삭제 보호와 최종 Snapshot을 활성화했다. 별도 PostgreSQL 논리 백업은 custom-format dump와 SHA-256을 사용하며 비공개 S3 백업 버킷도 구성했다. 최종 논리 백업은 로컬에 보존하고 독립 PostgreSQL에 복원했다. RDS 최종 스냅샷은 생성 확인 후 철거 시 삭제했다.

기존 `backup_postgres.sh` 및 `restore_postgres.sh`는 컨테이너 DB/OCI 환경 전용이다. RDS 전환 전에 이 스크립트를 운영 RDS 백업·복원용으로 사용하지 않는다.

RDS 논리 백업은 다음과 같이 수행한다. DB 비밀번호를 명령행에 직접 입력하지 않고 Secrets Manager 또는 안전한 환경변수 주입을 사용한다.

```bash
pg_dump --format=custom --no-owner --no-acl \
  --host "$DB_HOST" \
  --username "$DB_USER" \
  --dbname "$DB_NAME" \
  --file connected-it-learning.dump

sha256sum connected-it-learning.dump > connected-it-learning.dump.sha256
```

복구는 운영 DB를 덮어쓰지 않고 별도 테스트 DB에서 수행한다. Endpoint, checksum, 용어·관계 행 수, 사용자 학습 기록 및 `/health`를 확인한다. 최종 논리 백업은 로컬에 보존하고 별도 PostgreSQL에 복원했다. 실측 결과는 13절을 참조한다.

AMI에는 RDS 데이터가 포함되지 않으므로 AMI와 RDS Snapshot·논리 백업을 각각 보존한다. 상세 절차는 [AMI 백업·복원 매뉴얼](ami-backup-restore.md)을 참조한다.

## 9. 업데이트 및 시연

운영 앱 배포 후 업데이트할 때는 다음 순서를 따른다.

1. 배포 대상 Git commit SHA 확인
2. RDS 백업 상태 확인
3. 운영 환경변수 및 Secret 확인
4. RDS 전환용 Compose 설정 검증
5. Compose 설정 확인
6. Backend 및 모니터링 컨테이너 갱신
7. Health Check 및 실제 학습 검증
8. 배포 commit SHA와 검증 결과 기록

```bash
prod config
prod up -d --build
prod ps
prod logs --tail=200 backend
curl -fsS http://127.0.0.1:8000/health
```

`prod down`은 Compose 서비스만 중지하며 RDS 인스턴스, RDS 데이터 및 Terraform 리소스를 삭제하지 않는다. 운영 데이터와 백업을 별도로 확인하지 않고 DB 컨테이너 볼륨이나 AWS 리소스를 삭제하지 않는다.

## 10. 최종 운영 검증 체크리스트 (2026-12-18)

- [x] SSM 접속 및 Backend/Grafana Port Forwarding
- [x] RDS Private 연결 및 TLS hostname 검증, `/health` 정상
- [x] AWS 운영 Compose에서 PostgreSQL 컨테이너 제외
- [x] 최종 용어 1,049개 및 관계 11,112쌍 적재·검증
- [x] 로그인·신규 학습·평가 저장 및 FSRS 데이터 무결성
- [x] 관계 기반 신규 학습 순서 구조 검증
- [x] Prometheus Targets 4개 UP, Grafana Dashboard, CloudWatch EC2/RDS 지표
- [x] RDS 논리 백업 로컬 보관·독립 DB 복원, 최종 스냅샷 생성 확인
- [x] 최종 서비스 AMI 생성·로컬 보관·복원 부팅 및 SSM 접속
- [x] Terraform State 로컬 보존 및 41개 리소스 철거
- [ ] AWS 전체 기능 회귀(음원·폰트·통계·인증샷·이벤트 등)
- [ ] 공개 HTTPS
- [ ] 부하 테스트·CloudWatch Logs 및 알림 검증
- [ ] RDS 스냅샷 자체 복원 및 AMI·DB 통합 서비스 복원

기타 상세 결과와 한계는 13절 및 [포트폴리오 증빙](portfolio-evidence.md)을 참조한다.

## 11. AWS 삭제 전 데이터 보존 및 정리

AWS 인프라를 삭제하기 전에는 서비스와 데이터를 복원할 수 있는지 먼저 검증한다. 다음 순서를 따른다.

1. GitHub 최종 코드 및 문서 커밋 SHA 기록
2. Terraform Bootstrap·Production State 보존
3. RDS 논리 백업 및 최종 Snapshot 생성
4. 논리 백업 체크섬 생성 및 별도 테스트 DB 복원
5. 최종 서비스 AMI 생성 및 로컬 다운로드
6. AMI 파일 SHA-256 확인, 재업로드 및 임시 EC2 복원
7. Excel 원장, 관계 판정 결과, MP3 1,543개, Manifest 보존
8. 시연 계정·학습 이력·해금 데이터와 포트폴리오 증거 자료 보존
9. 보존 자료의 파일 크기·체크섬·복원 결과 확인
10. 별도 승인된 삭제 계획에 따라 운영 리소스 정리
11. AWS 리소스 및 잔여 과금 확인

Terraform State 버킷과 PostgreSQL 백업 버킷은 로컬 보존과 복원 확인 전에 삭제하지 않는다. EC2를 중지해도 EBS, RDS, EIP, Snapshot 및 S3 저장 비용이 남을 수 있으므로 Billing/Cost Explorer와 리소스 목록을 함께 확인한다.

세부 백업·복원 절차는 [AMI 백업·복원 매뉴얼](ami-backup-restore.md), 인프라 구축 기록은 [AWS 인프라 구축 및 검증](aws-infrastructure.md)을 참조한다.

## 12. 운영 점검 및 장애 대응

문제 발생 시 다음 자료를 먼저 확보한다.

- `docker compose ps -a`
- `docker compose logs --tail=200 backend`
- `GET /health` 응답
- EC2 System / Instance Status Check
- SSM Managed Instance 상태
- RDS 상태 및 Security Group
- Terraform Plan과 State 조회 결과

인프라 변경은 Terraform Plan을 검토한 뒤 승인한다. 운영 장애 대응 절차와 증거는 [Troubleshooting](troubleshooting.md)에 기록한다.

## 13. 최종 운영 검증 기록 (2026-12-18 KST)

실제 운영 Compose는 backend, Prometheus, Grafana, Node Exporter, cAdvisor의 5개 컨테이너로 구성했다. PostgreSQL은 Private RDS를 사용하고 backend 8000 및 Grafana 3000은 loopback에서 SSM Port Forwarding으로 접근했다. Health Check는 status=ok, database=ok, version=0.7.1이었다.

| 데이터 | 건수 |
|---|---:|
| users | 2 |
| glossary | 1,049 |
| glossary_links | 11,112 |
| relation_types | 8 |
| user_term_progress | 50 |
| review_logs | 72 |
| user_unlocks | 9 |

중복 진행 상태, 고아 Review Log, Review 없는 진행 상태, FSRS 상태·평가 및 최신 복습 시각·due 일관성 검사에서 이상 0건을 확인했다. 관계 강도는 강함 5,688, 보통 4,689, 약함 735개다.

Prometheus Target 4개가 UP이었다. Grafana 관측 구간에서 p95 약 4.93ms, 호스트 CPU 약 2~5%, 메모리 약 27~29%였다. 5xx 패널의 No data는 오류 0건을 입증하지 않는다. CloudWatch EC2/RDS 지표를 확인했으나 CloudWatch Logs 그룹은 없었고 Docker 보존 로그를 확인했다. 부하 테스트나 알림 검증은 수행하지 않았다.

PostgreSQL 논리 백업과 AMI 복원 부팅 검증 후 Terraform 운영 35개 및 Bootstrap 6개를 철거했다. 현재 AWS 서비스는 종료 상태다. 공개 HTTPS, 통합 서비스 복원, 전체 기능 회귀는 미실시이며 학습 직후 통계 이동 문제는 후속 과제다.
