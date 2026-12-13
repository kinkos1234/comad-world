# Astra Comad 구현·검증 보고서

2026-09-10. 유지보수 소스: `~/Programmer/01-comad/comad-world/adapters/astra`. 전역 설치: `~/.codex`.

## 완료 범위

| 기능 | Astra 구현 | 확인한 범위 |
|---|---|---|
| 브랜드 제작 통합 | comad-brand-factory: 공통 브랜드 방향, 개별 제작 스킬 연결, 검수된 파일 해시에 결합된 ZIP·manifest | 임시 자산 패키징, 검수 후 파일 변경 거부, 결정적 ZIP, symlink 외부 쓰기 차단 |
| 전략 분석 | comad-foresight: 10개 관점, 근거와 해석 분리, 검증 가능한 자료 부록 | 보고서 근거 계약·참조 검증 |
| 사진 | comad-photo: 현재 native imagegen 편집, 원본 보존·변형 비교·필요한 일괄 작업 | 도구와 스킬 연결 검증; 실제 사용자 사진 보정 품질 비교는 미실시 |
| 음원 | comad-sound: 기존 카탈로그 읽기 전용 검색, Codex 전용 등록, 출처·권리·해시·길이 | 원본 카탈로그 조회, WAV 측정·등록/필터·SQL 문자열·외부 DB 변경 거부. 음악 생성 서비스는 제공하지 않음 |
| PR 리뷰 | comad-pr-review: 정확한 base/head 근거, Astra 리뷰, 구조화된 로컬 보고서, 원자적 완료 기록 | SHA 변경 거부·중단 재시도·실제 4개 저장소 읽기 |
| CI 힐러 | comad-ci-healer: 실패 수집·분류, 시도 제한·만료 claim 복구, 실패 SHA의 격리 worktree 준비, 네이티브 수정 절차 | mock 기반 실패 로그·동시 claim·재시도·head 테스트 및 실제 저장소 조회. 자동 모드는 로컬 원인 보고서만 생성 |
| 기억 | FTS 검색 + 출처 해시/인용을 검증한 fact·관계 import/trace/traverse + 선택적 로컬 임베딩 | 실제 Codex 제약 2개 등록·의미 검색, 기존 KB 388개/임베딩388개 조회, 변경된 출처 제외 |
| dream | 동일 중복·색인 자동 정리, Astra 의미 병합·압축, 검증 백업·원문 보관·충돌 복구 | 동시 수정 충돌·복구·공백/위키 링크·압축 원문 보존·Stop 연결 테스트 |
| 학습 | 불변 pending + 내구성 있는 resolution ledger, 보류 항목 재검토/이력, 프로젝트 교훈 | 원자적·중복 안전 처리·보류 후 완료 전이. 실제 pending은 0개 |
| 자동 운영 | 네이티브 heartbeat 하나로 PR·CI 감시와 주간 learn/evolve/foresight | 앱 ACTIVE 등록 및 수집 첫 실행. 이후 예약 시각의 실행은 아직 관측하지 않음 |
| 설치·진단 | 27개 스킬, 생성된 bytecode를 구분하는 설치 비교/복구, 상태 도구, 예시 링크를 제외하는 참조 검사 | 구조 검증 27/27, 스크립트 도움말 11/11, 통합 테스트 80/80, doctor 차이 0 |

기존 sdd/taste/image/pptx/motion/infographic/app-prototype/parallel/handoff/qa/second-opinion/recall/init/promote/sync도 유지한다. 기존 미디어 도구가 실제 제작을 맡으며, 모든 산출물 유형을 실사용 작업으로 제작해 품질을 비교한 것은 아니다.

## 자동화 범위

사용자가 지정한 범위: 기존 Claude 대상 네 저장소를 사용하고 로컬 보고서만 자동 생성.

- kinkos1234/one-k-web
- kinkos1234/thegongsi
- kinkos1234/VidGuide
- kinkos1234/comad-world

앱 자동화 `comad-pr-ci` / **Comad 자동 감시·주간 학습**, 15분 간격. 매회 PR 최대2개·CI 최대2개. 주간 점검은 월요일 오전9시 이후 처음 실행 가능한 시점에 한 번 완료하고, 실패하면 완료 마커를 남기지 않는다. 처음 점검은 2026-09-10 실행: 새 PR0, 최근 CI실패0, 미해결 학습0. 보고서와 체크포인트는 Codex 전용 state에 있다.

GitHub 게시·댓글·push·PR 생성·재실행·배포·Discord 알림·소스 자동 수정은 활성화하지 않았다. 기존 Claude 자동화나 상태도 변경하지 않았다. CLI helper는 외부 게시를 수행하지 않으며, 이후 사용자가 게시를 요청하면 native 도구를 통해 별도로 수행한다.

## 실행 환경에서 발견한 문제와 해결

PATH의 Codex CLI0.147.0은 Astra 요청을 서버에서 거절했다. npm 공식 패키지를0.154.0으로 업데이트한 뒤 동일한 Astra 요청이 성공했고 Stop handler 호출이 관측됐다. `cli-hook-probe.json`과 `cli-hook-probe-updated.json`에 전후 증거가 있다. 모델을 낮춰 우회하지 않았다. CLI 복구가 필요하면 이전 설치 버전은0.147.0이다.

기본 config에는 hook 신뢰 기록이 없고 astra 프로필에는2개가 있었다. 신뢰값을 복사하거나 우회 옵션을 사용하지 않았다. 데스크톱 자동 훅은 기본 설정에서 `/hooks`로 검토하고 새 앱 세션에서 확인해야 한다. 전역 AGENTS의 메모리 연결/작성 후 정리 및 앱 예약 실행은 별도의 경로이다. 실제 앱 hook dispatch는 완료로 표시하지 않는다.

## 독립 검토

브랜드 scaffold symlink 외부 쓰기, PR 완료 마커의 중단 안전성, CI poll/claim 재시도 한도 불일치·만료 claim 복구, 학습 deferred 영구 정체, 로컬 임베딩 HTTP redirect/proxy, bytecode로 인한 rollback 오탐을 수정하고 회귀 검증했다.

Dream 디렉터리 잠금은 Dream 프로세스끼리 협력한다. 외부 편집기가 해시 확인과 파일 교체 사이에 쓰는 경우까지 원자적으로 막지는 못하므로 같은 메모리의 동시 수동 편집은 피한다.

## 증거와 성능 주장

`full-verification.json`, `full-skill-validation.json`, `dream-verification.json`, `.qa-evidence.json`에 결과를 기록했다. Claude 메모리 원문 해시 변화는0건이다. 실제 작업 품질이 Claude보다 우수하다는 A/B 검증은 하지 않았으며 임의의 품질 점수도 만들지 않는다. 개선은 확인된 누락 기능, 출처 검증, 재시도·복구, 작업 범위와 native Astra 실행 경로에 근거한다.
