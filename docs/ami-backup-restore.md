# AMI 로컬 백업 및 복원 매뉴얼

## 목적과 범위

EC2 기본 서버 환경을 AMI로 보존하고, AWS S3를 경유해 로컬 PC에 내려받은 뒤 다시 업로드하여 AMI와 임시 EC2로 복원하는 절차를 설명한다. AMI Store and Restore의 .bin 파일은 AWS EC2 이미지 복원용 파일이며 일반 VM 디스크가 아니다. RDS 데이터, VPC·Subnet·Route Table, Security Group, IAM, Elastic IP, Terraform Remote State는 AMI에 포함되지 않으며 각각 별도로 보존해야 한다.

| 구분 | 목적 | 상태 |
|---|---|---|
| 기본 환경 AMI | Ubuntu 및 초기 서버 도구가 설치된 EC2 환경 보존 | 2026-12-10 백업·복원 검증 완료 |
| 최종 서비스 AMI | 최종 애플리케이션 배포 후 서버 상태 보존 | 2026-12-17~18 로컬 백업 및 복원 부팅 검증 완료 |

## 준비 및 보안

로컬 PowerShell에서 AWS CLI 인증 및 대상 계정을 확인한다. EC2 이미지 생성/등록 해제, EBS, S3, Store/Restore 및 필요한 KMS 권한이 필요하다. AMI에 비밀정보가 남지 않도록 이미지 생성 전에 GitHub Deploy Key를 GitHub에서 폐기하고 서버의 개인키·공개키를 제거한다. 운영 비밀번호, 토큰, 개인 키, .env, shell history, 로그 및 임시 자격 증명도 점검한다. 파일 삭제만으로 이미지 블록에 남은 과거 데이터까지 제거된다고 보장할 수 없으므로 노출 가능성이 있는 자격 증명은 이미지 생성 전에 폐기·회전한다. AMI 파일과 체크섬은 민감 자료로 취급하고 로컬 암호화 저장소에 보관한다.

## 1. 이미지 생성

아래 변수의 인스턴스 ID와 버킷 이름은 실제 대상에 맞게 지정한다. 버킷은 새 임시 버킷이며 기존 state/DB 백업 버킷을 사용하지 않는다.

```powershell
$region = "ap-northeast-2"
$instance = "i-REPLACE"
$bucket = "REPLACE-WITH-UNIQUE-EXPORT-BUCKET"
$dir = "D:\AWS-Backups\connected-it-learning"
$name = "connected-it-learning-base-v1"
aws sts get-caller-identity --no-cli-pager
$ami = aws ec2 create-image --instance-id $instance --name $name --region $region --query ImageId --output text --no-cli-pager
aws ec2 wait image-available --image-ids $ami --region $region
aws ec2 describe-images --image-ids $ami --region $region --output json --no-cli-pager
```

기본 재부팅 방식으로 이미지 일관성을 확보한다. 대기 명령은 진행률을 출력하지 않으며 타임아웃이 생성 취소를 의미하지 않는다. AMI ID 및 Snapshot ID를 기록한다.

## 2. S3 저장 및 다운로드

```powershell
aws s3api create-bucket --bucket $bucket --region $region --create-bucket-configuration LocationConstraint=$region
aws s3api put-public-access-block --bucket $bucket --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true" --region $region
aws s3api get-public-access-block --bucket $bucket --region $region
aws ec2 create-store-image-task --image-id $ami --bucket $bucket --region $region
aws ec2 describe-store-image-tasks --image-ids $ami --region $region --no-cli-pager
```

StoreTaskState가 Completed가 될 때까지 조회한다. 실패 시 StoreTaskFailureReason을 확인한다. 반환된 ObjectKey를 사용한다(일반적으로 AMI ID.bin).

```powershell
$key = "$ami.bin"
New-Item -ItemType Directory -Force -Path $dir
aws s3 cp "s3://$bucket/$key" "$dir/$name.bin" --region $region
$remoteSize = aws s3api head-object --bucket $bucket --key $key --region $region --query ContentLength --output text
[long]$remoteSize -eq (Get-Item "$dir/$name.bin").Length
(Get-FileHash "$dir/$name.bin" -Algorithm SHA256).Hash | Set-Content "$dir/$name.sha256"
(Get-FileHash "$dir/$name.bin" -Algorithm SHA256).Hash -eq (Get-Content "$dir/$name.sha256")
```

두 비교 결과는 True여야 한다. 로컬 체크섬은 이후 손상 확인용이며 원격 SHA-256과 비교한 것은 아니다.

## 3. 로컬 파일 복원

새 계정에서도 적절한 권한과 호환 리전/이미지 조건을 확인하고 위와 같은 비공개 임시 S3 버킷을 준비한다.

```powershell
aws s3 cp "$dir/$name.bin" "s3://$bucket/restore-test-base-v1.bin" --region $region
$restored = aws ec2 create-restore-image-task --bucket $bucket --object-key restore-test-base-v1.bin --name "$name-restore-test" --region $region --query ImageId --output text
aws ec2 wait image-available --image-ids $restored --region $region
aws ec2 describe-images --image-ids $restored --region $region --no-cli-pager
```

복원된 AMI는 새 ID를 가진다. Store/Restore 과정에서 원본 EBS 암호화가 유지되지 않을 수 있다. 실제 테스트에서도 복원 Snapshot은 비암호화 상태였으므로 EC2 생성 시 EBS 암호화를 명시한다.

## 4. 실제 부팅 검증

기존 운영 EC2와 구분되는 임시 인스턴스를 생성한다. 아래 subnet, SG, instance profile은 실제 테스트 환경에 맞게 지정한다. 공인 IP와 인터넷 경로, SSM 권한이 필요하다.

```powershell
$test = aws ec2 run-instances --image-id $restored --instance-type t3.micro --subnet-id subnet-REPLACE --security-group-ids sg-REPLACE --iam-instance-profile Name=connected-it-learning-ec2 --associate-public-ip-address --metadata-options "HttpTokens=required,HttpEndpoint=enabled" --credit-specification CpuCredits=standard --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}" --region $region --query "Instances[0].InstanceId" --output text
aws ec2 wait instance-status-ok --instance-ids $test --region $region
aws ssm start-session --target $test --region $region
```

EC2 내부에서 확인한다.

```bash
cat /etc/os-release
git --version
sudo docker --version
sudo docker compose version
aws --version
psql --version
sudo systemctl is-active docker
sudo systemctl is-enabled docker
```

로컬 PowerShell에서 EBS 암호화 및 볼륨 ID를 확인한다.

```powershell
aws ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$test" --region $region --query "Volumes[].{ID:VolumeId,Encrypted:Encrypted,Size:Size}"
```

## 5. 정리

로컬 파일 복원 및 부팅 검증이 끝난 후에만 임시 리소스를 정리한다. 아래 ID는 반드시 테스트 대상인지 확인한다. 운영 EC2/RDS/EIP와 state 및 DB 백업 버킷은 삭제하지 않는다.

```powershell
aws ec2 terminate-instances --instance-ids $test --region $region
aws ec2 wait instance-terminated --instance-ids $test --region $region
aws ec2 deregister-image --image-id $restored --region $region
aws ec2 deregister-image --image-id $ami --region $region
# 기록한 두 백업 Snapshot ID를 각각 지정
aws ec2 delete-snapshot --snapshot-id snap-REPLACE --region $region
aws s3 rb "s3://$bucket" --force --region $region
```

describe-volumes, describe-snapshots, list-buckets로 삭제를 확인한다. 버전 관리 버킷이나 Recycle Bin 규칙이 있는 환경에서는 잔존 버전/보존 리소스도 확인한다. 운영 EC2에는 새 읽기 전용 Deploy Key를 발급한다.

## 6. 2026-12-10 검증 기록

- 원본 EBS: gp3 20GB, 암호화 활성화.
- 로컬 파일: connected-it-learning-base-v1.bin, 2,000,384,507 bytes (약 1.86 GiB).
- 저장 위치: D:\AWS-Backups\connected-it-learning, SHA-256 파일 함께 보관.
- 파일 크기 비교 및 로컬 체크섬 검사 통과.
- 로컬 파일 재업로드, AMI 복원, t3.micro 부팅 및 SSM 접속 성공.
- Ubuntu 24.04.5 LTS, Git 2.43.0, Docker 29.10.1, Compose v5.8.1, AWS CLI 2.43.6, PostgreSQL Client 16.16 일치. Docker active/enabled.
- 복원 EC2 EBS 암호화 확인. 테스트 EC2, AMI 2개, Snapshot 2개, 임시 S3 삭제 및 조회 검증 완료.
- 동일 계정에서 기본 환경만 검증했다. 다른 계정 복원, 최종 앱 및 RDS 복구는 미검증.

## 7. 장기 복원 시 주의

현재 Terraform AMI 조회는 Canonical 소유 이미지로 제한되어 있으므로 복원한 자체 AMI를 사용하려면 별도 AMI 입력/조회 로직을 수정하고 plan을 검토해야 한다. 현재 코드를 그대로 두고 ubuntu_ami_id만 바꾸는 것으로는 충분하지 않다. 대안으로 기본 Ubuntu AMI와 bootstrap-ec2.sh를 사용한다. RDS 논리 백업, 소스 및 설정 템플릿은 별도 복원한다. 로컬 파일 자체에는 AWS 저장 비용이 없지만 업로드, 복원 및 실행 시 비용이 발생한다.

참고: [AWS AMI Store and Restore](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ami-store-restore.html), [Terraform 구축 절차](../infra/terraform/README.md).


## 8. 최종 서비스 AMI 생성 절차 (계획 체크리스트; 실측 결과는 10절)

기본 환경 AMI와 최종 서비스 AMI는 목적이 다르다. 최종 서비스 AMI는 최신 FastAPI 애플리케이션과 정적 리소스를 EC2에 배포하고, RDS 연결 및 핵심 서비스 검증을 마친 후 별도로 생성한다.

### 8.1 생성 전 확인

- [ ] 운영 EC2에 최종 애플리케이션 버전 배포
- [ ] 운영 Compose와 Private RDS 연결 검증
- [ ] 로그인·학습·복습·FSRS·음원·인증샷·이벤트 핵심 흐름 검증
- [ ] 운영 로그 및 설정에 비밀정보가 남지 않았는지 확인
- [ ] GitHub Deploy Key 개인키와 기타 자격 증명 폐기 또는 제거
- [ ] AMI 생성 시점과 Git commit SHA, Terraform commit SHA 기록
- [ ] 서비스 중단 또는 재부팅 영향 확인 후 AMI 생성

### 8.2 로컬 보관 및 복원

기본 AMI 절차의 2~5단계를 반복한다. 최종 서비스 AMI 파일에는 생성 시점, AMI ID, 연결 Snapshot ID, Git commit SHA를 함께 기록한다.

- [ ] Store Image Task 완료
- [ ] 로컬 다운로드 및 파일 크기 확인
- [ ] SHA-256 생성 및 별도 보관
- [ ] S3 재업로드 및 Restore Image Task 완료
- [ ] 복원 AMI로 임시 EC2 부팅
- [ ] SSM 접속 및 Docker 서비스 확인
- [ ] 애플리케이션 컨테이너와 정적 파일 확인
- [ ] 운영 RDS 연결 및 Health Check 확인
- [ ] 테스트 완료 후 임시 인스턴스·AMI·Snapshot·임시 S3 정리

AMI는 EC2 서버 환경만 보존한다. RDS 데이터는 별도 백업 절차를 수행한다.

## 9. AWS 삭제 전 데이터 및 포트폴리오 자료 보존

AWS 리소스를 삭제하기 전에 다음 자료를 로컬 암호화 저장소와 GitHub 등 적절한 보관 위치에 확보한다. DB 덤프, Terraform State 및 AMI에는 민감정보가 포함될 수 있으므로 공개 저장소에 올리지 않는다.

| 보존 대상 | 확보 방법 | 보존 확인 |
|---|---|---|
| 최종 서비스 AMI | S3 Store Image Task 후 로컬 다운로드 | 파일 크기 및 SHA-256 |
| AMI 복원 검증 | 로컬 파일 재업로드 후 Restore 및 임시 EC2 부팅 | SSM 접속·Docker·앱 확인 |
| RDS 최종 상태 | AWS RDS 최종 스냅샷 | Snapshot 상태 및 식별자 |
| RDS 논리 백업 | PostgreSQL `pg_dump -Fc` | 파일 크기·SHA-256·별도 DB 복원 |
| Terraform State | S3 Versioning 및 State 객체 백업 | Bootstrap·Production 두 Key 확인 |
| Terraform 코드 | GitHub 저장소 | 최종 커밋 SHA 및 Plan 결과 |
| Terraform 출력 | `terraform output` 및 AWS 리소스 목록 | 민감 출력 제외 후 기록 |
| 학습 데이터 원장 | 최종 Excel 원본 | 파일 크기·SHA-256 |
| 관계 데이터 | 최종 관계 판정 원장 및 검증 결과 | 최종 채택 11,112쌍 및 검증 보고서 |
| 음원 | MP3 1,543개 | 용어 1,049개·풀네임 494개·무결성 |
| 음원 Manifest | `audio_manifest.csv` | 경로·파일 대응 확인 |
| 시연 데이터 | 필요한 사용자·학습·해금 데이터 SQL Dump | 테스트 DB 복원 및 사용자별 집계 확인 |
| 인프라 증거 | Terraform Plan, State 리소스 목록, AWS CLI 출력 | 계정 ID·비밀정보 마스킹 |
| 시연·포트폴리오 | 화면 캡처, 아키텍처, 배포·검증 로그 | 파일명·날짜·설명 정리 |

### 9.1 RDS 논리 백업 예시

운영 DB 연결 정보는 명령행에 비밀번호로 직접 입력하지 않는다. Secrets Manager 또는 안전하게 주입한 환경변수를 사용한다.

```bash
pg_dump --format=custom --no-owner --no-acl \\
  --host "$DB_HOST" \\
  --username "$DB_USER" \\
  --dbname "$DB_NAME" \\
  --file connected-it-learning-final.dump

sha256sum connected-it-learning-final.dump \\
  > connected-it-learning-final.dump.sha256
```

백업 파일은 별도 테스트 PostgreSQL에 복원해 테이블 수, glossary 행 수, 관계 행 수, 사용자별 학습 기록 및 애플리케이션 readiness를 확인한다. 파일 생성만으로 백업 성공으로 처리하지 않는다.

### 9.2 Terraform State 보존

Bootstrap과 Production State Key가 모두 존재하는지 확인하고 필요한 버전과 최종 커밋 SHA를 기록한다. State에는 리소스 식별자 및 민감한 출력이 들어갈 수 있으므로 접근을 제한하고 공개 저장소에는 올리지 않는다. AWS 리소스를 삭제하기 전에 State와 코드 및 최종 Plan 기록을 먼저 보존한다.

### 9.3 삭제 순서 원칙

1. 포트폴리오·운영 기록 및 민감정보를 제외한 증거 자료 확보
2. RDS 논리 백업 및 최종 Snapshot 생성
3. 최종 서비스 AMI 생성·로컬 다운로드·복원 검증
4. Terraform State 및 코드·출력 기록 보존
5. 백업 파일 체크섬과 별도 복원 확인
6. 필요한 자료가 모두 확보된 뒤 승인된 순서로 운영 리소스 정리
7. State 버킷과 백업 버킷은 다른 자료가 보존되었는지 확인하기 전 삭제하지 않음

## 10. 최종 백업 및 복원 실측 기록 (2026-12-17~18 KST)

| 항목 | 결과 |
|---|---|
| PostgreSQL custom-format dump | 797,674 bytes, SHA-256 일치 |
| 독립 PostgreSQL 16 복원 | pg_restore 종료 코드 0, 8개 집계 일치 |
| RDS 최종 스냅샷 | 암호화 20GiB, available 확인 후 철거 시 삭제 |
| 최종 서비스 AMI 파일 | 4,740,438,191 bytes (약 4.42 GiB) |
| AMI SHA-256 | 생성 및 재검증 일치 |
| AMI 재업로드 및 Restore | 성공 |
| 복원 EC2 | t3.medium, 상태 검사 정상, SSM 접속 성공 |
| 복원 루트 EBS | gp3 20GiB, 암호화 재적용 확인 |
| 복원 서버 | Docker 29.10.2, Compose 5.8.1, 이미지 5개 및 정적 파일 확인 |
| Terraform State | Production 및 Bootstrap 로컬 백업 확보 |

복원 테스트 보안 그룹은 HTTPS 송신만 허용하여 운영 RDS 접근을 차단했다. 따라서 backend readiness는 확인하지 않았으며 독립 DB 복원과 AMI 부팅을 통합 서비스 복원 성공으로 해석하지 않는다. 복원 서버 Git HEAD는 bc88b84였지만 최종 UI 수정 CSS는 실제 파일에서 확인했다.

최종 AMI는 기존 백업 S3를 경유해 로컬 다운로드 후 별도 객체로 재업로드했다. 복원 이미지의 암호화 속성은 원본과 달라 EC2 생성 시 루트 EBS 암호화를 명시했다. 임시 복원 리소스, 원본 AMI 및 스냅샷, 백업 버킷, 상태 저장 버킷을 철거했다.

로컬 보존 파일에는 AMI, dump, 각각의 SHA-256, 두 Terraform State 및 관계 적재 SQL이 포함된다. AMI에는 운영 환경변수 파일이 존재하므로 민감 자료로 취급한다. 저장소 암호화 및 자격 증명 폐기 여부는 확인되지 않았다. 공개 저장소에 업로드하지 않고 접근 제한 및 필요한 자격 증명 회전을 수행해야 한다.
