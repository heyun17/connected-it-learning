# AWS 인프라 구축 및 검증 기록

기준일: 2026-12-10. 인프라 구현 커밋: [94157b4](https://github.com/heyun17/connected-it-learning/commit/94157b4). 이 문서는 실제 인프라 및 초기화 검증 기록이며 앱 배포 완료 보고서가 아니다.

## 1. 아키텍처

```mermaid
flowchart TD
  U[사용자] --> DNS[DNS - 예정]
  DNS --> EIP[Elastic IP]
  EIP --> EC2[Public subnet EC2 - HTTPS 443]
  EC2 --> RDS[Private subnet RDS PostgreSQL - TCP 5432]
  EC2 --> S3[Private S3 논리 백업 - 예정]
  OP[운영자] --> SSM[SSM Session Manager]
  SSM --> EC2
  TF[Terraform CLI] --> STATE[별도 S3 Remote State]
  TF --> AWS[AWS 인프라 API]
```

| 항목 | 구성 |
|---|---|
| 리전 | ap-northeast-2 |
| VPC | 10.24.0.0/16 |
| Public subnet | 10.24.0.0/24 (2a), 10.24.1.0/24 (2c) |
| Private subnet | 10.24.10.0/24 (2a), 10.24.11.0/24 (2c) |
| EC2 | t3.medium, Ubuntu 24.04 LTS amd64, CPU credits Standard |
| EBS | gp3 20GB, 암호화, 종료 시 삭제 |
| RDS | PostgreSQL 16, db.t4g.micro, Single-AZ 2a, gp3 20GB |
| RDS 보호 | 비공개, 암호화, 삭제 보호, 자동 백업 7일, 최종 스냅샷 |
| S3 | State와 논리 백업 버킷 분리, 공개 접근 차단, 버전 관리, SSE-S3 |
| 관리자 접속 | SSM, SSH 인바운드 미개방 |
| 외부 서비스 | HTTPS 443만 인바운드 허용 |
| DB 접근 | EC2 SG에서 RDS SG의 TCP 5432만 허용 |

초기 소규모 서비스에 맞춰 ALB, NAT Gateway, Auto Scaling, Multi-AZ는 도입하지 않았다. 고정 DNS 대상 확보를 위해 EIP를 사용한다. 단일 EC2와 Single-AZ RDS는 고가용성 구성이 아니다. S3는 실제 저장량, EBS/RDS는 할당 용량과 서비스 조건에 따라 과금된다. EC2 중지 시에도 EIP/EBS/RDS 등 비용이 남을 수 있다.

## 2. Terraform 및 보안

- Bootstrap 루트에서 State 전용 버킷을 생성하고 bootstrap state를 원격 이전했다. 운영 루트는 별도 state key를 사용한다.
- S3 네이티브 locking을 사용한다. State, Plan, 실제 tfvars 및 backend.hcl은 Git에 포함하지 않는다.
- EC2에는 SSM 및 지정된 S3 백업 경로 권한을 가진 IAM Role을 연결한다. AWS CLI Access Key를 EC2에 등록하지 않는다.
- IMDSv2 필수, RDS 관리자 비밀번호는 Secrets Manager 관리. 앱 전용 DB 계정 및 TLS 검증은 배포 단계에서 구성한다.
- 비공개 GitHub 저장소에는 읽기 전용 ED25519 Deploy Key를 사용한다. EC2 아웃바운드 TCP 443을 이용해 ssh.github.com:443으로 연결한다. 개인키는 Git 및 AMI에 포함하지 않는다.

실행 절차는 [Terraform README](../infra/terraform/README.md)를 참조한다.

## 3. 실제 구축 결과

| 검증 | 결과 |
|---|---|
| Bootstrap | 6개 관리 리소스 생성 및 remote state 이전 |
| 운영 plan/apply | 35개 생성, 변경/삭제 0 |
| 운영 state list | 37개 (관리 리소스 35 + data source 2) |
| RDS 생성 | 약 7분 40초 |
| 최종 plan | No changes |
| EC2 | running, System/Instance/EBS 모두 ok |
| RDS | available, PostgreSQL 16.13, 비공개/암호화/삭제 보호 확인 |
| SSM | Online, 실제 접속 성공 |
| IAM | EC2 assumed-role로 STS 인증 성공 |
| GitHub | Deploy Key 인증 성공, 실제 앱 clone은 보류 |

## 4. 서버 초기화 자동화

bootstrap-ec2.sh를 Terraform user_data에 연결했다. Ubuntu 24.04 amd64에서 Git, Docker Engine, Compose Plugin, AWS CLI v2, PostgreSQL Client 16 및 기본 도구를 설치한다. Docker 서비스를 활성화하고 설치 결과를 확인한다. 인터넷 연결은 최대 60회 재시도한다. 세부 패키지 버전은 고정하지 않았다.

| 검증 항목 | 실제 결과 |
|---|---|
| 기본 Ubuntu에서 자동 설치 | 성공, cloud-init 부팅 후 약 213.52초에 종료 |
| EIP 지연 연결 | 공인 IP 없이 생성 후 별도 EIP 연결, 네트워크 대기 2회 후 성공 |
| Cloud-init | done, errors 및 recoverable_errors 없음 |
| Git | 2.43.0 |
| Docker | 29.10.1 |
| Compose | v5.8.1 |
| AWS CLI | 2.43.6 |
| PostgreSQL Client | 16.16 |
| Docker 서비스 | active / enabled |

테스트는 AWS CLI로 별도 t3.micro를 생성해 수행했다. 전체 Terraform 인프라 destroy/recreate 검증과는 구분한다. 테스트 EC2, EBS 및 EIP 삭제를 확인했다.

## 5. 트러블슈팅

| 증상 | 원인/분석 | 해결 및 검증 |
|---|---|---|
| PowerShell terraform init 인자 오류 | backend-config 인자 전달 문제 | 전체 인자를 따옴표로 감싸 정상 init |
| 최초 apply 후 EC2 및 EIP association 교체 계획 | EIP 연결 후 associate_public_ip_address가 true로 읽혀 false 설정과 불일치 | 해당 속성 ignore_changes 적용, No changes 확인 |
| SSM 붙여넣기/Backspace 깨짐 | 터미널 입력 처리 문제 | Bash 전환 및 명령어 단위 실행 |
| Docker NO_PUBKEY | GPG 키 다운로드 명령이 깨져 키 파일 미생성 | 공식 키 재다운로드, apt update 및 설치 성공 |
| GitHub HTTPS clone 인증 요구 | 비공개 저장소 | 읽기 전용 Deploy Key, SSH over 443, 공식 host fingerprint 확인 |
| GitHub 공개키 형식 오류 | Base64 부분만 입력 | ssh-ed25519부터 comment까지 공개키 한 줄 전체 등록 |
| PowerShell에서 Bash ParserError | 스크립트를 파일 대신 터미널에 입력 | .sh 파일로 저장 |
| user_data 파일 첫 바이트 0A | shebang 앞 빈 줄 | 첫 빈 줄 제거, UTF-8 BOM 없음 및 LF 확인 |
| Git CRLF 경고 | Windows 자동 줄바꿈 변환 | Terraform 디렉터리 .gitattributes로 *.sh text eol=lf 적용 |
| EIP 연결 권한 오류 | EC2 내부 IAM Role로 관리 명령 실행 | 로컬 운영자 CLI에서 조회/관리, EC2 Role 권한 확대하지 않음 |

user_data도 ignore_changes에 포함해 기존 서버 재시작을 방지했다. 이는 기존 인스턴스에 스크립트 변경이 자동 적용되지 않는다는 의미다. AMI 조회가 Canonical 소유자로 제한되어 자체 복원 AMI를 사용하려면 별도 입력 로직 변경이 필요하다.

## 6. 백업 및 복원

기본 운영 환경을 AMI로 생성하고 S3 Store Image Task를 통해 로컬에 약 1.86 GiB의 .bin 파일로 보관했다. 재업로드, AMI 복원, 실제 EC2 부팅, SSM 및 소프트웨어 버전 확인, EBS 암호화 재적용까지 검증했다. 임시 AWS 리소스는 삭제했다. 상세 절차는 [AMI 백업·복원 매뉴얼](ami-backup-restore.md)을 참조한다.

## 7. 미완료 범위

- 프론트엔드 개발 완료 후 최신 앱 배포 및 RDS 연결.
- 실제 용어/관계 데이터 적재 및 학습 기능 검증.
- DNS, HTTPS 인증서 및 리버스 프록시 구성.
- S3 논리 백업 권한 실사용, RDS 복구, 모니터링 및 알림 검증.
- 최종 운영 환경 백업 및 다른 AWS 계정에서의 복원 검증.

운영 절차: [Deployment and Operations](deployment-operations.md). 기존 운영 문서의 계획 항목은 실제 앱 배포 검증 결과와 구분한다.
