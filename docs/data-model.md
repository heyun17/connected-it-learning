# Data Model

Connected IT Learning에서 사용하는 PostgreSQL 데이터 구조를 정리한다.

이 문서는 데이터의 저장 구조와 관계, 주요 제약조건을 다룬다.

학습 순서, 단계 전환, FSRS 처리 방식, 해금 규칙과 같은 서비스 동작은 `decisions.md`에서 관리한다.


## 전체 구조

주요 데이터는 다음 영역으로 나눈다.

- 용어
- 분류
- 태그
- 개념 간 관계
- 사용자
- 사용자별 학습 상태
- 학습 기록
- 미디어 경로

```text
categories
    │
    │ 1:N
    ▼
glossary
    │
    ├──── N:M ──── tags
    │              ▲
    │              │
    │          term_tags
    │
    ├───────────────┐
    │               │
    ▼               ▼
glossary_links ──→ relation_types
    ▲
    │
    └──── glossary

users
    ├──── 1:1 ──── user_display_settings
    │
    ├──── 1:N ──── user_unlocks
    │
    │ 1:N
    ▼
user_term_progress
    ▲
    │ N:1
    │
glossary
    │
    │ 1:N
    ▼
user_term_progress
    │
    │ 1:N
    ▼
review_logs
```

하나의 용어는 하나의 분류를 가지며 여러 태그를 가질 수 있다.

용어 사이의 관계는 용어 자체의 정보와 분리해 저장한다.

사용자의 현재 학습 상태와 과거 학습 기록도 서로 분리해서 관리한다.

초기 버전에서는 `users` 테이블로 사용자를 식별하고,
`user_term_progress`의 `user_id`를 통해 각 사용자의 학습 상태를 분리한다.


## 용어 데이터

### glossary

학습 대상이 되는 IT 용어의 기본 정보를 저장한다.

각 용어는 Excel master data에서 최초 부여한 영구 식별자 `term_id`를 기본 키로 가진다. 이 값은 CSV·Anki·PostgreSQL로 변환해도 그대로 유지하며, 삭제된 ID는 재사용하지 않는다.

| 정보 | 필드명 | 구조 |
| --- | --- | --- |
| 영구 용어 식별자 | `term_id` | Primary Key, Excel master data와 동일 값 |
| 용어 | `term` | 단일 |
| 분류 | `category_id` | `categories` 참조 |
| 용어 발음 | `pronunciation_audio` | 단일 |
| 풀네임 | `full_name` | 단일 |
| 풀네임 발음 | `full_name_pronunciation_audio` | 단일 |
| 사전적 의미 | `dictionary_meaning` | 단일 |
| IT에서의 정의 | `it_definition` | 단일 |
| 핵심 내용 | `core_content` | 단일 |
| 자주 사용하는 곳 | `common_usage` | 복수 값 |
| 사용 예시 | `usage_example` | 복수 값 |
| 시각 자료 | `visual_material` | 복수 값 |
| 학습 우선순위 | `priority_level` | 단일, 최종 입력값 `1 / 2` |
| 기본 학습 순서 | `learning_order` | 단일, 고유 순서 값 |

콘텐츠는 가능한 한 각 항목을 채우는 것을 기본으로 한다.

다만 용어의 성격상 해당 정보가 존재하지 않는 경우에는 값을 비워둘 수 있다.

`common_usage`, `usage_example`, `visual_material`은 SQLAlchemy `JSON` 컬럼으로 저장하며 Python에서는 문자열 배열(list)로 다룬다. PostgreSQL JSONB가 아니라 JSON 타입을 사용한다.

### 학습 콘텐츠 작성 제약

학습자에게 표시되는 glossary 콘텐츠는 **현재 카드만 읽어도 기본 의미를 이해할 수 있도록** 작성한다.

- 현재 용어보다 뒤에 학습할 용어를 설명의 필수 전제로 사용하지 않음
- 용어집에 없는 전문 용어를 별도 설명 없이 사용하지 않음
- 특정 제품·서비스·프레임워크 이름은 현재 개념 이해에 꼭 필요한 경우가 아니면 일반적인 상황 설명으로 대체
- `common_usage`는 제품명 나열보다 실제로 접하는 환경·상황을 설명하는 용도로 사용
- `usage_example`도 아직 배우지 않은 전문 개념을 알아야만 이해되는 예시를 피함

`learning_order`는 신규 학습 기본 순서뿐 아니라 최종 콘텐츠 검증 시 **후행 용어 의존성 후보를 찾는 기준**으로도 활용한다.
다만 문자열상 후행 용어가 등장했다는 이유만으로 오류로 확정하지 않고, 실제 문장이 그 개념의 사전 이해를 요구하는지 의미 단위로 판정한다.

Excel master data에서는 별도의 `상세분류`를 사용하지 않는다.
`용어 읽기 보정`, `풀네임 읽기 보정`은 TTS 제작을 위한 source-only 데이터이며 PostgreSQL glossary 스키마에는 포함하지 않는다.



### 학습 우선순위

`priority_level`은 용어의 난이도가 아니라 학습 우선순위와 필수도를 저장한다.

최종 사용자 학습 범위는 **필수 / 전체** 두 단계다.

| 저장 값 | 사용자 표시 | 의미 |
| ---: | --- | --- |
| `1` | 필수 | IT 초보자가 반드시 먼저 알아야 할 핵심 용어 |
| `2` | 전체 | 필수 용어를 포함해 전체 학습목차에서 학습할 용어 |

두 범위는 누적 관계로 사용한다.

```text
필수 범위: priority_level = 1
전체 범위: priority_level <= 2
```

신규 seed와 실제 데이터 동기화 입력에는 `1 / 2`만 허용한다.
기존 개발 DB의 물리 제약에는 과거 값 `3`이 남아 있을 수 있으나
최종 사용자 정책과 신규 입력에서는 사용하지 않는다.


### 기본 학습 순서

`learning_order`는 신규 용어의 기본 학습 순서를 저장한다.

전체 용어의 학습 선후관계를 검토해 확정한 순서를 이 값으로 저장한다.

값이 작은 용어가 먼저 학습된다.

신규 학습 대상을 조회할 때 미학습 용어 중 `learning_order`가 가장 앞선 용어부터 사용한다.

`learning_order`는 사용자별 학습 진행 상태와 관계없이 용어 자체에 고정된 순서다.

### 풀네임과 관계 데이터

풀네임은 별도의 관계 노드로 만들지 않고 해당 용어의 속성으로 저장한다.

예:

```text
term: cat
full_name: Concatenate
```

개념 간 관계는 실제 학습 대상이 되는 `glossary`의 용어끼리 연결한다.

## 미디어 파일

발음 음원과 시각 자료의 파일 자체는 PostgreSQL에 저장하지 않는다.

프로젝트 내부의 `backend/server/static/` 디렉터리에 파일을 저장하고 PostgreSQL에는 파일 경로 또는 URL을 기록한다.

```text
backend/server/static/
├─ audio/
│  ├─ term/
│  └─ full_name/
├─ css/
├─ js/
└─ design-v4/
```

음원은 용어 발음과 풀네임 발음을 분리한다. 최종 제작·확인된 음원은 용어 1,049개, 풀네임 494개로 총 1,543개이며 `audio_manifest.csv`에서 경로와 메타데이터를 관리한다. 한글 또는 한글·영어 혼용 용어 중 부자연스러운 발음은 API 응답에서 음원 경로를 제외해 재생하지 않는다. 파일 자체를 PostgreSQL에 저장하지 않는다.

향후 Cloud Object Storage를 사용할 경우 같은 필드에 URL을 저장할 수 있도록 한다.

```text
https://.../audio/cat.mp3
```

즉 PostgreSQL에는 미디어 파일 자체가 아니라 경로 또는 URL을 저장한다.


## 분류 데이터

### categories

분류는 해당 용어가 어느 영역에서 사용되며 어떤 역할을 하는지를 짧게 압축해서 나타낸다.

학습자가 상세 정의를 읽기 전에 용어의 위치와 역할을 빠르게 파악하기 위한 정보이며,
세부 설명은 `it_definition`과 `core_content`가 담당한다.

하나의 용어는 하나의 분류만 가지며 하나의 분류에는 여러 용어가 속할 수 있다.

기본 구조:

```text
category_id
name
```

관계:

```text
categories 1 ─── N glossary
```

`glossary`에는 분류명을 직접 저장하지 않고 `category_id`를 저장한다.

```text
glossary.category_id
→ categories.category_id
```

예:

```text
ssh
→ OpenSSH 명령어
```


## 태그 데이터

태그는 용어가 속한 학습 영역과 관련 주제를 나타낸다.

하나의 용어에는 여러 태그를 연결할 수 있으며 하나의 태그 역시 여러 용어에 연결될 수 있다.

따라서 `glossary`와 `tags`는 다대다 관계로 관리한다.

사용 테이블:

- `tags`
- `term_tags`


### tags

기본 구조:

```text
tag_id
name
tag_kind
criteria_group
description
```


### tag_kind

태그의 종류를 구분한다.

- `domain`: IT, Linux, Network 등 큰 학습 영역
- `detail`: Security, Shell·Bash, 원격 접속·터널링 등 세부 영역

Domain Tag는 학습 데이터가 확장되면서 Docker, Cloud 등 새로운 영역을 계속 추가할 수 있다.


### criteria_group

`criteria_group`은 세부 태그가 현재 태그 기준에서 어느 영역에 정리되어 있는지를 나타내는 메타데이터다.

이 값은 태그 상속을 의미하지 않는다.

예를 들어 어떤 세부 태그가 Network 기준에 포함되어 있더라도 해당 용어에 Network Domain Tag가 자동으로 부여되지는 않는다.

실제 용어와 태그의 연결은 `term_tags`에 각각 저장한다.


### term_tags

용어와 태그의 연결 정보를 저장한다.

기본 구조:

```text
term_id
tag_id
```

하나의 용어와 같은 태그가 중복 연결되지 않도록 다음 조합을 고유하게 유지한다.

```text
term_id + tag_id
```

관계:

```text
glossary N ─── M tags
          │
      term_tags
```

예:

```text
ssh

분류
→ OpenSSH 명령어

Domain Tag
→ Linux
→ Network

Detail Tag
→ 원격 접속·터널링
→ Security
```

`term_tags`에는 다음 연결을 각각 저장한다.

```text
ssh ↔ Linux
ssh ↔ Network
ssh ↔ 원격 접속·터널링
ssh ↔ Security
```

분류는 용어가 어느 영역에서 쓰이며 어떤 역할을 하는지를 압축해서 나타내고, 태그는 학습 영역과 관련 주제를 나타낸다.


## 관계 유형 데이터

### relation_types

개념 간 관계의 유형과 방향성을 저장한다.

기본 관계 유형은 8종이다.

| 관계 유형 | 의미 | 방향 |
| --- | --- | --- |
| 구성 | 하나의 개념이나 명령 구조를 이루는 요소 | 단방향 |
| 종류 | 한 개념이 다른 개념의 한 종류에 해당함 | 단방향 |
| 동작 관련 | 명령어나 도구가 특정 개념을 사용·조회·처리함 | 단방향 |
| 데이터 흐름 | 데이터나 입출력이 실제로 이동하는 방향 | 단방향 |
| 선행 → 후행 | 먼저 이해하면 좋은 개념과 그다음 개념 | 단방향 |
| 대조 / 짝 | 서로 비교하거나 함께 보면 이해하기 좋은 개념 | 양방향 |
| 함께 사용 | 같은 작업에서 함께 사용하는 경우가 많은 관계 | 양방향 |
| 관련 | 다른 유형으로 분류하기 어렵지만 연결할 가치가 있는 관계 | 양방향 |

관계 조회 시 `relation_types`의 방향성 정보를 이용한다.


## 실제 용어 관계 데이터

### glossary_links

실제 용어와 용어 사이의 관계를 저장한다.

실제 SQLAlchemy 모델은 다음 컬럼을 저장한다.

```text
link_id
source_term_id
target_term_id
relation_type_id
strength
description
```

실제 SQLAlchemy 모델의 컬럼명은 `strength`와 `description`이다.

참조 관계:

```text
source_term_id
→ glossary.term_id

target_term_id
→ glossary.term_id

relation_type_id
→ relation_types
```

각 관계에는 다음 정보를 저장한다.

- 출발 용어
- 도착 용어
- 관계 유형
- 관계 강도
- 관계 설명


### 관계 강도

| 관계 강도 | 의미 |
| --- | --- |
| 강함 | 개념 이해에 직접적으로 필요한 관계 |
| 보통 | 함께 학습하면 이해에 도움이 되는 관계 |
| 약함 | 필수 관계는 아니지만 학습 범위를 확장하는 데 도움이 되는 관계 |


### 같은 용어 쌍의 여러 관계

같은 두 용어 사이에 여러 관계 유형이 존재할 수 있다.

예:

```text
stdout → Pipe
```

는 다음 두 관계를 동시에 가질 수 있다.

```text
데이터 흐름
선행 → 후행
```

관계 유형이 다르면 각각 별도의 `glossary_links` 데이터로 저장한다.


### 동일 관계 중복 방지

다음 세 값이 모두 같은 관계는 중복 저장하지 않는다.

```text
source_term_id
target_term_id
relation_type_id
```

따라서 다음 조합은 UNIQUE 제약을 가진다.

```text
source_term_id
+ target_term_id
+ relation_type_id
```


### 자기 자신과의 관계 제한

하나의 용어가 자기 자신과 관계를 가지는 것은 허용하지 않는다.

```text
source_term_id != target_term_id
```


### 양방향 관계 저장

다음 관계는 양방향이다.

- 대조 / 짝
- 함께 사용
- 관련

양방향 관계는 두 방향을 각각 저장하지 않고 한 건만 저장한다.

두 용어의 `term_id`를 비교해 작은 값을 `source_term_id`, 큰 값을 `target_term_id`로 사용한다.

예:

```text
TCP term_id = 35
UDP term_id = 36
```

저장:

```text
source_term_id = 35
target_term_id = 36
```

이를 통해 다음과 같은 역순 중복 저장을 방지한다.

```text
TCP → UDP
UDP → TCP
```


### 관계가 존재하는 용어의 삭제

다른 용어와 관계가 연결되어 있는 용어는 바로 삭제하지 않는다.

용어를 삭제하려면 먼저 해당 용어와 연결된 관계 데이터를 확인하고 정리한 뒤 삭제한다.

이를 통해 용어 삭제 과정에서 관계 데이터가 의도하지 않게 함께 사라지는 것을 방지한다.


## 사용자 데이터

### users

초기 버전의 사용자를 식별하고 사용자별 기본 학습 설정을 저장한다.

기본 구조:

```text
user_id
username
learning_scope
daily_new_limit
created_at
```

| 필드 | 역할 |
| --- | --- |
| `user_id` | 사용자 내부 식별자, Primary Key |
| `username` | 사용자가 입력하는 이름 |
| `learning_scope` | 현재 선택한 학습 범위 |
| `daily_new_limit` | 하루 신규 학습량 |
| `created_at` | 사용자 생성 시점 |

### learning_scope

사용자가 선택한 현재 학습 범위를 저장한다.

```text
1 = 필수
2 = 전체
```

신규 사용자가 아직 최초 학습 범위를 선택하지 않은 경우에는
`NULL`을 허용한다.

최종 사용자 정책과 신규 UI에서는 `1 / 2 / NULL`만 사용한다. 다만 현재 SQLAlchemy 모델의 CheckConstraint는 `1 / 2 / 3 / NULL`을 허용한다. 애플리케이션의 최종 정책과 물리 DB 모델의 허용 범위가 완전히 일치하지 않으며, 기존 값 3을 정리하고 제약조건을 좁히는 DB 마이그레이션은 별도 검토 대상이다.


### daily_new_limit

하루 신규 학습량을 저장한다.

- 기본값: `20`
- 최소값: `1`
- 최대값: 별도로 제한하지 않음

`daily_new_limit >= 1` 제약을 둔다.


## 사용자별 화면 설정

### user_display_settings

사용자별 화면 표시 설정을 저장한다.

사용자 한 명당 설정 행은 최대 한 건만 존재하며
`user_id`를 Primary Key이자 `users.user_id` Foreign Key로 사용한다.

기본 구조:

```text
user_id
field_visibility
font_key
font_scale_percent
updated_at
```

| 필드 | 역할 |
| --- | --- |
| `user_id` | 사용자 식별자, Primary Key / Foreign Key |
| `field_visibility` | 기본 단계 표시 규칙에 대한 사용자별 표시 여부 override |
| `font_key` | 선택한 프로젝트 내장 폰트 식별자 |
| `font_scale_percent` | 글자 크기 비율, 기본값 100 |
| `updated_at` | 마지막 설정 변경 시점 |

`field_visibility`는 SQLAlchemy `JSON` 컬럼이다. PostgreSQL JSONB가 아니라 JSON 타입을 사용한다. 실제 용어 내용을 저장하지 않는다.
예를 들어 IT 정의를 표시할지 여부 같은 선택만 저장하며,
실제 IT 정의 텍스트는 계속 `glossary.it_definition`에만 존재한다.

신규 용어의 최초 1단계 학습에는 이 사용자 설정을 적용하지 않는다.
해당 용어의 1단계를 완료한 뒤부터 사용자 설정을 적용할 수 있다.


## 사용자별 보상 해금

### user_unlocks

추가 폰트처럼 한 번 획득하면 계속 유지되어야 하는 UI 보상 해금 기록을 저장한다.

기본 구조:

```text
user_id
unlock_key
unlocked_at
```

`user_id + unlock_key` 조합을 Primary Key로 사용한다.

2단계 및 사용자별 화면 설정의 최초 해금 여부는 이 테이블에 저장하지 않는다.
해당 기능은 Review Log의 서로 다른 1단계 Good/Easy 완료 용어 수가 100개 이상인지 계산해 판정한다.

구체적인 보상 해금 조건은 애플리케이션 코드에서 관리하며,
데이터베이스에는 이미 획득한 보상의 결과만 기록한다.


## 사용자별 학습 상태

### user_term_progress

한 사용자와 하나의 용어에 대해 현재 학습 상태 한 건만 저장한다.

기본 구조:

```text
progress_id
user_id
term_id
learning_stage
fsrs_state
fsrs_step
fsrs_stability
fsrs_difficulty
due_at
last_reviewed_at
updated_at
```

| 필드 | 역할 |
| --- | --- |
| `progress_id` | 사용자별 용어 학습 상태 식별자 |
| `user_id` | 사용자 식별자 |
| `term_id` | 학습 용어 |
| `learning_stage` | 현재 학습 단계 |
| `fsrs_state` | 현재 FSRS 카드 상태 |
| `fsrs_step` | FSRS 내부 학습 단계 정보 |
| `fsrs_stability` | 현재 기억 안정도 |
| `fsrs_difficulty` | 현재 카드 난이도 |
| `due_at` | 다음 복습 예정 시점 |
| `last_reviewed_at` | 마지막 학습 시점 |
| `updated_at` | 현재 상태가 마지막으로 변경된 시점 |

`term_id`는 `glossary.term_id`를 참조한다.

`user_id`는 `users.user_id`를 참조한다.


### 사용자와 용어의 UNIQUE 제약

한 사용자가 같은 용어에 여러 개의 현재 상태를 가질 수 없도록 다음 조합에 UNIQUE 제약을 둔다.

```text
user_id + term_id
```


### 미학습 용어

아직 한 번도 학습하지 않은 용어의 `user_term_progress` 행은 미리 생성하지 않는다.

```text
user_term_progress 행 없음
→ 아직 학습하지 않은 용어
```

처음 학습 상태가 필요해지는 시점에 행을 생성한다.


### learning_stage

`learning_stage`에는 현재 용어의 학습 단계를 저장한다.

사용 값:

```text
1
2
3
```

구체적인 단계 전환 규칙은 `decisions.md`에서 관리한다.


### due_at

`due_at`에는 FSRS 처리 결과로 계산된 다음 복습 예정 시점을 저장한다.

구체적인 복습 대상 조회 및 출제 규칙은 `decisions.md`에서 관리한다.


### user_id

`user_term_progress`는 사용자 식별을 위해 `user_id`를 사용한다.

`user_id`는 `users.user_id`를 참조한다.

초기 버전에서는 사용자 이름 입력으로 기존 사용자를 조회하거나 새 사용자를 생성한 뒤,
해당 `user_id`를 현재 학습 세션에서 사용한다.

공개 서비스 단계의 실제 인증 방식은 추후 확정한다.


## 학습 기록

### review_logs

사용자가 입력한 학습 결과를 이벤트 단위로 저장한다.

기본 구조:

```text
review_id
progress_id
rating
learning_stage
reviewed_at
next_due_at
```

| 필드 | 역할 |
| --- | --- |
| `review_id` | 학습 기록 식별자 |
| `progress_id` | 사용자별 용어 학습 상태 참조 |
| `rating` | 입력된 학습 결과 |
| `learning_stage` | 평가 당시 학습 단계 |
| `reviewed_at` | 평가 시점 |
| `next_due_at` | 평가 처리 후 계산된 다음 복습 예정 시점 |

`progress_id`는 `user_term_progress.progress_id`를 참조한다.


### rating

현재 저장하는 평가값은 다음과 같다.

| 평가 | 저장 값 |
| --- | ---: |
| Again | `1` |
| Good | `3` |
| Easy | `4` |

평가 버튼의 UI 표현 및 처리 규칙은 `decisions.md`에서 관리한다.


### 학습 기록 보존

같은 용어에 여러 평가가 발생하더라도 각 평가 이벤트를 별도의 `review_logs` 행으로 저장한다.

`user_term_progress`는 현재 상태를 저장하고 `review_logs`는 실제로 발생한 과거 학습 이력을 저장한다.

Review Log는 이후 스케줄링 로직이 변경되더라도 과거의 원본 학습 기록을 유지할 수 있도록 보존한다.


## 최근 평가 수정 상태

### last_ratings

사용자가 가장 최근에 제출한 평가를 수정할 수 있도록 직전 학습 상태와 큐 정보를 보관하는 사용자별 스냅샷 참조 테이블이다.

실제 SQLAlchemy 모델 기준 구조:

```text
user_id
review_id
revision
snapshot
```

| 필드 | 자료형 및 제약 | 역할 |
| --- | --- | --- |
| `user_id` | Integer, Primary Key, users FK | 사용자별 최근 평가 스냅샷 식별 |
| `review_id` | Integer, NOT NULL, review_logs FK | 수정 대상 평가 기록 |
| `revision` | Integer, NOT NULL | 평가 수정 버전 |
| `snapshot` | JSON, NOT NULL | 수정 전 복원에 필요한 상태 |

`snapshot`은 Pydantic `RatingSnapshot` 구조를 JSON으로 저장한다.

- `progress`: 학습 단계, FSRS 상태·step·stability·difficulty, `due_at`, `last_reviewed_at`, `updated_at`
- `phase`: 당시 학습 단계가 신규 학습인지 복습인지
- `new_position`, `new_total`: 신규 큐 위치와 전체 수량
- `due_override`: 세션 큐에서 사용한 임시 복습 시점 조정
- `promoted`: 해금 시 승격된 학습 상태 목록
- `unlock_keys`: 평가 처리로 추가된 해금 키

이 테이블은 사용자별 가장 최근 평가를 되돌리거나 수정하는 데 필요한 스냅샷을 보관한다. 전체 평가 이력의 원본은 계속 `review_logs`이며, `last_ratings`가 Review Log를 대체하지 않는다.

## 주요 제약조건

| 대상 | 제약 |
| --- | --- |
| `glossary.term_id` | Primary Key |
| `glossary.category_id` | `categories` 참조 |
| `glossary.priority_level` | CheckConstraint: `1 / 2 / 3` 허용. 최종 사용자 원장 정책은 `1 / 2` |
| `glossary.learning_order` | 기본 학습 순서를 나타내며 중복되지 않음 |
| `users.user_id` | Primary Key |
| `users.learning_scope` | CheckConstraint: `NULL / 1 / 2 / 3` 허용. 최종 UI 정책은 `NULL / 1 / 2` |
| `users.username` | `lower(username)` 기반 Unique Index로 대소문자 무시 중복 방지 |
| `term_tags` | 동일한 `term_id + tag_id` 중복 금지 |
| `glossary_links` | 동일한 `source_term_id + target_term_id + relation_type_id` 중복 금지 |
| `glossary_links` | 자기 자신과 관계 생성 금지 |
| 양방향 관계 | 작은 `term_id`를 `source_term_id`로 저장 |
| 관계가 있는 용어 | 관계 데이터 정리 후 삭제 |
| `user_term_progress` | `user_id + term_id` UNIQUE, learning_stage `1 / 2 / 3` |
| `user_display_settings` | user_id PK/FK, font_scale_percent > 0 |
| `user_unlocks` | `user_id + unlock_key` 복합 Primary Key |
| `review_logs` | rating `1 / 3 / 4`, learning_stage `1 / 2 / 3` |
| `last_ratings` | user_id Primary Key, review_id FK, snapshot JSON NOT NULL |
| 미학습 용어 | `user_term_progress` 행을 미리 생성하지 않음 |
| `review_logs` | 학습 결과 이벤트를 각각 저장 |
| `last_ratings` | 사용자별 가장 최근 평가 수정용 스냅샷 |


## 데이터별 역할

| 데이터 | 역할 |
| --- | --- |
| `users` | 사용자 식별 정보 |
| `user_display_settings` | 사용자별 화면 표시·폰트·글자 크기 설정 |
| `user_unlocks` | 사용자가 획득한 지속형 UI 보상 해금 기록 |
| `glossary` | 용어 자체의 학습 정보 |
| `categories` | 용어의 분류 |
| `tags` | 학습 영역과 관련 주제 |
| `term_tags` | 용어와 태그의 다대다 연결 |
| `relation_types` | 관계 유형과 방향성 |
| `glossary_links` | 실제 용어 간 관계 |
| `user_term_progress` | 사용자별 용어의 현재 학습 상태 |
| `review_logs` | 사용자의 과거 학습 기록 |
| `static/` | 초기 미디어 파일 저장 위치 |


## 아직 확정하지 않은 데이터 구조

다음 항목은 구현 또는 관련 기능 확정 시 결정한다.

- 공개 서비스 단계의 실제 사용자 인증 구조
- PostgreSQL 운영 DB에서 실제 생성된 JSON 타입 및 마이그레이션 이력
- 최종 사용자 정책의 priority_level / learning_scope 허용 범위(1·2)와 현재 모델 CheckConstraint의 1·2·3 허용 범위 차이 해소
