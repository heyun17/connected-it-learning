# Connected IT Learning 화면 디자인 기준

| 화면 | 디자인 기준 |
| --- | --- |
| 기본 대문 `/` | Editorial v16. 중앙 로그인과 하단 학습 예시 세 칸 |
| 최초 학습 범위 `/scope` | Learning Scope v12. 필수·전체를 고르고 저장이 성공하면 홈으로 이동 |
| 내부 화면 | Interior v52. 홈, 학습, 통계, 인증샷, 이벤트, 설정 |

대문 첫 카드에는 Linux 이름의 유래와 커널이라는 기본 설명을 담는다. 화면 높이가 낮은 PC에서는 로그인 아래 여백을 줄이고, 폭이 좁으면 하단 세 칸을 세로로 배치한다.

## 이식 기준

디자인 인계 파일은 `connected-it-learning-design-handoff-v4.zip`이다. 기존 FastAPI 로그인과 세션, 범위 저장, 학습·복습 API를 유지하면서 화면을 적용한다.

ZIP에서 확인한 범위는 PC·모바일 표시와 범위 선택 후 홈 이동이다. 실제 서비스에서는 로그인, 범위 저장, 학습·복습과 설정 저장을 다시 확인한다.

## 관련 문서

- [기능 명세](../feature-spec.md)
- [인증 카드 참고 시안](connected-it-learning-poster-shuffle-v8.html)
