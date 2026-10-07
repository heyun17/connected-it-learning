# connected-it-learning

> 연결된 IT 개념을 따라가며 용어의 이름부터 이해하고,  
> 학습 단계에 맞춰 지식을 확장하는 초보자용 IT 학습 플랫폼

Connected IT Learning은 IT 용어를 개별적으로 암기하는 대신  
**용어의 이름과 의미를 이해하고, 개념 간 관계를 따라 학습하며,
기억 상태에 맞춰 복습할 수 있도록 설계한 학습 플랫폼**이다.


## Links

- **Development Blog:** [프로젝트 개발 기록](https://heyunctl.tistory.com/pages/connected-it-learning-%EA%B0%80%EC%B9%AD)
- **Development Plan:** [docs/plan.md](docs/plan.md)
- **Design Decisions:** [docs/decisions.md](docs/decisions.md)
- **Decision Log:** [docs/decision-log.md](docs/decision-log.md)
- **Data Model:** [docs/data-model.md](docs/data-model.md)


## 왜 만들게 되었나

IT를 처음 공부하면서 `nc`, `cat`, `TTL` 같은 용어를 접했다.

명령어를 입력하면 어떻게 동작하는지는 확인할 수 있었지만,
이름이 왜 그렇게 붙었는지, 왜 사용하는지는 모른 채 기능만 외우게 되는 경우가 많았다.

예를 들어,

- `nc`는 왜 `nc`일까?
- `netcat`의 `cat`은 무슨 의미일까?
- `TTL`은 왜 `Time To Live`라고 부를까?

풀네임과 사전적 의미를 확인하기 시작하면서
낯설었던 이름이 실제 기능과 연결되기 시작했다.

하지만 하나의 용어를 이해하려 하면 다시 다른 개념들이 이어졌다.

```text
cat
→ concatenate
→ stdout
→ Redirection
→ Pipe
→ stdin
```

IT 개념은 서로 연결되어 있지만,
초보자는 어떤 개념을 먼저 보고 다음에는 무엇을 학습해야 하는지 판단하기 어렵다.

또 처음에는 이름과 기본 의미만 알아도 충분하지만,
학습이 진행될수록 IT에서의 정의, 핵심 내용, 실제 사용 방법처럼
더 깊은 정보가 필요해진다.

한 번 이해한 용어도 시간이 지나면 잊게 되므로
모든 내용을 같은 주기로 반복하는 대신
기억 상태에 따라 필요한 시점에 다시 복습할 필요도 있었다.

그래서 다음을 중심으로 학습 플랫폼을 만들기로 했다.

1. **용어를 이름부터 이해한다.**
2. **개념 간 관계를 따라 다음 학습 대상으로 이동한다.**
3. **같은 용어도 학습 단계에 따라 정보의 깊이를 확장한다.**
4. **기억 상태에 따라 복습 시점을 조절한다.**


## 누구를 위한 프로젝트인가

다음과 같은 IT 초보 학습자를 대상으로 한다.

- 약어나 명령어 이름 자체가 낯선 사람
- 하나의 개념을 공부할 때마다 모르는 용어가 계속 등장하는 사람
- 용어가 명령어인지, 프로토콜인지, 개념인지 구분하기 어려운 사람
- 어떤 개념을 먼저 공부해야 하는지 판단하기 어려운 사람
- 어느 정도 깊이까지 학습해야 하는지 판단하기 어려운 사람
- 한 번 배운 내용을 언제 다시 복습해야 할지 관리하기 어려운 사람


## 핵심 학습 방식

### 1. 용어를 이름부터 이해한다

처음부터 기술적인 정의를 모두 보여주기보다
용어의 이름과 의미부터 이해하도록 구성한다.

예:

```text
cat
→ concatenate
→ 사전적 의미 확인
→ IT에서 실제로 어떤 역할을 하는지 이해
```

학습이 진행되면 IT에서의 정의, 핵심 내용,
자주 사용하는 곳, 사용 예시 등으로 학습 범위를 확장한다.


### 2. 개념 간 관계를 따라 학습한다

각 용어를 독립적인 카드로만 취급하지 않고
실제 학습 대상인 용어끼리 관계를 연결한다.

예:

```text
Terminal → Shell → Bash

stdout → Pipe → stdin

Network → Protocol → TCP / UDP

ping → ICMP
```

이 관계는 신규 학습에서 서로 밀접하게 연결된 개념을 가까운 시점에 학습할 수 있도록
학습 순서를 구성하는 데 활용한다.

복습 시점과 복습 순서는 FSRS 일정에 따르며,
개념 간 관계가 복습 일정을 변경하지 않는다.

관계 유형과 강도, 방향성, 저장 방식에 대한 상세 내용은
[Data Model](docs/data-model.md)과
[Design Decisions](docs/decisions.md)에서 관리한다.


### 3. 학습 단계에 따라 정보의 깊이를 확장한다

같은 용어라도 학습 진행 상태에 따라
한 번에 보여주는 정보의 깊이를 다르게 한다.

| 단계 | 학습 목적 |
| --- | --- |
| 1단계 | 이름과 정체 파악 |
| 2단계 | IT 개념과 맥락 이해 |
| 3단계 | 핵심 내용과 실제 사용 이해 |

모든 신규 용어는 먼저 1단계에서 시작한다.

이후 해당 용어를 학습하면서
기본적인 이름 이해에서 실제 IT 개념과 사용 방법으로 점차 학습 범위를 확장한다.

각 단계의 정확한 표시 정보,
발음 처리,
단계 전환과 해금 규칙은
[Design Decisions](docs/decisions.md)에서 관리한다.


### 4. 신규 학습과 복습을 분리한다

학습할 때는 새로운 용어와 기존 용어의 복습을 섞지 않고
그날의 신규 학습을 먼저 진행한 뒤 복습으로 넘어간다.

```text
신규 학습
    ↓
신규 학습 완료
    ↓
복습
```

신규 용어는 이름과 기본 의미부터 학습하고,
이미 학습한 용어는 각자의 진행 단계와 기억 상태에 따라 다시 등장한다.

세부적인 학습 순서와 재출제 규칙은
[Design Decisions](docs/decisions.md)에서 관리한다.


### 5. 기억 상태에 따라 복습한다

복습 시점 계산에는
FSRS(Free Spaced Repetition Scheduler)를 사용한다.

```text
개념 간 관계
→ 무엇과 연결해서 학습할 것인가

학습 단계
→ 어느 깊이까지 보여줄 것인가

FSRS
→ 언제 다시 보여줄 것인가
```

FSRS는 각 용어의 다음 복습 시점을 계산한다.

개념 간 관계는 신규 학습 순서를 구성하는 데 사용하며
복습 시점이나 복습 순서에는 개입하지 않는다.

FSRS 설정과 `다시 / 보통 / 쉬움` 처리 방식은
[Design Decisions](docs/decisions.md)에서 관리한다.


## 사용자별 학습 화면

학습이 진행되면 사용자는
자신에게 필요한 정보를 중심으로 학습 화면을 조정할 수 있다.

예를 들어 다음과 같은 화면 요소를 개인화할 수 있도록 설계한다.

- 표시할 학습 정보
- 학습용 폰트
- 글자 크기 등 기본 표시 설정

다만 처음 보는 신규 용어는
해금 여부와 관계없이 항상 기본 1단계 화면으로 시작한다.

해금 조건과 적용 범위,
화면 설정의 세부 동작은
[Design Decisions](docs/decisions.md)에서 관리한다.


## 분류와 태그

초보 학습자에게는 용어의 의미뿐 아니라
그 용어가 어떤 종류의 대상인지,
어떤 학습 영역과 관련되는지를 구분하는 것도 중요하다.

```text
분류
→ 이 용어가 무엇인가

태그
→ 어떤 학습 영역이나 주제와 관련되는가
```

하나의 용어는 하나의 분류를 가지며
여러 개의 태그와 연결될 수 있다.

상세 데이터 구조는
[Data Model](docs/data-model.md)에서 관리한다.


## 핵심 기능

- IT 용어와 개념 학습
- 풀네임과 사전적 의미를 이용한 이름 중심 학습
- 3단계 학습 구조
- 분류 및 다중 태그
- 개념 간 관계 저장 및 탐색
- 강한 개념 관계를 반영한 신규 학습 순서 구성
- `다시 / 보통 / 쉬움` 학습 결과
- FSRS 기반 복습 일정 관리
- 신규 학습과 복습 흐름 분리
- 사용자별 표시 정보 설정
- Domain Tag 기반 학습 화면 구분
- 사용자별 폰트 선택
- 학습 진행에 따른 UI 요소 해금


## 학습 데이터

개인 학습을 위해 별도로 정리한
IT · Linux · Network 기초 용어 데이터를 기반으로 한다.

이 중 프로젝트의 초기 학습 데이터로
50개 용어를 우선 선별했다.

초기 데이터는 단순히 전체 용어의 앞부분을 잘라 사용하는 것이 아니라,
기초 학습 순서를 고려하면서
용어 사이에 다양한 관계를 구성할 수 있도록 선정했다.


### 초기 학습 데이터 50개

#### 기초 · CLI

`Linux`  
`Process`  
`File`  
`Directory`  
`Path`  
`Working Directory`  
`Terminal`  
`Shell`  
`Bash`  
`Command`  
`Option`  
`Flag`  
`Argument`


#### Linux 명령 · 입출력

`pwd`  
`cd`  
`ls`  
`cat`  
`grep`  
`find`  
`stdin`  
`stdout`  
`Redirection`  
`Pipe`  
`ps`  
`kill`


#### Network · Web 개념

`Network`  
`Protocol`  
`IP`  
`IP Address`  
`MAC Address`  
`Network Interface`  
`Port`  
`Client`  
`Server`  
`Packet`  
`TCP`  
`UDP`  
`Socket`  
`Listening`  
`Routing`  
`ARP`  
`ICMP`  
`HTTP`  
`URL`


#### Network 실습 명령

`ip addr`  
`ip route`  
`ping`  
`ss`  
`nc`  
`curl`


초기 50개를 이용해 다음 핵심 흐름을 검증한다.

- 학습 단계에 따른 정보 확장
- 강한 관계를 반영한 신규 학습 순서 구성
- 학습 결과 처리
- FSRS 기반 복습
- 사용자별 학습 화면

초기 데이터에서 핵심 구조를 검증한 뒤
전체 학습 데이터로 확장한다.


## 기술 구성

| 영역 | 기술 |
| --- | --- |
| Backend | FastAPI |
| Database | PostgreSQL |
| Spaced Repetition | FSRS (`py-fsrs`) |
| Container | Docker / Docker Compose |
| Frontend | Jinja2 / HTML / CSS / Vanilla JavaScript |
| Client-Server Communication | Fetch API |
| Deployment | Cloud 환경 배포 예정 |

FastAPI를 중심으로 학습 및 복습 로직을 구성하고,
PostgreSQL에는 용어, 관계, 학습 상태와 기록을 저장하도록 설계했다.

Frontend는 FastAPI와 Jinja2를 이용해 제공하며
Vanilla JavaScript와 Fetch API로 학습 화면의 상호작용을 처리한다.

개발 환경에서는 Docker Compose를 이용해
FastAPI와 PostgreSQL을 함께 실행한다.

기술 선택과 구체적인 구현 원칙은
[Design Decisions](docs/decisions.md)에서 관리한다.


## Architecture

```text
Browser
   │
   │ Jinja2 / HTML / CSS
   │ Vanilla JavaScript / Fetch API
   ▼
FastAPI
   │
   ▼
PostgreSQL

FastAPI + PostgreSQL
→ Docker Compose로 실행 및 연결
```

상세 데이터 구조는
[Data Model](docs/data-model.md)에서 확인할 수 있다.


## 현재 진행 상태

용어·분류·태그·관계 데이터 구조와
3단계 학습 및 복습 구조의 기본 설계를 완료했다.

FastAPI · PostgreSQL · Docker Compose 기반으로
사용자 선택과 사용자별 학습 상태 저장,
`다시 / 보통 / 쉬움` 평가,
Review Log 기록,
로그인 → 기본 화면 → 학습 → 완료 → 기본 화면 흐름까지 구현했다.

`py-fsrs`를 실제 학습 흐름에 연결해
각 평가에 따른 카드 상태와 `due_at`을 저장하고,
`due_at` 기준 복습 및 같은 날 Learning / Relearning 재학습 흐름을 구현했다.

현재는 신규 학습 로직을 확장해 다음 기능까지 구현했다.

- 외부 JSON 기반 학습 데이터 로더
- `priority_level` 기반 필수 / 권장 / 전체 학습 범위
- 최초 사용자 학습 범위 선택
- 설정에서 학습 범위 변경
- 사용자별 하루 신규 학습량 설정
- 설정 변경의 당일 즉시 반영
- `learning_order` 기반 기본 신규 학습 순서
- 강한 개념 관계를 우선하는 신규 학습 경로
- 강한 관계 연쇄 및 중복·순환 방지
- 강한 관계가 없을 때 기본 학습 순서로 복귀

다음 단계에서는 검증이 완료된 실제 학습 데이터를 확장 적용하고,
실제 관계 데이터 기준의 신규 학습 경로,
대규모 복습 큐,
오디오 데이터와 전체 학습 흐름을 검증한다.

구체적인 구현 항목과 일정은
[Development Plan](docs/plan.md)에서 관리한다.


## Documentation

프로젝트의 상세 설계와 개발 과정은 README에서 분리해 관리한다.

- [Development Plan](docs/plan.md) — 개발 일정과 구현 계획
- [Design Decisions](docs/decisions.md) — 확정된 서비스 동작과 기술 결정
- [Decision Log](docs/decision-log.md) — 주요 결정에 이르기까지의 과정 기록
- [Data Model](docs/data-model.md) — PostgreSQL 데이터 구조와 제약조건


## Screenshots

개발 진행 후 추가 예정.