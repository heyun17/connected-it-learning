# 개발 계획

## 현재 진행 상태 · 2026-12-11

10월 31일 마감을 목표로 진행했으나 SQLD 시험 준비로 일정이 밀리면서 마지막 주의 데이터 통합, 배포, 마감 작업을 이월했다. 현재 단기 목표는 **12월 11일 금요일 오전까지 실제 데이터로 학습을 시연할 수 있는 배포 환경을 확보**하는 것이다.

| 기간 | 진행 내용 |
| --- | --- |
| 11월 ~ 12/7 | SQLD 시험 준비와 학습 데이터 정비를 병행 |
| 12/8 | v239 원장 로컬 적재, 임베딩 모델 비교, 관계 후보 생성 및 의미 판정 진행 |
| 12/9 | 기존 판정 13,584쌍 복구, 나머지 79쌍 판정 및 전체 그래프 검증 |
| 12/9 | 제외 2,586쌍 재검토 후 35쌍 복원 결정, AWS 서울 EC2 + Private RDS + 자체 모니터링 및 Terraform/S3 Remote Backend 결정 |

### 실제 학습 데이터

- [x] v239 원장에 영구 `term_id` 부여. 전체 1,049개, 필수 605개
- [x] Excel → 로컬 PostgreSQL 동기화 및 분류·태그 적재 검증
- [x] 애플리케이션 시작 시 자동 데모 시드 적재 제거
- [x] 실제 데이터 변경 시 증분 동기화 검증
- [x] 실제 데이터 기준 로그인 및 기본 학습 동작 확인

### 관계 데이터

- [x] v239 기준 Gemini Embedding 2, OpenAI `text-embedding-3-large`, `multilingual-e5-large`를 같은 BM25·RRF·Top-K 조건에서 비교하고 Gemini Embedding 2 선정
- [x] Hybrid Retrieval 후보 13,663쌍 생성 및 전체 1차 판정 완료
- [x] 채택 11,077쌍·제외 2,586쌍인 1차 판정 파일 검증
- [x] 기존 제외 2,586쌍 전수 재검토 및 35쌍 복원 결정
- [x] 복원 포함 조합 11,112쌍의 그래프 검증. 오류·경고 각 0건
- [x] 부트캠프 PostgreSQL 관계 11,112행 적재 확인.
- [ ] 최종 판정 파일의 복원 35쌍 및 강도별 구성과 DB 일치 여부 확인.

### 운영 인프라 설계

- [x] AWS 서울(ap-northeast-2), VPC 1개, 2 AZ, Public Subnet 2개 및 Private Subnet 2개. EC2 t3.medium (Ubuntu, EBS gp3 20GB) 1대와 Private RDS PostgreSQL db.t4g.micro (gp3 20GB, Single-AZ, Public Access Disabled)를 초기 동일 AZ에 배치한다. 두 Private Subnet은 DB Subnet Group에 포함한다. ALB, Auto Scaling, Multi-AZ, NAT Gateway는 도입하지 않는다. SSM Session Manager 및 IAM Role을 사용하고 SSH 22는 개방하지 않는다. RDS 5432는 EC2 Security Group에서만 허용한다. HTTPS 웹 포트만 외부 공개하고 Grafana는 SSM Port Forwarding으로 접근한다. CloudWatch와 Prometheus, Grafana, Node Exporter, cAdvisor를 병행한다. RDS 자동 백업 및 S3 논리 백업을 계획한다.
- [x] 최초 Terraform 구축 및 S3 Remote Backend 결정

## 12월 11일 오전까지 확인할 항목

- [ ] 적재된 관계 11,112쌍을 최종 판정 파일과 대조하고 필수 / 전체 범위에서 강한 관계 기반 신규 카드 선택을 확인한다.
- [ ] 실제 데이터로 로그인 → 신규 학습 → 평가 저장 → FSRS 복습 흐름을 검증한다.
- [x] Bootstrap Terraform으로 State 전용 S3 버킷 생성, Versioning, SSE-S3, Public Access Block, IAM, use_lockfile 설정 및 bootstrap state 원격 이전.
- [x] infra/terraform/aws에서 VPC, Subnet 4개, Route Table, IGW, Security Group, IAM, EC2/EBS, RDS/DB Subnet Group, 백업 S3 정의. state/secret Git 제외 및 init/fmt/validate/plan/apply 검증.
- [x] SSM 접속 및 RDS available / 비공개 / 암호화 / 삭제 보호 확인.
- [ ] EC2에서 실제 RDS 연결 검증. 운영 Compose에서 DB 컨테이너와 의존성 제거, RDS DATABASE_URL 및 환경변수 예시 갱신.
- [ ] FastAPI 및 자체 모니터링 기동, 실제 용어·관계 RDS 적재, CloudWatch 및 Grafana SSM 포워딩 검증.
- [ ] 외부에서 서비스 URL과 `/health`에 접속하고 실제 학습을 시연한다. 재접속 및 백엔드 컨테이너 재기동 후에도 학습 기록이 유지되는지 확인한다.
- [ ] 회귀 테스트와 배포 구성을 확인하고 시연용 화면과 실행 방법을 정리한다.

## 12월 10~11일 추가 작업

- [x] Terraform 운영 리소스 35개 생성, 재계획 No changes 확인 및 GitHub 반영 (94157b4).
- [x] EC2 Docker/Compose/AWS CLI/PostgreSQL Client 설치, SSM 및 GitHub Deploy Key 인증 확인.
- [x] 기본 AMI 로컬 .bin 백업, 재업로드 및 실제 EC2 부팅 검증, 임시 리소스 삭제.
- [x] Cloud-init 자동 설치 및 EIP 지연 연결 재시도 검증.
- [x] [AMI 백업·복원](ami-backup-restore.md) 및 [AWS 인프라 구축 기록](aws-infrastructure.md) 문서화.
- [x] 최종 MP3 1,543개 (용어 1,049 / 풀네임 494) 생성·수정본 확정, manifest 경로 누락·중복·빈 파일 0건 확인.
- [x] 발음 보정 원장 별도 파일 작성 및 최종 음원/manifest/review.json OneDrive 복사 (집 PC).
- [x] 부트캠프 PC에서 최종 원장 확보, 음원 1,543개 배치, DB 경로 연결 및 정적 MP3 재생 확인. GitHub 반영 (5edd53c).
- [x] 재사용 가능한 audio_sync CLI 작성 (a63cb99).
- [ ] audio_sync CLI 실행 결과 및 단계별 학습 화면 재생 검증.
- [ ] 대문 및 내부 화면 최종 디자인 인계, 기존 기능 유지하며 통합 및 회귀 테스트.

## 후속 검증 및 운영

- [ ] 학습 콘텐츠의 선행지식 의존성과 원장 변경이 기존 관계 판정에 미치는 영향을 검토한다.
- [ ] 실제 발음 MP3, 단계별 재생 규칙, 폰트 문자 커버리지, 폰트·화면 설정 해금 및 데스크톱·모바일 화면을 검증한다.
- [ ] 개발용 `demo_seed.json` 제거 여부와 실제 데이터 기준 전체 학습 흐름을 최종 점검한다.
- [ ] RDS 자동 백업·스냅샷, 논리 백업 스크립트의 RDS/S3 전환 및 복구를 검증하고 CloudWatch 알림을 검토한다.
- [ ] 두 PC에서 동일 원격 State 접근, Locking 및 Versioning 복구 검증. Terraform plan/apply 변경 관리 및 안전한 재현성 검증.
- [ ] 기능 명세, 아키텍처, 운영 점검·배포 문서와 포트폴리오를 갱신한다.

## 기존 9~10월 계획과 체크리스트

아래 체크리스트는 종전 문서의 기록이다. 최신 진행 상태와 남은 작업은 위에서 확인할 수 있다.

| 기간 | 최소 완료 목표 | 핵심 결과물 | 실제 진행 상태 |
| --- | --- | --- | --- |
| 9/23 ~ 9/28 | 설계 1차 고정 (완료) | 데이터 구조, 3단계 학습, 분류·태그, 관계 구조, FSRS 기반 복습 구조 | 완료 |
| 9/29 ~ 10/5 | 핵심 흐름 1회 완주 + 1차 시연 | PostgreSQL → FastAPI → 사용자 선택 → 기본 UI → 단계 전환 → 관계 이동 → 학습 결과 및 복습 상태 저장 → 1차 시연 | 완료 |
| 10/6 ~ 10/11 | 핵심 로직 확장 | 신규 학습량·학습 범위 설정, 기본 학습 순서, 관계 기반 신규 학습 경로, FSRS 복습 대상 구성 | 완료 |
| 10/12 ~ 10/18 | 로컬 MVP 안정화 | 자동 회귀 테스트, 타입·입력 검증 보강, Docker 환경 점검 | 완료 |
| 10/19 ~ 10/24 | 1차 세미 프로젝트 | 개인 프로젝트 작업 중단 | 개인 프로젝트 작업 중단 |
| 10/25 ~ 10/31 | 최종 기능 완성 · 실제 데이터 통합 · 배포 · 마감 | 사용자별 표시 정보 설정, Excel master data 동기화, 실제 데이터 적용·검증, Cloud 배포, 모니터링, 기능명세 및 포트폴리오 정리 | 부분 완료 · 잔여 작업 이월 |

### ~ 9/28 설계 1차 고정 (완료)

- [x] 용어 데이터 구조 확정
- [x] 분류와 태그의 역할 및 기본 구조 확정
- [x] 관계 8종 + 관계 강도 + 설명 구조 확정
- [x] 개념 간 관계 데이터 모델 확정
- [x] 1·2·3단계별 표시 정보 확정
- [x] 다시 / 보통 / 쉬움 의미 및 단계 전환 규칙 확정
- [x] FSRS 기반 간격 반복 구조 확정
- [x] FSRS 기반 같은 날 재복습 구조 확정
- [x] 사용자별 학습 상태 및 Review Log 구조 확정
- [x] 신규 학습과 복습 흐름 분리
- [x] 신규 용어 100개 1단계 완료 후 2단계 학습 및 사용자별 표시 정보 설정 해금 규칙 확정
- [x] DB 구조 확정


### 9/29 ~ 10/5 핵심 흐름 1회 완주 + 1차 시연

#### 추가 설계 확정

- [x] 사용자 이름 기반 사용자 처리 방식 확정
- [x] 모든 평가의 복습 시점과 순서는 FSRS가 담당하고, 신규 카드 최초 1회 노출 중에는 서비스가 복습 노출만 보류하도록 역할 분담 확정

#### 구현

- [x] PostgreSQL 기반 기본 데이터 구조 구현
- [x] 테스트 용어 5~10개와 관계 데이터 입력
- [x] FastAPI와 PostgreSQL 연결
- [x] 용어 / 분류 / 태그 / 관계 조회
- [x] Docker Compose로 FastAPI + PostgreSQL 로컬 실행 확인
- [x] 사용자 이름 입력 → 기존 사용자 조회 / 신규 사용자 생성 → 세션에 `user_id` 저장
- [x] 로그아웃 기능 구현
- [x] 로그인 후 기본 화면 → 학습 시작 / 이어하기 → 완료 → 기본 화면 흐름 구현
- [x] 통계 / 설정 페이지 기본 골격 연결
- [x] 기본 학습 카드 UI 구현
- [x] 카드 앞면 → 답 확인 → 앞면 + 뒷면 표시 흐름 구현
- [x] 1·2·3단계에 따른 정보 표시
- [x] 관련 개념 확인 및 이동
- [x] 다시 / 보통 / 쉬움 학습 결과 처리
- [x] 기존 서비스 재출제 대기열을 제거하고 FSRS `due_at` 기반 복습 흐름으로 전환
- [x] 사용자별 학습 상태 저장
- [x] Again을 포함한 모든 학습 결과를 이벤트 단위 Review Log로 저장
- [x] `다시 / 보통 / 쉬움` 모든 평가를 `py-fsrs`에 반영하고 다음 `due_at` 계산
- [x] `due_at` 저장 및 `due_at <= 현재 시각` 기준 복습 대상 조회
- [x] 오늘 배정된 신규 카드를 각각 최초 1회 노출할 때까지 복습을 보류한 뒤 FSRS 일정으로 전환
- [x] 같은 날 여러 `Again`을 포함한 모든 평가가 `py-fsrs` 상태와 `due_at`에 순서대로 반영되는지 검증
- [x] 신규 카드 최초 1회 노출 중에는 due 카드가 끼어들지 않는지 검증
- [x] 신규 카드 최초 1회 노출 종료 후 FSRS 일정에 따라 복습이 정상적으로 진행되는지 검증
- [x] 10/5 핵심 학습 흐름 1차 시연


### 10/6 ~ 10/11 핵심 로직 확장

- [x] 외부 학습 데이터 로더 구조 구현 및 데모 데이터 코드에서 분리
- [x] 사용자별 하루 신규 학습량 자유 입력 및 즉시 적용
- [x] `glossary.learning_order` 적용
- [x] 기본 학습 순서에 따른 신규 카드 조회
- [x] `glossary.priority_level` 필드 및 학습 범위(필수 / 권장 / 전체) 선택 흐름 구현
- [x] 최초 학습 범위 선택 및 설정에서 범위 변경
- [x] 학습 범위 변경 시 당일 신규 학습 대상 즉시 재계산
- [x] 개념 간 강한 관계를 이용한 신규 학습 경로 구성
- [x] 강한 관계가 없을 때 `learning_order` 기준 순서로 복귀
- [x] 신규 학습 후보에서 동일 용어 및 관계 순환 재방문 방지
- [x] `due_at` 기준 복습 대상 조회를 20개 이상 테스트 데이터에서 검증
- [x] 20개 이상의 복습 카드에서 due-now 우선, Learning / Relearning Learn Ahead, 미래 일반 Review 제외 동작 검증


### 10/12 ~ 10/18 로컬 MVP 안정화

- [x] 신규 용어 100개 1단계 완료 후 2단계 해금 로직 구현
- [x] 100개 1단계 완료 → 2단계 해금 자동 테스트
- [x] 학습 범위 및 하루 신규 학습량 변경의 당일 즉시 반영 수동 검증
- [x] Again 5회 제한 및 당일 학습 집계 수동 검증
- [x] pytest 기반 자동 회귀 테스트 환경 구축
- [x] 신규 학습 / FSRS / 관계 / API 핵심 흐름 자동 테스트
- [x] Python 함수 타입 힌트 점검 및 보강
- [x] Pydantic 입력 검증 구조 점검 및 보강
- [x] Docker 테스트 환경에서 전체 자동 테스트 44개 통과


### 10/19 ~ 10/24 1차 세미 프로젝트

개인 프로젝트 작업 중단.


### 10/25 ~ 10/31 최종 기능 완성 · 실제 데이터 통합 · 배포 · 마감

- [x] 환경변수 및 애플리케이션 설정 분리 점검
- [x] Docker / Docker Compose 실행·배포 설정 점검
- [x] Docker Compose 기준 FastAPI + PostgreSQL 정상 기동 및 Health Check 확인
- [x] 현재 HEAD 기준 GitHub Actions 전체 자동 테스트 50개 통과 확인
- [x] 사용자별 표시 정보 설정 저장 구조 및 해금 방식 확정
- [x] 학습 화면에서 바로 여는 사용자별 표시 정보 설정 UI / API 구현
- [x] 사용자별 표시 정보·글자 크기 적용 및 설정 저장 시 현재 카드 상태 유지 검증
- [x] 프로젝트 내장 폰트 구성·3단계 해금 정책 확정
- [x] 채택 폰트 13종 self-hosting 구성 및 라이선스·출처 검증
- [ ] 최종 학습 데이터 문자 커버리지 검증
- [x] 사용자별 폰트 선택 및 1일·7일·500개 해금 동작 구현
- [x] v157 기준 Domain Tag 10종 및 1차 강조 색상 매핑 확정
- [x] Domain Tag 10종 강조 색상 학습 카드 적용
- [x] Domain Tag 실제 화면 가독성·구분도 검증 (desktop/mobile 렌더링 확인 + 대비 자동 테스트)
- [x] 최종 학습 범위 정책을 필수 / 전체 2단계로 확정
- [x] 현재 실제 학습 데이터 기준본 v157 확인
- [ ] 학습 콘텐츠 선행지식 의존성 전면 검증: 후행 `learning_order` 용어가 현재 설명의 전제가 되는 카드 수정
- [ ] 용어집에 없는 전문어·약어·제품·서비스명이 설명의 전제가 되는 카드 수정
- [ ] `자주 사용하는 곳` · `사용 예시`에서 미학습 기술명 나열을 제거하고 초보자가 이해 가능한 일반적 사용 맥락으로 수정
- [ ] 위 의존성 검증을 통과한 뒤 실제 학습 데이터 최종 정비 및 전체 구성 확정
- [x] 기존 필수 / 권장 / 전체 UI·API를 필수 / 전체 구조로 수정
- [x] Excel master data의 `term_id`를 영구 PK로 사용하는 식별 정책 확정
- [x] Excel / CSV → PostgreSQL dry-run 기본 동기화 CLI 구현
- [x] 신규 / 변경 / 동일 / 누락 판정 및 자동 DELETE 금지 로직 구현
- [x] 기존 `term_id` 유지 시 학습 상태·Review Log·FSRS 보존 자동 테스트 추가
- [x] 최종 Excel 파일에 `term_id` 부여 및 실제 데이터로 동기화 CLI 실행 검증
- [x] 관계 후보 생성 방식을 Embedding Vector Search + BM25 + RRF Hybrid Retrieval로 확정
- [x] Hybrid Retrieval 관계 후보 생성 파이프라인 구현 (Gemini Embedding 2 + cosine + BM25 + RRF, fixture 검증)
- [x] 최종 학습 데이터 기준 `Gemini Embedding 2` / `OpenAI text-embedding-3-large` / `multilingual-e5-large` 임베딩 생성
- [x] 동일 BM25 · RRF · Top-K 조건에서 3개 임베딩 모델 Recall@5 / Recall@10 / Recall@20 비교
- [x] Recall@K 결과 기준 최종 임베딩 모델 선택
- [ ] 선정된 최종 모델 기준 Hybrid Retrieval 후보 품질 최종 검증
- [x] 관계 판정 결과(8종·강도·방향·설명) 스키마 검증 및 그래프 검증 파이프라인 구현
- [x] Hybrid Retrieval 후보쌍 기준 실제 관계 판정 결과 생성 및 그래프 검증
- [x] 실제 학습 데이터의 분류·태그를 PostgreSQL에 적용
- [x] 관계 데이터 PostgreSQL 적재: 부트캠프 DB에서 11,112행 확인
- [ ] 실제 관계 데이터 기준 강한 관계 신규 학습 경로 검증
- [ ] 실제 데이터 기준 신규 학습 → FSRS 복습 → 2단계·화면 설정 해금 전체 흐름 검증
- [x] 단계별 오디오 자동 / 수동 재생 로직 구현
- [ ] 실제 오디오 데이터 기준 1단계 용어 2회 + 풀네임 2회, 2단계 용어 1회 + 풀네임 1회, 3단계 수동 재생 규칙 검증
- [x] 애플리케이션 시작 시 자동 demo seed 적재 제거
- [ ] `demo_seed.json` 제거 여부 최종 결정
- [ ] 전체 로컬 학습 흐름 및 자동 회귀 테스트 최종 검증
- [x] Cloud 환경 최종 확정 및 환경변수·PostgreSQL 영속성·백업 구성
- [대체] OCI Console에서 VCN · Subnet · Routing · Security · A1 Compute · Block Volume 등 1차 운영 인프라 직접 구성 (AWS 전환으로 기존 OCI 계획 폐기)
- [ ] 실제 서비스 배포 및 배포 환경 핵심 학습 흐름 검증
- [x] Prometheus · Grafana 기반 운영 모니터링 1차 구성 및 검증
- [대체] 최종 운영 구조를 OCI Monitoring · Alarms/Notifications · OCI Health Checks로 전환 (AWS 전환으로 기존 OCI 계획 폐기)
- [대체] OCI 배포 환경에서 DB 영속성 · 백업/복구 · Monitoring metric · Alarm/Notification · 외부 Health Check 실제 동작 검증 (AWS 전환으로 기존 OCI 계획 폐기)
- [대체] 검증 완료된 OCI 인프라를 `infra/terraform/oci` 기준 Terraform으로 IaC화 (AWS 전환으로 기존 OCI 계획 폐기)
- [x] Terraform state/secret Git 제외 설정 및 `terraform.tfvars.example` 구성
- [대체] `terraform plan` / `terraform apply` 기준 OCI 인프라 재현 가능성 검증 (AWS 전환으로 기존 OCI 계획 폐기)
- [x] 기능명세서 · Architecture · Troubleshooting · 운영/배포 방법 정리
- [ ] Screenshot · README 보강 및 배포 후 오류 수정·최종 전체 기능 점검