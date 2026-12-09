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
