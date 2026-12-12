# 개발 계획

## 현재 진행 상태 · 2026-12-12

기존 10월 말 마감 계획에서 데이터 통합과 배포 작업이 이월되었다. 12월 11일 실제 데이터와 최종 디자인을 적용한 로컬 시연을 완료했다. 현재 목표는 **AWS 운영 배포와 검증을 마치고, 프로젝트 종료 전에 재현·복구·포트폴리오에 필요한 자료를 로컬에 보존한 뒤 AWS 리소스를 안전하게 정리하는 것**이다.

| 기간 | 진행 내용 |
| --- | --- |
| 12/8 | v239 원장 적재, 임베딩 모델 비교, 관계 후보 생성 및 의미 판정 |
| 12/9 | 관계 판정 복구·검증, 제외 후보 재검토 및 35쌍 복원, AWS 아키텍처 확정 |
| 12/10 | Terraform 운영 인프라 구축, EC2 초기화 자동화, 기본 AMI 백업·복원 검증 |
| 12/11 | 최종 MP3 연결, 디자인 핸드오프 v4 통합, 인증샷·이벤트 수정 및 로컬 시연 |
| 12/12 | 데스크톱 개발 환경 복원, AWS CLI·Terraform 설치, 두 Terraform Remote State 연결 및 No changes 확인 |
| 12/12~15 | 문서화, AWS 애플리케이션 배포, 운영 검증, 포트폴리오 자료 수집, 최종 AMI·DB 백업 및 AWS 정리 예정 |

### 실제 학습 데이터

- [x] v239 원장에 영구 `term_id` 부여. 전체 1,049개, 필수 605개
- [x] Excel → 로컬 PostgreSQL 동기화 및 분류·태그 적재 검증
- [x] 애플리케이션 시작 시 자동 데모 시드 적재 제거
- [x] 실제 데이터 변경 시 증분 동기화 검증
- [x] 실제 데이터 기준 로그인 및 기본 학습 동작 확인
- [x] 오디오 경로를 반영한 최종 원장 파일 및 Manifest 확보

### 관계 데이터

- [x] v239 기준 Gemini Embedding 2, OpenAI `text-embedding-3-large`, `multilingual-e5-large`를 같은 BM25·RRF·Top-K 조건에서 비교하고 Gemini Embedding 2 선정
- [x] Hybrid Retrieval 후보 13,663쌍 생성 및 전체 1차 판정 완료
- [x] 채택 11,077쌍·제외 2,586쌍인 1차 판정 파일 검증
- [x] 기존 제외 2,586쌍 전수 재검토 및 35쌍 복원 결정
- [x] 복원 포함 조합 11,112쌍의 그래프 검증. 오류·경고 각 0건
- [x] 부트캠프 PostgreSQL 관계 11,112행 적재 확인
- [ ] 최종 판정 파일의 복원 35쌍 및 강도별 구성과 DB 일치 여부 재확인

### 발음 음원

- [x] Kokoro 기반 용어·풀네임 음원 생성 및 청취 검수
- [x] 최종 MP3 1,543개 확정: 용어 1,049개, 풀네임 494개
- [x] Manifest 경로 누락·중복 및 빈 파일 0건 확인
- [x] 로컬 정적 파일 경로 연결 및 MP3 재생 확인
- [x] 부자연스러운 한글·한영 혼용 TTS 항목을 재생 대상에서 제외
- [ ] AWS 배포 환경에서 전체 음원 경로와 단계별 재생 규칙 검증

### 프론트엔드 및 로컬 시연

- [x] 디자인 핸드오프 v4의 대문, 범위 선택, 내부 화면 디자인 통합
- [x] 기존 FastAPI 세션·학습 API와 디자인 연결
- [x] 홈·학습·통계·인증샷·이벤트·설정 화면 통합
- [x] 인증샷 날짜 자동 설정 및 레이아웃·비율 수정
- [x] 크리스마스 이벤트 및 오너먼트 화면 구현
- [x] 로컬 시연용 1단계·2단계·3단계 계정 구성
- [x] 2026-12-11 로컬 시연 완료
- [ ] 전체 로컬 학습 흐름 및 자동 회귀 테스트 최종 재실행
- [ ] 데모 계정의 가상 학습·연속 학습·이벤트 데이터가 운영 데이터와 분리되어 있는지 최종 확인

### AWS 인프라 및 Terraform

- [x] AWS 서울(ap-northeast-2), VPC 1개, 2 AZ, Public Subnet 2개 및 Private Subnet 2개 구성
- [x] EC2 t3.medium, Ubuntu 24.04, EBS gp3 20GB 구성
- [x] Private RDS PostgreSQL 16 계열 db.t4g.micro, Single-AZ, Public Access Disabled 구성
- [x] RDS 5432를 EC2 보안 그룹에서만 허용하고 SSH 22 미개방, SSM Session Manager 사용
- [x] Bootstrap Terraform으로 State 전용 S3 버킷 생성 및 Versioning·SSE-S3·Public Access Block·S3 네이티브 Locking 구성
- [x] 운영 Terraform 리소스 35개 생성 및 GitHub 반영
- [x] EC2 초기화 user_data/cloud-init 자동화: Git, Docker, Compose, AWS CLI, PostgreSQL Client 설치
- [x] 초기 부팅 후 도구 설치 완료까지 약 213초 소요 확인
- [x] EIP 연결 지연 시 네트워크 재시도 동작 확인
- [x] 기본 EC2 환경의 AMI 로컬 백업, 재업로드, 복원 인스턴스 부팅 및 SSM 접속 확인
- [x] 데스크톱에서 AWS CLI 인증 및 Terraform 1.17.3 설치
- [x] 데스크톱에서 Bootstrap·Production Remote State에 연결
- [x] 두 Terraform 구성의 validate 및 plan 확인. Bootstrap과 Production 모두 No changes
- [ ] 최종 애플리케이션 배포 후 운영 EC2의 AMI 재생성 및 로컬 보관
- [ ] 최종 AMI 재업로드·복원·부팅·SSM 접속 재검증

## 최종 배포 및 프로젝트 보존 · 2026-12-12~15

아래 항목은 이번 최종 작업 계획이다. AWS 리소스 삭제는 백업 파일의 로컬 보관과 복원 검증, 포트폴리오 자료 확보가 모두 끝난 뒤 진행한다.

### 1. Git 및 문서화

- [ ] 로컬 Git 변경사항과 미추적 파일 분류
- [ ] 시연 전용 코드·데이터와 운영 코드를 구분하고 운영 코드에서 시연 우회 제거
- [ ] README 및 개발 계획 갱신
- [ ] 기능 명세·아키텍처·설계 결정·데이터 모델 문서 갱신
- [ ] 발음 음원 제작 문서 및 디자인 통합 문서 갱신
- [ ] AWS 인프라·AMI·배포·문제 해결 문서 갱신
- [ ] 로컬 시연 가이드 작성
- [ ] 포트폴리오 증거 자료 목록 작성
- [ ] 문서 변경 내용 검토 후 승인받아 Git commit 및 push

### 2. AWS 애플리케이션 배포

- [ ] EC2 IAM Role 및 Secrets Manager 접근 권한 확인
- [ ] 애플리케이션 전용 PostgreSQL 계정 생성 및 권한 최소화
- [ ] EC2에서 Private RDS 연결 및 TLS 인증 검증
- [ ] 운영 환경변수와 비밀정보 구성. 비밀정보는 Git에 포함하지 않음
- [ ] 운영 Docker Compose에서 로컬 PostgreSQL 서비스 및 의존성 제거
- [ ] 최신 FastAPI 애플리케이션을 EC2에 배포
- [ ] 용어·분류·태그·관계 데이터를 RDS에 적재하고 행 수 검증
- [ ] MP3·폰트·정적 파일 배포 및 접근 확인
- [ ] 도메인·HTTPS 인증서·리버스 프록시 구성
- [ ] 외부 서비스 URL 및 `/health` 확인

### 3. 운영 기능 및 모니터링 검증

- [ ] 로그인·사용자 생성·학습 범위 선택
- [ ] 신규 학습·평가 저장·FSRS 복습 일정 검증
- [ ] 재접속 및 컨테이너 재기동 후 학습 상태 영속성 검증
- [ ] 음원 단계별 자동·수동 재생 및 폰트 해금 검증
- [ ] 인증샷 PNG 저장 및 날짜·레이아웃 확인
- [ ] 이벤트 및 오너먼트의 정상 운영 규칙 검증
- [ ] Prometheus Targets 정상 수집 확인
- [ ] Grafana 대시보드 구성 및 JSON Export
- [ ] Node Exporter·cAdvisor·FastAPI 메트릭 확인
- [ ] CloudWatch EC2·RDS 지표 및 필요한 로그 확보
- [ ] Grafana 관리자 접근은 SSM Port Forwarding으로 제한

### 4. 데이터 백업 및 복구 검증

- [ ] RDS 자동 백업 보존 기간 및 삭제 보호 설정 확인
- [ ] RDS 최종 스냅샷 생성 계획 수립
- [ ] PostgreSQL custom-format 논리 백업 생성
- [ ] SHA-256 체크섬 생성 및 로컬 다운로드
- [ ] 별도 테스트 DB에 논리 백업 복원
- [ ] 복원 DB의 용어·관계·사용자 학습 데이터 행 수 검증
- [ ] 복원 환경의 애플리케이션 연결 및 `/health` 확인
- [ ] 복구 결과와 백업 시각·파일 크기·체크섬 기록

### 5. 포트폴리오 및 운영 증거 자료 확보

- [ ] 대문·로그인·범위 선택·홈·학습·통계·인증샷·설정·이벤트 화면 캡처
- [ ] 데스크톱·모바일 반응형 화면 캡처
- [ ] Terraform Apply 35개 생성 결과 및 No changes 결과 보관
- [ ] Terraform Remote State·Versioning·Locking 설정 증거 확보
- [ ] VPC·Subnet·Route·Security Group 구성 캡처
- [ ] EC2·RDS 구성 및 보안 설정 캡처
- [ ] SSM 접속 및 EC2 초기화 로그 보관
- [ ] Prometheus Targets와 Grafana 대시보드 캡처
- [ ] CloudWatch 지표·로그 확보
- [ ] AWS Cost Explorer에서 서비스별 실제 비용과 총비용 기록
- [ ] pytest 및 GitHub Actions 최종 실행 결과 보관
- [ ] 최종 Git commit SHA 및 배포 버전 기록

### 6. 최종 서비스 AMI 생성 및 로컬 보관

- [ ] 최종 배포 EC2의 서비스 상태 확인
- [ ] 이미지 생성 전 Deploy Key·개인키·토큰·임시 자격 증명 제거 및 관련 키 폐기
- [ ] AMI에 운영 비밀정보와 불필요한 사용자 데이터가 포함되지 않는지 점검
- [ ] 최종 AMI 생성 및 S3 Store Image Task 완료 확인
- [ ] AMI 파일을 데스크톱 로컬 저장소로 다운로드
- [ ] 원격 객체와 로컬 파일 크기 비교
- [ ] 로컬 SHA-256 생성 및 재검증
- [ ] AMI 메타데이터·AMI ID·Snapshot ID·생성 시각 기록
- [ ] 로컬 파일 재업로드 및 AMI Restore 수행
- [ ] 복원 AMI로 임시 EC2 생성, 부팅·SSM 접속·Docker 확인
- [ ] 테스트 인스턴스·임시 AMI·Snapshot·임시 S3 정리
- [ ] 최종 AMI 파일과 검증 자료를 암호화된 로컬 저장소에 보관

AMI에는 EC2의 EBS 기반 시스템 디스크만 포함되며 RDS 데이터는 포함되지 않는다. RDS 논리 백업과 스냅샷은 별도로 확보한다. 이미지 생성 전 자격 증명 폐기 및 제거를 확인하고, AMI 자체도 민감 자료로 취급한다.

### 7. AWS 삭제 전 최종 보존 점검

- [ ] GitHub 최종 소스 및 문서 push 확인
- [ ] Terraform 코드, outputs, 리소스 목록 보관
- [ ] Terraform State를 암호화해 로컬 보관하고 공개 저장소에서 제외
- [ ] PostgreSQL 논리 백업 및 SHA-256 보관
- [ ] RDS 복원 테스트 완료
- [ ] 최종 AMI 파일·SHA-256·메타데이터 보관
- [ ] AMI 복원 및 부팅 테스트 완료
- [ ] Grafana JSON·Prometheus 설정·CloudWatch 자료 보관
- [ ] 서비스 화면·AWS 구성·비용 증거 자료 보관
- [ ] 배포·복구·삭제 절차 문서화 완료

### 8. AWS 리소스 정리

- [ ] 최종 보존 점검표 전 항목 확인 후 삭제 승인
- [ ] RDS 삭제 보호 해제 및 최종 스냅샷 보존 여부 결정
- [ ] 운영 EC2 및 EBS 정리
- [ ] Elastic IP 연결 해제 및 반납
- [ ] RDS 및 불필요한 스냅샷 정리
- [ ] 임시 AMI 및 연결된 Snapshot 정리
- [ ] Terraform 관리 VPC·Subnet·Route·Security Group·IAM·백업 S3 정리
- [ ] Terraform State S3는 다른 리소스 정리 후 별도 최종 단계에서 처리
- [ ] Bootstrap State 버킷과 Bootstrap 리소스의 보존·삭제 여부 결정 후 처리
- [ ] 잔여 EBS·Snapshot·EIP·S3·RDS 등 과금 리소스 확인
- [ ] Cost Explorer에서 삭제 후 잔여 과금 여부 재확인

## 후속 검증 및 운영

- [ ] 학습 콘텐츠의 선행지식 의존성과 원장 변경이 기존 관계 판정에 미치는 영향을 검토한다.
- [ ] 최종 학습 데이터 문자 커버리지 및 폰트 표시 범위를 검증한다.
- [ ] `demo_seed.json` 제거 여부와 개발용 데이터 잔존 여부를 최종 결정한다.
- [ ] 실제 운영 백업·복구와 모니터링 결과를 문서에 반영한다.
- [ ] 포트폴리오에 공개할 자료에서 계정 ID, IP, ARN, 도메인, 사용자 데이터 및 기타 민감정보를 마스킹한다.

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