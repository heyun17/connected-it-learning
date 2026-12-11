# 서비스 이식

## 적용 위치

저장소의 기본 브랜치에서 `backend/server/routes/pages.py`, `routes/api.py`, `schemas/learning.py`, 해당 템플릿과 브라우저 스크립트를 읽어 매핑했다. 실제 템플릿과 스크립트에 아래 디자인을 적용한다. 시안의 내부 화면은 하나의 HTML에서 해시로 화면을 바꾸지만 서비스는 서버 경로별 템플릿으로 로그인과 범위를 확인한다.

| 화면 | 현재 경로와 파일 | 연결과 이식 시 확인할 사항 |
| --- | --- | --- |
| 대문 | `/`, `templates/login.html`, `static/js/login.js` | `connected-it-landing-editorial-v16.html`의 마크업을 기본 대문으로 적용하고 `#login-form`, `#username`, `#login-status` 훅을 유지한다. `POST /api/session/login` 요청은 `{username}`. 성공 후 `/home`으로 이동하고, 범위가 없으면 기존 서버 라우트가 `/scope`로 보낸다. 시안의 제출 이벤트는 실제 `login.js` 연결로 교체하고 기존 세션과 리다이렉트를 유지 |
| 최초 범위 | `/scope`, `templates/scope.html`, `static/js/scope.js` | `learning-scope-final-v12.html`의 마크업과 스타일을 사용. `scope_counts`의 실제 용어 수로 표시. 필수 1, 전체 2. 서비스의 `#scope-grid`와 `#scope-status` 연결 지점을 이식 후에도 유지하고, 기존 초기 신규량과 `PUT /api/settings` 흐름을 유지한다. ZIP의 독립 HTML에서는 필수를 기본 선택하고, 제출 시 선택값과 함께 내부 HTML의 홈으로 이동한다. 서비스에서는 기존 API에 저장 성공한 뒤 `/home`으로 이동한다 |
| 홈 | `/home`, `templates/home.html` | `summary`와 `study_button_label`을 사용해 상태와 버튼 렌더링. 버튼은 `/learn` 이동을 유지. 신규·복습 숫자를 동시에 노출하려면 현재 서버 요약의 `remaining_count` 한 값을 둘로 분해하지 말고 기존 집계에서 실제 두 값을 제공 |
| 학습 | `/learn`, `templates/learning.html`, `static/js/learning.js` | 단계, 앞·뒷면, 읽기/듣기, 재평가, 완료 DOM 훅을 유지. `#answer-area`, `#stage-content`, `#rating-area`, `#previous-card-button`, `#completion-card` 등에 v52 레이아웃을 적용. 하나의 버튼 또는 이벤트를 중복 연결하지 않음 |
| 통계 | `/stats`, `templates/stats.html` | 현재 서버의 `counts`와 최근 이력 `history` 연결. 시안의 12주·기간별 통계, 복습 예정, 기억 상태와 오늘 인증 카드에 필요한 전체 집계는 현 조회 범위를 넘어설 수 있음. 실제 집계가 연결된 항목을 표시하고 미연결 항목은 별도 상태 처리 |
| 설정 | `/settings`, `templates/settings.html`, `static/js/settings.js` 및 기존 화면 설정 UI | 학습 범위·신규량은 서버 초기값과 `PUT /api/settings`. 폰트·글자 크기·표시 필드는 `GET/PUT /api/display-settings`. 사용자의 `available_fonts`, `unlocked`와 저장 결과에 맞춰 탭과 잠금 상태 렌더링 |
| 인증샷 | `/stats`에서 진입하는 v52 `#shot` 참조 | 시안의 `#poster-source`에서 독립 렌더러와 Canvas PNG 출력 부분을 사용. 서버에 독립 인증샷 라우트가 있다고 가정하지 않는다. 서울 학습일·연속 학습일·오늘/누적 학습 수와 연결 용어·관계 설명을 전달 |
| 이벤트 | v52 `#event`, `#event-float`, 완료 트리 영역 참조 | 확인한 서버 라우트에 이벤트 저장 계약이 없다. 기간과 오너먼트 획득·장착은 v52 시각 기준과 별도로 실제 데이터 계약이 있어야 운영할 수 있다. 데모 날짜는 2026-12-10~31 |

## API 경계

| 기능 | 이미 사용 중인 계약 |
| --- | --- |
| 로그인 / 세션 / 로그아웃 | `POST /api/session/login`, `GET /api/session`, `POST /api/session/logout`. 현재 페이지 가드와 쿠키를 사용 |
| 학습 설정 | `PUT /api/settings`의 `learning_scope`, `daily_new_limit`. 현재 서버와 UI는 신규량 1 이상을 요구한다. v52의 0 입력 허용은 시안에만 해당 |
| 카드 / 평가 | `GET /api/learning/current`, `POST /api/learning/rate`. 다시/보통/쉬움은 1/3/4. 기존 `term_id`, `expected_review_id`, `expected_rating_revision` 처리 유지 |
| 이전 평가 수정 | `GET/PUT /api/learning/rating/{review_id}`. 수정 요청은 `rating`, `revision`. 409에서 기존 스크립트처럼 현재 상태를 다시 읽고, 같은 변경이 중복 제출되지 않도록 한다 |
| 화면 설정 | `GET/PUT /api/display-settings`. 응답의 `unlocked`, `available_fonts`, `field_visibility`, `font_key`, `font_scale_percent`에 맞춰 UI를 표시. 제목·아트·사이드바와 학습 카드의 글자 크기 조절은 분리 |
| 발음 / 상세 데이터 | 카드의 `pronunciation_audio`, `full_name_pronunciation_audio` 및 현재 스크립트의 단계별 재생을 사용. 실제 콘텐츠의 이미지·오디오 URL은 기존 서버에서 가져온다. 용어·관계 경로는 `/api/glossary` 계열을 유지 |

## 구현 순서와 검증

1. `backend/server/templates/`에서 페이지별 제목과 사용자에게 보이는 마크업에 디자인을 이식한다. 공통 CSS를 `backend/server/static/css/`에 두고 대문·내부 스타일의 적용 범위를 나눈다. 기존 `/static` 경로와 Jinja 렌더링을 사용한다.
2. 기존 DOM ID, `data-*`, aria 속성, URL, 브라우저 핸들러를 보존한다. 시안의 샘플 카드, 브라우저 저장소, 해시 라우팅, 고정 집계는 화면 검토용이다. 이름·학습 텍스트와 데이터는 Jinja 자동 이스케이프 또는 `textContent`를 거친다. 기록과 FSRS는 서버를 기준으로 유지한다.
3. 폰트·차트·인증 출력은 [리소스 문서](ASSETS.md)를 참고한다. 인증샷용 로컬 폰트 로드 완료 후 Canvas를 그려 한글 글리프와 내보내기 크기를 확인한다. 이벤트나 추가 통계의 실데이터가 준비되면 기간과 사용자별 격리를 검증한다.
4. 로컬 서비스에서 첫 로그인→범위 선택→홈, 기존 사용자 로그인, 로그아웃·세션 만료를 확인한다. 신규→복습 순서, 새로고침 후 이어하기, 발음 유무, 다시·보통·쉬움, 이전 평가 수정 409, 완료와 해금, 설정 저장 및 다음 화면 반영을 회귀 확인한다.
5. Editorial v16 대문과 내부 화면을 PC·모바일에서 검증한다. 먼저 이름 입력 및 키보드 제출, 학습 앞·뒷면, 남은 카드 없음, 통계 0건과 정상 데이터, 인증 PNG, 설정 잠금 및 저장 오류를 확인한다. 통계와 인증 날짜는 서버의 서울 학습일 기준으로 비교한다.

서버 매핑 근거는 아래 GitHub 기본 브랜치 파일을 읽어 확인했다. ZIP 미리보기의 동작 검증과 실제 FastAPI·DB 연동 검증은 각각 수행한다.

- [페이지 경로](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/routes/pages.py) · [API 경로](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/routes/api.py) · [요청·응답 스키마](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/schemas/learning.py)
- [로그인 스크립트](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/static/js/login.js) · [학습 스크립트](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/static/js/learning.js) · [설정 스크립트](https://github.com/heyun17/connected-it-learning/blob/main/backend/server/static/js/settings.js)
