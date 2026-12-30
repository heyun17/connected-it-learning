# AWS Terraform

서울 리전에 EC2 한 대와 비공개 RDS PostgreSQL 한 대를 구성한다. VPC에는 두 AZ에 걸쳐 Public Subnet과 Private Subnet을 각각 두 개 만들고, EC2와 Single-AZ RDS는 동일한 기본 AZ에 둔다. EC2의 공개 IPv4 하나를 Elastic IP로 고정한다. 인바운드 TCP 443을 허용하지만 이번 운영에서 공개 도메인·HTTPS는 구축하지 않았고 SSM Session Manager 및 Port Forwarding을 사용했다. RDS 5432는 EC2 보안 그룹에만 허용한다.

2026-12-18 운영 및 Bootstrap 리소스를 철거했으며 현재 AWS 서비스는 종료 상태다. 아래 절차는 새 환경에 재배포할 때 사용한다. Terraform 1.10 이상, AWS CLI, 대상 AWS 계정의 배포 권한이 필요하다. SSM 접속에는 Session Manager Plugin도 필요하다. 두 Terraform 구성 모두 입력한 계정 ID가 실제 AWS 자격 증명의 계정과 일치하는지 검사한다. AWS CLI에서 별도 프로필을 쓰는 경우 PowerShell에서 `$env:AWS_PROFILE`을 설정한다.

## 첫 번째 작업 PC에서 State 버킷 생성

저장소 루트에서 PowerShell을 연다.

```powershell
aws sts get-caller-identity
Set-Location infra/terraform/bootstrap
Copy-Item terraform.tfvars.example terraform.tfvars
notepad terraform.tfvars
```

`terraform.tfvars`에 사용할 부트캠프 AWS 계정 ID를 입력한 뒤 실행한다.

```powershell
terraform init
terraform validate
terraform plan -out=tfplan
```

계획에서 State 전용 버킷 한 개와 보호 설정을 확인한 뒤 적용한다.

```powershell
terraform apply tfplan
terraform output -raw state_bucket
Copy-Item backend.tf.example backend.tf
Copy-Item backend.hcl.example backend.hcl
notepad backend.hcl
```

`backend.hcl`에 실제 버킷 이름과 동일한 계정 ID를 입력한다. Versioning 활성화가 전파된 뒤 아래 명령을 실행하고 state 복사 확인에 응답한다.

```powershell
terraform init -migrate-state "-backend-config=backend.hcl"
terraform state list
```

다른 작업 PC에서는 `backend.tf.example`을 `backend.tf`로 복사하고 같은 `backend.hcl`과 `terraform.tfvars`를 준비한 다음 `terraform init "-backend-config=backend.hcl"`로 기존 state에 접속한다. 두 루트의 state 키는 각각 `bootstrap/terraform.tfstate`, `production/terraform.tfstate`다. 제한된 State 사용자에게는 버킷 목록 조회, 해당 state 객체 읽기·쓰기와 해당 `.tflock` 객체 읽기·쓰기·삭제 권한을 부여한다.

## 운영 인프라 계획

```powershell
Set-Location ../aws
Copy-Item terraform.tfvars.example terraform.tfvars
Copy-Item backend.hcl.example backend.hcl
notepad terraform.tfvars
notepad backend.hcl
```

`terraform.tfvars`에 같은 계정 ID를, `backend.hcl`에 실제 State 버킷 이름과 계정 ID를 입력한다. 최초 계획에서는 Canonical의 Ubuntu 24.04 LTS AMI를 검색한다. 이후 자동 AMI 교체를 피하려면 첫 계획에서 확인한 ID를 `ubuntu_ami_id`에 고정하고 계획을 다시 생성한다.

```powershell
terraform init "-backend-config=backend.hcl"
terraform validate
terraform plan -out=tfplan
```

계획에서 EC2 1대, Single-AZ RDS 1대, RDS 비공개, 공개 IPv4 1개, 인바운드 443만 공개, 생성될 리소스와 비용을 확인한 뒤 `terraform apply tfplan`을 실행한다. EC2는 추가 CPU 크레딧 청구를 피하기 위해 Standard 모드를 사용한다. Elastic IP는 인스턴스를 정지해도 주소를 할당한 동안 비용이 발생한다. RDS 관리자 자격 증명은 AWS Secrets Manager가 관리하며 시크릿 비용이 별도로 발생한다.

## 인프라 적용 후

```powershell
terraform output
aws ssm start-session --target (terraform output -raw app_instance_id) --region ap-northeast-2
```

실제 AWS 운영에서는 Backend·Grafana를 loopback에 바인딩하고 SSM Port Forwarding으로 접근했다. 공개 서비스 확장 시에만 `app_public_ipv4`를 도메인의 DNS 레코드에 설정하고 HTTPS 리버스 프록시·인증서를 구성한다. TCP 443만 공개하도록 정의되어 있으므로 ACME 방식 선택 시 이 조건을 반영한다. Prometheus, Grafana, Node Exporter, cAdvisor는 Backend와 함께 운영 Compose에서 구동했다. 현재 저장소의 `docker-compose.prod.yml`에는 컨테이너 DB가 포함되어 있으므로 RDS 전용 설정을 별도 준비한다. [배포 및 운영](../../docs/deployment-operations.md)을 참조한다.

RDS 관리자 시크릿은 초기 DB 설정에만 사용한다. 앱에는 별도 DB 계정을 쓰고 DB 호스트명과 RDS CA를 사용해 `sslmode=verify-full`로 연결한다. 운영 Compose의 RDS 연결과 실제 데이터 이관은 인프라 생성 후 진행한다.

RDS 자동 백업 보존 기간은 7일이다. 논리 백업과 체크섬은 EC2 호스트에서 `backup_uri`의 `postgresql/` 경로로 업로드한다. EC2 역할에는 해당 경로에 쓰는 권한만 부여되어 있으며, 복구에는 읽기 권한을 가진 운영자 자격 증명이 필요하다. State 버킷과 논리 백업 버킷은 서로 분리되어 있다.

## EC2 초기화 자동화

신규 EC2는 user_data를 통해 bootstrap-ec2.sh를 실행한다.

자동 설치 대상:

- Git
- Docker Engine
- Docker Compose
- AWS CLI v2
- PostgreSQL Client 16
- ca-certificates, curl, unzip, jq

Elastic IP 연결이 지연되면 인터넷 연결을 최대 60회 검사한 뒤 설치를 시작한다. Docker 서비스는 자동 시작하도록 설정한다.

스크립트는 Ubuntu 24.04 LTS 및 amd64 환경을 대상으로 하며 UTF-8 BOM 없이 LF 줄바꿈으로 저장한다. 패키지의 세부 버전은 고정하지 않는다.

기존 EC2의 불필요한 교체 및 재시작을 방지하기 위해 lifecycle의 ignore_changes에 associate_public_ip_address와 user_data를 지정한다. 초기화 스크립트 변경은 기존 EC2에 자동 적용되지 않는다.

## EC2 초기화 검증

SSM으로 EC2에 접속한 뒤 다음 명령을 실행한다.

```bash
sudo cloud-init status --wait --long
sudo tail -n 30 /var/log/cloud-init-output.log
git --version
sudo docker --version
sudo docker compose version
aws --version
psql --version
sudo systemctl is-active docker
sudo systemctl is-enabled docker
```

Cloud-init 오류가 없고 EC2 bootstrap completed successfully 메시지가 출력되는지 확인한다.

2026-12-10 검증 결과:

- 기본 Ubuntu AMI에서 자동 설치 성공
- Elastic IP 지연 연결 및 네트워크 재시도 성공
- Docker 실행 및 자동 시작 확인
- Terraform 재계획 결과 No changes 확인
- 테스트 EC2, EBS 및 Elastic IP 삭제 확인
