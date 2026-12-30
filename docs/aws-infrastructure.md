# AWS 인프라 구축 및 검증 기록

운영 검증·철거 기준: 2026-12-18 KST (초기 구축 기록: 2026-12-12)  
인프라 구현 기준 커밋: [94157b4](https://github.com/heyun17/connected-it-learning/commit/94157b4)

이 문서는 Connected IT Learning의 AWS 인프라 설계, Terraform 구축 결과, EC2 초기화 자동화, 접근 제어 및 백업·복원 검증을 기록한다. **인프라 구축 완료와 애플리케이션 운영 배포 완료는 구분한다.** 이후 FastAPI 배포 및 RDS 연결을 검증하고 AWS 리소스를 철거했다. 초기 구축 기록과 최종 결과를 구분한다.

관련 문서:
- [Terraform 실행 안내](../infra/terraform/README.md)
- [아키텍처](architecture.md)
- [배포 및 운영 절차](deployment-operations.md)
- [AMI 백업·복원 매뉴얼](ami-backup-restore.md)

## 1. AWS 아키텍처

### 1.1 네트워크 구성

AWS 서울 리전(`ap-northeast-2`)에 VPC 하나와 두 Availability Zone의 Public/Private Subnet을 구성했다.

```text
AWS Seoul (ap-northeast-2)
└─ VPC 10.24.0.0/16
   ├─ AZ ap-northeast-2a
   │  ├─ Public Subnet 10.24.0.0/24
   │  │  └─ EC2 t3.medium
   │  │      └─ Elastic IP
   │  └─ Private Subnet 10.24.10.0/24
   │      └─ RDS PostgreSQL (Single-AZ)
   │
   └─ AZ ap-northeast-2c
      ├─ Public Subnet 10.24.1.0/24
      └─ Private Subnet 10.24.11.0/24

   ├─ Internet Gateway
   ├─ Public / Private Route Tables
   ├─ Application / Database Security Groups
   ├─ EC2 IAM Role / Instance Profile
   ├─ SSM Session Manager
   ├─ S3 Terraform State Bucket
   └─ S3 PostgreSQL Backup Bucket
```

| 항목 | 실제 구성 |
|---|---|
| AWS Region | `ap-northeast-2` |
| VPC CIDR | `10.24.0.0/16` |
| AZ | `ap-northeast-2a`, `ap-northeast-2c` |
| Public Subnet | `10.24.0.0/24`, `10.24.1.0/24` |
| Private Subnet | `10.24.10.0/24`, `10.24.11.0/24` |
| Internet Gateway | 1개 |
| Public Route Table | 1개, IGW 기본 경로 |
| Private Route Table | 1개 |
| EC2 | `t3.medium`, Ubuntu 24.04 LTS amd64 |
| EBS | gp3 20GB, 암호화, 인스턴스 종료 시 삭제 |
| RDS | PostgreSQL 16.13, `db.t4g.micro`, gp3 20GB |
| RDS 배치 | Single-AZ, `ap-northeast-2a` |
| RDS Public Access | Disabled |
| 관리자 접속 | SSM Session Manager |
| SSH | TCP 22 인바운드 미개방 |

두 AZ에 서브넷을 구성했지만 RDS는 Single-AZ이며 EC2도 단일 인스턴스다. 따라서 현재 구성은 Multi-AZ 데이터베이스나 고가용성 아키텍처가 아니다. DB Subnet Group에는 두 Private Subnet이 모두 포함되지만 실제 RDS 인스턴스는 Primary AZ 하나에 배치된다.

초기 서비스 규모와 비용을 고려해 ALB, NAT Gateway, Auto Scaling 및 RDS Multi-AZ는 도입하지 않았다. EC2는 Public Subnet에 배치하고 EIP를 연결한다. Private Subnet의 RDS는 인터넷에서 직접 접근할 수 없다.

## 2. 네트워크 및 보안

### 2.1 Security Group 규칙

| 대상 | 방향 | 프로토콜 / 포트 | 출발지·목적지 | 목적 |
|---|---|---|---|---|
| Application SG | Inbound | TCP 443 | `0.0.0.0/0` | HTTPS 진입 |
| Application SG | Inbound | TCP 22 | 미허용 | SSH 직접 접속 차단 |
| Application SG | Outbound | TCP 80, 443 | `0.0.0.0/0` | 패키지 저장소, 컨테이너 레지스트리, AWS endpoint 등 |
| Application SG | Outbound | TCP 5432 | Database SG | PostgreSQL 연결 |
| Database SG | Inbound | TCP 5432 | Application SG | 애플리케이션 서버에서만 DB 접속 |
| Database SG | Inbound | 기타 | 미허용 | 불필요한 DB 접근 차단 |

RDS는 Public Access를 비활성화하고, 데이터베이스 Security Group은 Application Security Group에서 오는 TCP 5432만 허용한다. EC2에 연결된 보안 그룹은 외부에서 TCP 443만 허용하며 SSH 22는 개방하지 않는다.

Terraform에는 TCP 443 인바운드 규칙이 있었지만 공개 도메인·인증서·리버스 프록시를 구축하지 않았다. 실제 Backend 및 Grafana 접근은 loopback과 SSM Port Forwarding으로 검증했다. 공개 HTTPS는 향후 확장 시 별도 구성·검증할 항목이다.

### 2.2 인스턴스 및 자격 증명 보호

- EC2 Metadata Service는 IMDSv2 토큰 사용을 필수로 한다.
- RDS 관리자 비밀번호는 RDS 관리형 Secrets Manager Secret으로 관리한다.
- 애플리케이션에는 별도 DB 계정을 만들고 최소 권한을 부여해야 한다.
- DB 연결 시 RDS endpoint hostname 검증을 포함한 TLS 설정을 적용해야 한다.
- EC2에 장기 AWS Access Key를 저장하지 않는다. Instance Profile의 IAM Role을 사용한다.
- GitHub 비공개 저장소 접근에는 읽기 전용 ED25519 Deploy Key를 사용한다.
- Deploy Key의 개인 키는 Git 저장소에 포함하지 않으며 AMI 생성 전에 제거·폐기 여부를 확인한다.

### 2.3 관리자 접속

관리자는 AWS Systems Manager Session Manager를 사용한다. EC2에 SSH 포트를 개방하거나 SSH 개인 키를 배포하지 않고, IAM 인증을 거쳐 세션을 연결한다. SSM Port Forwarding은 운영 Grafana 등 내부 관리 화면에 접근할 때도 사용할 수 있다.

## 3. Terraform 및 Remote State

### 3.1 Bootstrap / Production 분리

Terraform은 두 개의 독립된 루트로 분리한다.

| 루트 | 책임 | 관리 리소스 |
|---|---|---:|
| `infra/terraform/bootstrap` | Terraform State 전용 S3 버킷 및 보호 설정 | 6개 |
| `infra/terraform/aws` | VPC, Subnet, EC2, RDS, IAM, 백업 S3 등 운영 인프라 | 35개 |

Bootstrap은 State 저장소 자체를 관리하고 Production은 서비스 인프라를 관리한다. State 저장소를 서비스 인프라와 별도 생명주기로 유지해 운영 리소스를 정리할 때 State까지 함께 삭제되는 위험을 줄인다.

### 3.2 S3 Remote Backend

두 Terraform 루트는 동일한 State 전용 S3 버킷을 사용하되 서로 다른 Key에 상태를 저장한다.

| 구분 | Bucket | Key |
|---|---|---|
| Bootstrap | `connected-it-learning-state-717418040320-ap-northeast-2` | `bootstrap/terraform.tfstate` |
| Production | `connected-it-learning-state-717418040320-ap-northeast-2` | `production/terraform.tfstate` |

State Bucket의 설정:

- S3 Versioning 활성화
- SSE-S3 암호화
- S3 Block Public Access
- S3 네이티브 State Locking: `use_lockfile = true`
- Bootstrap / Production State Key 분리
- DynamoDB Lock Table 미사용

State 버킷의 Versioning이 활성화된 것과 두 State 객체가 실제 존재하는 것을 AWS CLI로 확인했다. State 파일에는 민감한 인프라 정보가 포함될 수 있으므로 공개 저장소에 올리지 않는다.

### 3.3 두 PC의 State 공유 및 Plan 검증

노트북과 데스크톱이 동일한 S3 Remote Backend와 State Key를 사용하도록 구성했다. 데스크톱에서 두 Terraform 루트의 Remote State 연결과 기존 리소스 조회를 확인했다.

| 검증 항목 | 결과 |
|---|---|
| Bootstrap Remote State 연결 | 성공 |
| Production Remote State 연결 | 성공 |
| Bootstrap 관리 리소스 | 6개 |
| Production 관리 리소스 | 35개 |
| Production State 조회 결과 | 37개 항목(관리 리소스 35개 + data source 2개) |
| Terraform AWS Provider | 6.75.0 |
| 데스크톱 Terraform CLI | 1.17.3 |
| Bootstrap validate / plan | 성공 / No changes |
| Production validate / plan | 성공 / No changes |

최초 Plan에서 Canonical Ubuntu AMI의 최신 버전이 선택되어 기존 EC2 교체 계획이 발생했다. 운영 중인 AMI ID `ami-05df49a0c77d88a32`를 로컬 비공개 `terraform.tfvars`의 `ubuntu_ami_id`로 고정한 뒤 Production Plan에서 No changes를 확인했다. 기존 EC2가 새 AMI 출시만으로 교체되지 않도록 운영 AMI를 명시적으로 관리한다.

Terraform 실제 변경은 Plan에서 생성·수정·삭제·교체 대상을 검토한 뒤 Apply한다. `terraform.tfvars`, `backend.hcl`, State 및 Plan 파일은 Git에서 제외하고 예시 파일만 저장소에 둔다.

## 4. EC2 초기화 자동화

### 4.1 cloud-init / user_data

EC2 생성 시 `infra/terraform/aws/bootstrap-ec2.sh`를 Terraform `user_data`로 전달한다. Ubuntu 24.04 LTS amd64 최초 부팅 시 패키지 설치, Docker 저장소 설정, Docker Engine 및 Compose 설치, AWS CLI 설치, 서비스 활성화를 자동으로 수행한다.

자동 설치 항목:

- Git
- Docker Engine 및 Docker CLI
- Docker Compose Plugin
- AWS CLI v2
- PostgreSQL Client 16
- CA certificates, curl, unzip, jq 등 기본 도구

스크립트는 Ubuntu 24.04 및 amd64 환경을 확인하고, Docker 저장소에 연결할 수 있을 때까지 최대 60회 네트워크 연결을 재시도한다. 설치 후 버전과 Docker 서비스 상태를 출력한다.

### 4.2 실제 초기화 검증 결과

| 항목 | 확인 결과 |
|---|---|
| OS | Ubuntu 24.04 LTS amd64 |
| Git | 2.43.0 |
| Docker | 29.10.1 |
| Docker Compose | v5.8.1 |
| AWS CLI | 2.43.6 |
| PostgreSQL Client | 16.16 |
| Docker 서비스 | active / enabled |
| cloud-init | done |
| cloud-init errors | 0 |
| recoverable_errors | 0 |
| 초기화 완료 시간 | 약 213.52초 |

약 213.52초는 AMI 생성 시간이나 Terraform 전체 실행 시간이 아니다. 테스트 EC2가 부팅한 후 cloud-init 기반 초기화 스크립트가 설치와 검증을 마칠 때까지의 시간이다.

초기화 자동화는 AWS CLI로 별도 `t3.micro` 테스트 인스턴스를 생성해 검증했다. 이는 전체 Production 인프라를 Terraform destroy/recreate한 검증과는 구분한다.

### 4.3 EIP 연결 지연 대응

EC2 생성 시점과 Elastic IP 연결 시점 사이에 네트워크가 즉시 준비되지 않을 수 있다. 초기화 스크립트에서 외부 HTTPS 연결을 재시도하도록 구성했고, 공인 IP 없이 생성된 테스트 인스턴스에 EIP를 나중에 연결한 경우에도 네트워크 대기 후 설치가 완료되는 것을 확인했다.

테스트용 EC2, EBS 및 EIP는 검증 후 삭제했다.

### 4.4 user_data 변경 관리 주의사항

현재 EC2 리소스는 `user_data` 및 `associate_public_ip_address` 변경을 `ignore_changes`로 처리하고, user_data 변경으로 기존 서버가 자동 교체되지 않도록 설정했다. 따라서 bootstrap 스크립트를 수정해도 이미 실행 중인 EC2에 변경 내용이 자동 적용되지는 않는다. 변경 적용은 별도 서버 재초기화 또는 AMI 교체 절차로 수행해야 한다.

## 5. IAM 및 SSM

### 5.1 EC2 IAM Role

EC2에는 Instance Profile을 통해 다음 IAM Role을 연결한다.

| 권한 | 용도 |
|---|---|
| `AmazonSSMManagedInstanceCore` | Systems Manager 관리형 인스턴스 등록 및 세션 연결 |
| `upload-postgresql-backups` Inline Policy | 지정한 백업 버킷의 `postgresql/*` 경로로 백업 객체 업로드 |

백업 업로드 정책은 `s3:PutObject`, `s3:AbortMultipartUpload`만 허용하고, 리소스 범위를 백업 버킷의 PostgreSQL prefix로 제한한다. Terraform State Bucket에 대한 EC2 접근 권한은 부여하지 않는다.

### 5.2 검증 결과

- EC2 Instance Profile 연결 확인
- SSM Managed Instance Core 정책 연결 확인
- SSM 관리형 인스턴스 Online 확인
- Session Manager 실제 접속 성공
- EC2에서 Instance Profile을 통한 STS assumed-role 인증 확인
- GitHub 읽기 전용 Deploy Key 인증 성공
- SSH 인바운드 TCP 22 미개방 확인

GitHub Deploy Key는 비공개 저장소 읽기 전용으로 사용하며, 실제 애플리케이션 Clone 및 배포는 최종 앱 배포 단계에서 수행한다.

## 6. RDS 구성 및 데이터 보호

### 6.1 실제 구성

| 항목 | 설정 |
|---|---|
| DB Identifier | `connected-it-learning` |
| Engine | PostgreSQL |
| 실제 Engine Version | 16.13 확인 |
| Instance Class | `db.t4g.micro` |
| Database Name | `connected_it_learning` |
| Master Username | `connected_admin` |
| Master Password | RDS 관리형 Secrets Manager Secret |
| Port | TCP 5432 |
| Storage | gp3 20GB |
| Storage Encryption | 활성화 |
| Availability Zone | `ap-northeast-2a` |
| Multi-AZ | Disabled |
| Publicly Accessible | Disabled |
| Backup Retention | 7일 |
| Deletion Protection | Enabled |
| Final Snapshot | 삭제 시 생성하도록 설정 |
| Terraform Lifecycle | `prevent_destroy = true` |

Terraform 설정은 Engine Version을 `16`으로 지정하고 자동 Minor Version Upgrade를 허용한다. 따라서 실제 패치 버전은 AWS에서 조회한 값(검증 시 16.13)을 기준으로 기록한다.

### 6.2 DB 접근 경로

애플리케이션 EC2와 RDS는 같은 VPC에 있는 별도 AWS 리소스다. FastAPI 컨테이너가 RDS endpoint를 통해 TCP 5432로 연결한다. RDS는 EC2 내부에 설치된 PostgreSQL 컨테이너가 아니다.

DB 접속 허용은 Security Group 참조로 제한한다.

```text
FastAPI on EC2
  │
  │ Application Security Group
  │ TCP 5432 outbound
  ▼
RDS PostgreSQL
  │
  │ Database Security Group
  │ TCP 5432 inbound from Application SG only
  ▼
Private RDS endpoint
```

### 6.3 초기 구축 당시 완료와 미완료 구분

| 항목 | 상태 |
|---|---|
| RDS 인스턴스 생성 | 완료 |
| PostgreSQL 16.13 available 확인 | 완료 |
| Private 배치 및 Public Access Disabled | 완료 |
| Storage Encryption | 완료 |
| Deletion Protection 및 7일 백업 설정 | 완료 |
| EC2 Security Group에서 RDS 5432 허용 | 완료 |
| FastAPI의 운영 RDS 연결 | 배포 후 검증 |
| 애플리케이션 전용 DB 계정 및 최소 권한 | 배포 단계 |
| RDS TLS 인증서 및 hostname 검증 | 배포 단계 |
| 최종 용어·관계 데이터 적재 | 배포 단계 |
| 논리 백업 및 별도 DB 복원 테스트 | 미완료 |

RDS 인스턴스가 구축되어 있다는 사실만으로 FastAPI가 RDS를 사용한다고 판단하지 않는다. 현재 로컬 Compose의 PostgreSQL과 AWS RDS는 별도 DB다.

## 7. S3 백업 구조

Terraform State와 PostgreSQL 논리 백업은 서로 다른 S3 버킷으로 분리한다.

| 구분 | 버킷 | 목적 |
|---|---|---|
| Terraform State | `connected-it-learning-state-717418040320-ap-northeast-2` | Bootstrap / Production Remote State |
| PostgreSQL Backup | `connected-it-learning-backups-717418040320-ap-northeast-2` | PostgreSQL 논리 백업 파일 |

### 7.1 PostgreSQL Backup Bucket 설정

- Public Access Block 전체 활성화
- Bucket Owner Enforced
- Versioning 활성화
- SSE-S3(AES256) 기본 암호화
- HTTPS가 아닌 전송(`aws:SecureTransport=false`) 거부
- Terraform `prevent_destroy = true`
- `force_destroy = false`

EC2 IAM Role의 백업 업로드 권한은 `postgresql/*` prefix로 제한한다. 현재 버킷 및 IAM 정책 구성은 완료했지만, 실제 RDS 논리 백업 업로드와 복원은 별도로 검증해야 한다.

## 8. AMI 백업 및 복원

기본 EC2 환경을 AMI로 생성하고 약 1.86GiB의 `.bin` 파일로 로컬 보관했다. 이후 파일을 S3에 재업로드하고 복원용 AMI 및 임시 EC2를 생성해 실제 부팅, SSM 접속, 설치된 소프트웨어 버전 확인 및 EBS 암호화 재적용을 검증했다. 임시 검증 리소스는 정리했다.

이 검증은 **기본 서버 환경의 AMI 백업·복원**이다. 최종 FastAPI 애플리케이션 및 운영 환경을 반영한 서비스 AMI는 앱 배포 완료 후 별도로 생성해야 한다.

AMI에는 RDS 데이터가 포함되지 않는다. 최종 보존 단계에서는 다음을 별도로 수행한다.

- 최종 서비스 AMI 생성
- AMI 파일 로컬 다운로드 및 SHA-256 검증
- AMI 재업로드·복원 및 임시 EC2 부팅 확인
- RDS 최종 스냅샷 생성
- PostgreSQL custom-format 논리 백업 및 SHA-256 생성
- 별도 테스트 DB에 논리 백업 복원
- AMI와 RDS 백업의 보관 위치·시각·체크섬 기록

Deploy Key, 개인 키, 토큰 및 운영 비밀정보가 AMI에 포함되지 않도록 이미지 생성 전에 제거·폐기 여부를 확인한다. AMI 파일과 State 파일은 민감한 운영 자료로 취급한다.

세부 절차는 [AMI 백업·복원 매뉴얼](ami-backup-restore.md)을 참조한다.

## 9. 트러블슈팅 기록

| 증상 | 원인 / 분석 | 해결 및 검증 |
|---|---|---|
| PowerShell `terraform init` 인자 오류 | `backend-config` 인자 전달 문제 | 전체 인자를 따옴표로 감싸 정상 초기화 |
| 최초 Apply 후 EC2 및 EIP Association 교체 계획 | EIP 연결 후 `associate_public_ip_address`가 true로 읽혀 false 설정과 불일치 | 해당 속성 `ignore_changes` 적용, No changes 확인 |
| SSM 붙여넣기 / Backspace 입력 오류 | 터미널 입력 처리 문제 | Bash 전환 및 명령 단위 실행 |
| Docker `NO_PUBKEY` | GPG 키 다운로드 명령 오류로 키 파일 미생성 | 공식 키 재다운로드, apt update 및 설치 성공 |
| GitHub HTTPS Clone 인증 요구 | 비공개 저장소 접근 | 읽기 전용 Deploy Key, SSH over 443, 공식 host fingerprint 확인 |
| GitHub 공개키 형식 오류 | Base64 부분만 등록 | `ssh-ed25519`부터 comment까지 공개키 전체 한 줄 등록 |
| PowerShell에서 Bash ParserError | Bash 스크립트를 파일이 아닌 PowerShell 입력으로 실행 | `.sh` 파일로 저장 후 실행 |
| user_data 첫 바이트가 LF | shebang 앞 빈 줄 | 첫 빈 줄 제거, UTF-8 BOM 없음 및 LF 확인 |
| Git CRLF 경고 | Windows 자동 줄바꿈 변환 | Terraform 디렉터리 `.gitattributes`에서 `*.sh text eol=lf` 적용 |
| EIP 연결 권한 오류 | EC2 내부 IAM Role로 네트워크 관리 명령 실행 시도 | 로컬 운영자 CLI에서 조회·관리, EC2 Role 권한 확대하지 않음 |

추가로 Terraform의 AMI 조회는 Canonical 소유자 ID로 제한한다. 자체 복원 AMI를 직접 조회·사용하려면 별도의 입력 로직 변경이 필요하다.

## 10. 초기 구축 및 검증 결과 요약 (2026-12-12)

| 영역 | 결과 |
|---|---|
| VPC / Subnet / Route / IGW | Terraform 구축 완료 |
| Application / Database Security Group | Terraform 구축 완료 |
| EC2 / EBS / Elastic IP | Terraform 구축 완료 |
| RDS / DB Subnet Group | Terraform 구축 완료 |
| EC2 IAM Role / Instance Profile / SSM | 구축 및 접속 확인 |
| Terraform Bootstrap | 관리 리소스 6개 |
| Terraform Production | 관리 리소스 35개 |
| Remote State | 두 PC 연결 및 State 조회 확인 |
| Terraform Plan | Bootstrap / Production 모두 No changes |
| EC2 cloud-init | 자동 설치 완료, 약 213.52초 |
| 기본 AMI | 로컬 보관·재업로드·복원 부팅·SSM 접속 확인 |
| PostgreSQL Backup Bucket | 버킷 보호 설정 및 업로드 권한 구성 |
| 운영 FastAPI 배포 | 미완료 |
| 운영 RDS 연결 및 데이터 적재 | 미완료 |
| RDS 논리 백업·복원 | 미완료 |
| 운영 모니터링·알림 | 미완료 |

## 11. 초기 구축 당시 후속 작업 계획 (이력)

최종 서비스 운영 및 AWS 정리 전에 다음 항목을 수행한다.

- [ ] 최신 FastAPI 애플리케이션을 EC2에 배포
- [ ] 운영 Compose에서 PostgreSQL 컨테이너를 제거하고 Private RDS로 전환
- [ ] 애플리케이션 전용 DB 계정 및 Secrets Manager 연동
- [ ] RDS TLS 인증서 및 hostname 검증
- [ ] 최종 용어·관계 데이터 RDS 적재 및 행 수 확인
- [ ] 로그인·신규 학습·복습·FSRS·음원·인증샷·이벤트 운영 검증
- [ ] 도메인·HTTPS 인증서·리버스 프록시 구성
- [ ] Prometheus Targets, Grafana Dashboard, Node Exporter, cAdvisor 검증
- [ ] CloudWatch EC2·RDS 지표 및 로그 확인
- [ ] PostgreSQL 논리 백업 업로드 및 별도 DB 복원 검증
- [ ] 최종 서비스 AMI 생성·로컬 보관·SHA-256 검증·복원 테스트
- [ ] AWS 삭제 전 Terraform State, DB 백업, AMI 및 포트폴리오 증거 자료 보존 확인

위 목록은 초기 구축 당시 계획이며 실제 최종 운영·정리 결과는 12절, 재배포 절차는 [배포·운영 절차](deployment-operations.md)를 참조한다.

## 12. 최종 운영 및 철거 기록 (2026-12-18 KST)

실제 운영은 EC2 t3.medium, 암호화 gp3 20GB, Private RDS db.t4g.micro PostgreSQL 16 계열 20GB, SSM 접속 구조에서 수행했다. FastAPI 0.7.1은 RDS TLS verify-full로 연결했다. 공개 도메인·HTTPS는 도입하지 않았다.

운영 검증 후 PostgreSQL 논리 백업과 최종 AMI를 로컬에 보존하고 각각 독립 DB 복원 및 EC2 복원 부팅을 검증했다. RDS 수동 스냅샷은 생성 확인 후 철거 과정에서 삭제했다.

| 철거 단계 | 결과 |
|---|---|
| Production Terraform | 35개 삭제, State 비어 있음 |
| Bootstrap State | S3에서 로컬로 이전, 6개 유지 확인 |
| State S3 객체 | 객체 버전 24개, 삭제 마커 17개 제거 |
| Bootstrap Terraform | 6개 삭제, State 비어 있음 |
| 설정 복구 | 임시 삭제 보호 및 Backend 변경 원상복구 |
| 잔존 리소스 | EC2, EBS, EBS Snapshot, AMI, EIP, RDS, RDS Snapshot, 자동 백업, S3, NAT, VPC Endpoint, 프로젝트 VPC, LB, Secrets Manager, CloudWatch Logs 모두 0개 |

잔존 검증은 서울 리전 및 계정 전체 S3 범위다. 다른 리전이나 지연 청구의 부재를 보장하지 않는다. 운영 인프라는 현재 존재하지 않으며 재배포 시 Bootstrap부터 다시 구축해야 한다.
