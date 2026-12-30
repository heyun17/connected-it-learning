# 프로젝트 운영 및 검증 증빙

2026년 12월 AWS 배포·백업·복원, 학습 로직 및 발음 음원 검수 기록이다. 현재 AWS 운영은 종료되었다. 핵심 학습 원장과 관계 데이터는 공개하지 않는다.

## AWS 인프라 및 백업

- [01-docker-service-health.jpg](../portfolio/evidence/aws/01-docker-service-health.jpg)
- [02-ec2-instance.jpg](../portfolio/evidence/aws/02-ec2-instance.jpg)
- [03-rds-instance.jpg](../portfolio/evidence/aws/03-rds-instance.jpg)
- [04-vpc-resource-map.jpg](../portfolio/evidence/aws/04-vpc-resource-map.jpg)
- [05-terraform-validation.jpg](../portfolio/evidence/aws/05-terraform-validation.jpg)
- [06-aws-cost.jpg](../portfolio/evidence/aws/06-aws-cost.jpg)
- [07-final-ami.jpg](../portfolio/evidence/aws/07-final-ami.jpg)
- [08-final-ami-local-backup.jpg](../portfolio/evidence/aws/08-final-ami-local-backup.jpg)
- [09-final-ami-restore-boot.jpg](../portfolio/evidence/aws/09-final-ami-restore-boot.jpg)
- [ec2.json](../portfolio/evidence/aws/ec2.json)
- [rds.json](../portfolio/evidence/aws/rds.json)
- [routes.json](../portfolio/evidence/aws/routes.json)
- [s3-buckets.json](../portfolio/evidence/aws/s3-buckets.json)
- [security-groups.json](../portfolio/evidence/aws/security-groups.json)
- [ssm.json](../portfolio/evidence/aws/ssm.json)
- [subnets.json](../portfolio/evidence/aws/subnets.json)
- [vpc.json](../portfolio/evidence/aws/vpc.json)

## 데이터베이스

- [01-rds-data-verification.jpg](../portfolio/evidence/database/01-rds-data-verification.jpg)
- [02-rds-relation-import.jpg](../portfolio/evidence/database/02-rds-relation-import.jpg)
- [03-postgresql-backup-restore.jpg](../portfolio/evidence/database/03-postgresql-backup-restore.jpg)
- [04-rds-final-snapshot.jpg](../portfolio/evidence/database/04-rds-final-snapshot.jpg)

## 모니터링

- [01-grafana-idle.jpg](../portfolio/evidence/monitoring/01-grafana-idle.jpg)
- [02-prometheus-targets.jpg](../portfolio/evidence/monitoring/02-prometheus-targets.jpg)
- [03-grafana-active.jpg](../portfolio/evidence/monitoring/03-grafana-active.jpg)
- [04-cloudwatch-ec2-cpu-status.jpg](../portfolio/evidence/monitoring/04-cloudwatch-ec2-cpu-status.jpg)
- [05-cloudwatch-ec2-network.jpg](../portfolio/evidence/monitoring/05-cloudwatch-ec2-network.jpg)
- [06-cloudwatch-rds-cpu-connections.jpg](../portfolio/evidence/monitoring/06-cloudwatch-rds-cpu-connections.jpg)
- [07-cloudwatch-rds-memory-storage.jpg](../portfolio/evidence/monitoring/07-cloudwatch-rds-memory-storage.jpg)

## 학습 로직 검증

- [01-fsrs-data-integrity.jpg](../portfolio/evidence/validation/01-fsrs-data-integrity.jpg)
- [02-learning-order-essential.jpg](../portfolio/evidence/validation/02-learning-order-essential.jpg)
- [03-learning-order-all.jpg](../portfolio/evidence/validation/03-learning-order-all.jpg)

## 발음 음원 청취 검수 및 도구

- [수정필요.csv](../portfolio/evidence/validation/수정필요.csv) — 읽기 보정 대상 청취 판정표(당시 기록: 410개, 정상 355개, 수정 필요 55개; 전수 음원 검수 아님)
- [배치 생성 및 실시간 검수 도구](../tools/kokoro/README.md)
- [발음 음원 제작 및 품질 검증](audio-production.md)

## 기술 검증 상세 문서

- [임베딩 모델 비교](embedding-benchmark.md)
- [학습 순서 및 FSRS 데이터 검증](learning-validation.md)

## 검증 범위 및 한계

- PostgreSQL 독립 복원: 8개 집계 일치. AMI 독립 복원: SHA-256 및 부팅 확인. 통합 서비스 복원은 미실시.
- 필수 범위 인접 강관계 비율 44.44% → 95.96%, 전체 범위 47.47% → 96.97%. 실제 학습 효과가 아닌 구조적 지표.
- Terraform 운영 35개 및 Bootstrap 6개 철거. CLI 조회 15항목 모두 0개. 철거 스크린샷은 미수집.
- 네트워크 JSON 4개는 프로젝트 외 VPC 리소스를 제외한 사본이다. AWS CLI JSON은 공개용으로 계정·리소스 식별정보를 마스킹했으며, 구성·상태·검증 수치는 유지했다. AWS 및 학습 로직 화면 증빙은 원본이며 별도 마스킹하지 않았다. 음원 판정표는 원본 CSV를 별도 공개했다.
- 공개 HTTPS 미구축. 학습 직후 통계 화면 이동 문제는 후속 과제.
