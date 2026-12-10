# AMI 로컬 백업 및 복원 매뉴얼

## 목적과 범위

EC2 기본 운영 환경을 AWS AMI Store and Restore 기능으로 S3에 저장하고 로컬 PC에 보관한다. 실습 종료 후 AWS 저장본을 삭제해 장기 저장 비용을 없애고 필요할 때 복원한다. .bin은 AWS 전용 복원 파일이며 일반 VM 디스크가 아니다. RDS 데이터, VPC, IAM, EIP 및 Terraform state는 별도 관리한다.

## 준비 및 보안

로컬 PowerShell에서 AWS CLI 인증 및 대상 계정을 확인한다. EC2 이미지 생성/등록 해제, EBS, S3, Store/Restore 및 필요한 KMS 권한이 필요하다. 운영 서버의 Deploy Key는 GitHub에서 폐기하고 서버의 개인키와 공개키를 제거한 후 이미지화한다. 운영 비밀번호, 환경변수, 토큰 및 기타 자격 증명도 이미지에 포함하지 않는다. 삭제된 파일의 잔존 가능성이 있으므로 자격 증명 폐기가 중요하다. 이미지 자체는 민감 자료로 취급하고 로컬 암호화 저장소와 별도 백업에 보관한다.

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
