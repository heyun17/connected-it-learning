# Troubleshooting

## 1. 확인 순서

AWS EC2/RDS → SSM → Docker → /health → DB 연결 → 로그 → 브라우저 → CloudWatch → Prometheus/Grafana 순서로 실패 계층을 분리한다. AWS 절차는 RDS 운영 전환 이후 적용한다.

## 2. Terraform 및 Remote State 오류

init: Terraform/Provider 버전, 다운로드, S3 bucket/key/region, IAM 및 backend 설정 확인. validate: HCL, 변수, 참조, provider 호환성 확인. plan/apply: AWS 인증, 권한, quota, AZ 및 DB Subnet Group 확인.

```bash
aws sts get-caller-identity
terraform init
terraform fmt -check -recursive
terraform validate
terraform state list
terraform plan
```

다른 PC에서 전체 신규 생성이 표시되면 계정, backend 및 key 일치 여부를 확인하고 apply하지 않는다. 일부 생성 실패 시 state와 실제 리소스를 대조한다. 활성 lock은 강제 해제하지 않는다. State 손상은 현재 파일 보존 후 S3 Versioning에서 이전 버전을 검토하고 plan으로 확인한다. State 복구와 실제 리소스 복구는 별개다. 예상하지 않은 RDS/EBS/S3 삭제·교체 시 적용하지 않는다. destroy나 state 삭제로 문제를 해결하지 않는다.

## 3. SSM 접속 실패

EC2 상태, SSM Agent, Instance Profile, AmazonSSMManagedInstanceCore, 관리자 IAM, 리전, 인스턴스 ID, 아웃바운드 HTTPS, Public Route Table 및 IGW 확인. SSH 22를 개방하지 않는다.

## 4. Docker 및 Backend 오류

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml config >/dev/null
docker compose --env-file .env.production -f docker-compose.prod.yml ps
docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=200 backend
curl -i http://127.0.0.1:8000/health
```

환경변수, daemon, 이미지 다운로드, bind mount 권한, 포트 충돌 확인. HTTP 503이면 DB 연결을 확인한다. 로컬 DB 컨테이너와 운영 RDS를 구분한다.

## 5. RDS 연결 및 인증 오류

```bash
getent hosts "$RDS_ENDPOINT"
nc -vz "$RDS_ENDPOINT" 5432
```

RDS Available, endpoint, VPC DNS, SG 5432 EC2 참조, outbound, NACL, DB명, 계정, URL 인코딩, TLS CA 검증 확인. TCP 연결과 인증은 별개다. Public Access를 활성화하거나 비밀번호를 노출하지 않는다.

## 6. 데이터 누락

로컬은 기존 Docker Volume 확인. 운영은 RDS endpoint/DB명, 복구 후 endpoint 변경, 테이블 및 행 수 확인. EC2 재생성은 RDS 삭제를 의미하지 않는다.

## 7. 백업 및 S3 오류

RDS 백업 보관 기간, 스냅샷, 이벤트 확인. 논리 백업은 pg_dump 결과, 파일 크기, checksum, 디스크 확인. S3는 bucket/region, IAM Role, Bucket Policy, CLI 및 네트워크 확인. aws sts get-caller-identity로 인증 확인. 기존 OCI 스크립트는 전환 후 사용한다.

## 8. 복구 실패

스냅샷/시점 복구와 논리 복구를 구분한다. 별도 테스트 DB에서 endpoint, Available, SG, 인증, checksum, 버전 및 권한 확인. /health, 행 수, 학습 상태 및 Review Log 검증.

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

## 12. CloudWatch 및 자체 모니터링 오류

CloudWatch 리전, 리소스 ID, 시간 범위, namespace/dimension, 인스턴스 상태 및 알림 설정 확인. EC2 메모리/파일시스템은 Node Exporter로 확인한다. Prometheus 컨테이너, prometheus.yml, 서비스명/포트, 내부 네트워크, /metrics, exporter 상태 및 Targets UP/DOWN 확인. Grafana는 SSM 접속, CLI/plugin, 로컬 포트 충돌, localhost bind, datasource, 시간 범위, PromQL 및 provisioning 확인. 관리 포트를 인터넷에 공개하지 않는다.

## 13. 외부 접속 및 자원 부족

내부 /health 정상 여부부터 확인하고 DNS, Public IPv4, IGW/route, SG, 방화벽, 프록시 및 인증서를 확인한다. 내부 실패는 backend/RDS로 분리한다.

```bash
free -h
df -h
docker stats --no-stream
docker system df
```

Prometheus 시계열, 이미지, 로그, EBS 및 컨테이너 메모리 확인. 데이터 삭제 전 백업과 Volume 역할을 확인한다.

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

## 16. AWS CLI 및 Windows 개발 환경 오류

### AWS CLI 설치 후 aws 명령을 찾지 못할 때

Windows 사용자 설치 방식으로 AWS CLI v2를 설치했지만 현재 PowerShell 세션의 PATH에 설치 디렉터리가 포함되지 않으면 aws가 cmdlet 또는 실행 파일로 인식되지 않을 수 있다.

설치 여부와 실제 실행 파일 위치를 먼저 확인한다.

    winget list --id Amazon.AWSCLI
    where.exe aws
    Get-ChildItem "$env:LOCALAPPDATA\Programs\Amazon\AWSCLIV2\aws.exe"

이 프로젝트 데스크톱에서는 실행 파일이 다음 경로에 설치된 것을 확인했다.

    C:\Users\heyun\AppData\Local\Programs\Amazon\AWSCLIV2\aws.exe

설치가 확인되면 해당 디렉터리를 사용자 PATH에 추가하고 새 PowerShell을 열어 다음을 확인한다.

    aws --version
    aws sts get-caller-identity
    aws configure get region

AWS CLI가 Region을 묻는 것은 계정에 Region이 없다는 뜻이 아니라 CLI 기본 Region 설정이 아직 없다는 뜻이다. 이 프로젝트의 리전은 ap-northeast-2다.

    aws configure set region ap-northeast-2
    aws configure get region

AWS CLI 로그인 후에는 aws sts get-caller-identity로 실제 계정과 IAM 주체를 확인한다. 프로젝트에서 확인한 계정 ID는 Terraform 변수와 일치해야 한다.

### Terraform 명령을 찾지 못할 때

Terraform이 다른 개발 도구 디렉터리에 설치되어 있어도 해당 경로가 PATH에 없으면 저장소 디렉터리에서 명령을 찾지 못할 수 있다.

    where.exe terraform
    terraform version

실행 파일이 설치된 위치를 확인하고 PATH를 설정한 뒤 새 PowerShell에서 버전을 확인한다. 이 프로젝트 데스크톱에서 확인한 Terraform CLI 버전은 1.17.3이다.

### PowerShell에서 Terraform backend 인자 전달

Backend 설정 파일을 지정할 때는 전체 인자를 따옴표로 묶는다.

    terraform init "-backend-config=backend.hcl"

Backend 초기화 후에는 terraform state list로 의도한 State가 연결됐는지 확인한다. 잘못된 계정·버킷·Key에 연결된 상태로 Plan 또는 Apply하지 않는다.

### Terraform Plan에서 기존 EC2 교체가 표시될 때

Canonical Ubuntu AMI 조회가 최신 이미지를 선택하면 기존 EC2의 AMI ID와 달라져 교체 계획이 발생할 수 있다. 이 프로젝트에서는 기존 운영 인스턴스가 사용하던 AMI ID를 비공개 terraform.tfvars의 ubuntu_ami_id로 고정한 뒤 Plan을 다시 실행해 No changes를 확인했다.

    terraform plan
    terraform state list
    terraform output

예상하지 않은 EC2·RDS·EBS 교체 또는 삭제가 표시되면 Apply하지 않는다. ignore_changes는 설정 변경을 무시하도록 만든 속성이므로, 해당 속성을 추가했다고 실제 리소스 상태가 자동으로 수정되는 것은 아니다.

## 17. EC2 초기화 및 셸 스크립트 오류

### Docker 저장소 GPG 오류

Docker 패키지 저장소를 등록하는 과정에서 GPG 공개키 다운로드가 실패하면 NO_PUBKEY 또는 서명 검증 오류가 발생할 수 있다. 키 파일이 실제 생성됐는지, 저장소 설정의 signed-by 경로와 일치하는지 확인한 뒤 공식 Docker 저장소 키를 다시 등록한다.

    ls -l /etc/apt/keyrings/docker.asc
    sudo apt update

서명 검증 오류를 우회하거나 패키지 서명 확인을 비활성화하지 않는다.

### EIP 연결 지연으로 user_data 설치가 실패할 때

EC2 최초 부팅 시점에 Elastic IP 연결과 외부 네트워크 준비가 완료되지 않으면 패키지 저장소에 연결하지 못할 수 있다. bootstrap-ec2.sh에는 외부 HTTPS 연결을 재시도하는 대기 로직을 둔다. 재시도 횟수와 제한 시간을 확인하고, 인스턴스 상태·EIP association·Public Route Table·Internet Gateway를 함께 점검한다.

### user_data 스크립트가 실행되지 않을 때

다음 항목을 확인한다.

    head -n 1 /var/lib/cloud/instance/scripts/part-001
    sudo cloud-init status --wait --long
    sudo tail -n 100 /var/log/cloud-init-output.log

- 첫 줄이 올바른 shebang인지 확인한다.
- shebang 앞에 빈 줄이나 UTF-8 BOM이 없는지 확인한다.
- Linux 스크립트 줄바꿈은 LF를 사용한다.
- 파일이 실행 가능한지 확인한다.
- cloud-init 로그에서 최초 실패 명령을 찾는다.

Windows에서 편집한 .sh 파일은 CRLF로 저장될 수 있다. 저장소의 .gitattributes에서 셸 스크립트의 LF 줄바꿈을 지정하고, 배포 파일의 첫 바이트 및 줄바꿈을 확인한다.

### Bash 스크립트를 PowerShell에 직접 입력했을 때

Bash 문법을 PowerShell 프롬프트에 붙여넣으면 PowerShell ParserError가 발생할 수 있다. Bash 명령은 EC2의 Bash 셸에서 실행하거나 .sh 파일로 저장해 실행한다. PowerShell에서는 AWS CLI 및 Windows 경로 확인 명령을 사용한다.

### EIP 관리 권한 오류

EC2 Instance Profile의 IAM Role은 애플리케이션 실행과 SSM·백업 등 필요한 권한만 가진다. EIP 할당·연결 등 인프라 관리 권한을 추가로 부여하지 않는다. 네트워크 리소스 변경은 권한이 있는 관리자 AWS CLI 또는 Terraform 실행 환경에서 수행한다.

### cloud-init 초기화 시간 해석

이 프로젝트의 초기화 테스트에서 도구 설치 완료까지 약 213.52초가 걸렸다. 이는 EC2 부팅 후 cloud-init/user_data 스크립트의 완료 시간이며 Terraform Apply 시간이나 AMI 생성 시간이 아니다.

## 18. 로컬 시연 및 학습 데이터 문제

### 대문 대신 홈 화면이 열릴 때

브라우저에서 /에 접속했는데 대문이 아니라 홈 화면이 표시되면 Page Router의 기본 경로와 세션 분기 로직을 확인한다. 대문은 /, 로그인 후 학습 범위가 설정되지 않은 사용자는 /scope, 범위 설정이 끝난 사용자는 /home으로 이동하는 흐름이어야 한다.

### 최초 로그인에서 학습 범위 선택이 생략되거나 반복될 때

사용자 세션과 DB의 learning_scope 값을 확인한다. 범위가 아직 설정되지 않은 신규 사용자는 범위 선택 화면을 거쳐야 하며, 선택 결과가 저장된 뒤 홈으로 이동해야 한다. 화면에서만 선택 상태를 바꾸고 서버 저장을 누락하지 않는다.

### 시연 계정 학습 이력을 초기화하거나 재구성할 때

사용자 전체 삭제나 학습 이력 변경 전 PostgreSQL 백업을 만든다. 삭제 범위를 확인하고 트랜잭션으로 실행한 뒤 사용자 수와 학습 기록 수를 다시 조회한다. 시연 계정의 가상 학습 이력은 실제 학습 성과와 구분한다.

### 신규 학습 카드가 오늘 학습한 것으로 표시될 때

user_term_progress.last_reviewed_at, due_at, review_logs.reviewed_at 및 오늘의 학습일 경계를 함께 확인한다. 시연 데이터의 날짜를 조정할 때는 Review Log와 Progress의 시간이 서로 일치해야 한다. 오늘 신규 학습이 남아 있어야 하는 시연에서는 과거 학습 이력을 오늘 날짜로 기록하지 않는다.

### 연속 학습일이 잘못 표시될 때

연속 학습일은 날짜별 학습 완료 기록과 서버의 Asia/Seoul 학습일 계산을 확인한다. daily_complete:YYYY-MM-DD 해금 키만 임의로 추가하면 실제 Review Log와 표시 값이 달라질 수 있으므로, 시연 데이터의 날짜별 이력과 해금 키를 함께 검증한다.

### 이벤트 오너먼트 수량이 화면과 맞지 않을 때

DB의 user_unlocks에 저장된 이벤트 해금 키와 화면에서 집계하는 오너먼트 목록을 비교한다. 장착 슬롯 수와 획득한 오너먼트 수는 서로 다른 값이다. 서버 응답과 프론트엔드 집계 기준을 확인하고, 시연용으로 주입한 해금 데이터는 실제 이벤트 획득 이력으로 표시하지 않는다.

### 앱 재시작 후 데모 데이터가 다시 생성될 때

앱 시작 과정에서 데모 Seed가 자동 실행되는지 확인한다. 이 프로젝트는 실제 사용자 데이터가 예기치 않게 생성·변경되지 않도록 앱 시작 시 데모 데이터를 자동 적재하지 않는 방향으로 수정했다. 초기 콘텐츠 원장은 별도의 동기화 명령으로 관리한다.

### Docker 컨테이너 또는 데이터가 사라진 것처럼 보일 때

    docker compose ps -a
    docker compose logs --tail=200 backend
    docker compose logs --tail=200 database
    docker volume ls
    docker images

컨테이너가 Exited 상태인지, Compose 프로젝트명이 달라 다른 Volume을 참조하는지 확인한다. Volume은 컨테이너와 별도로 남을 수 있으므로 docker compose down -v 또는 docker volume prune을 실행하기 전에 대상 DB 백업과 Volume 소유 프로젝트를 확인한다.

기존 AI 작업 환경 파일 가시성 및 관계쌍 복구 사건은 [동일한 절대 경로, 서로 다른 파일](troubleshooting/ai-workspace-persistence.md)에 상세히 기록되어 있다. 이 사건은 GPT 장애 및 모델 전환 과정에서 작업 파일 접근 상태가 달라진 동일한 장애·복구 사례이며 별도 사건으로 중복 기록하지 않는다.
