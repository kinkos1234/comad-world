---
name: comad-verify-gen
description: "저장소를 분석해 앱을 실제 사용자처럼 구동·검증하는 프로젝트 전용 스킬(.agents/skills/verify-<app>/)과 Feature Map을 생성하거나, 동시성·상태머신·재시도 로직의 형식 검증(TLA+/속성 테스트/Statechart)을 구축한다."
---

# Comad Verification Generator (`pstack` Runtime & Formal Verification)

Lauren Tan의 *"All Code Is Slop (Except Mine)"* 핵심 전략: **토큰을 끝없는 AI 코드 리뷰 대신 결정론적 런타임 검증과 형식 검증에 투자한다.**

## 모드 A: 프로젝트 런타임 검증 스킬 생성 (`verify-<app>`)

사용자가 아니라 **저장소를 인터뷰**하여 다음 에이전트가 즉시 실행할 수 있는 `.agents/skills/verify-<app>/SKILL.md`와 `features/` 맵을 생성한다.

1. **저장소 인터뷰 (코드에서 직접 파악)**:
   - **Surface**: 웹 UI, CLI/TUI, 데스크톱, API, 모바일 중 무엇인가?
   - **Run**: 로컬 실행 명령(package.json, Makefile, docker-compose), 포트, 환경변수, 시드 데이터는 무엇인가?
   - **Drive**: 기존 하네스(Playwright/Cypress, pytest, curl, PTY) 또는 제미나이 `browser` 서브에이전트/CDP 중 무엇으로 구동할 것인가?
   - **Observe & Isolate**: 어떤 증거(스크린샷, 응답 본문, DB 상태, 종료 코드)를 캡처하며, 두 인스턴스를 병렬 격리 실행할 수 있는가?
2. **스킬 및 Feature Map 작성**:
   - `.agents/skills/verify-<app>/SKILL.md`에 플레이스홀더 없이 실제 명령으로 **Launch · Doctor · Drive · Evidence · Cleanup · Helpers** 6개 섹션을 작성한다.
   - `.agents/skills/verify-<app>/features/README.md`와 주요 기능 3~5개의 파일(`Sub-features`, `How to get to it (user POV)`, `Driving it with <harness>`, `Gotchas`)을 [feature-map-example](references/feature-map-example/README.md) 형태로 작성한다.
3. **인계 전 엔드투엔드 증명 (Prove the Generated Skill)**:
   - 생성한 스킬의 지시대로 **Launch → Doctor → 최소 1개 Feature 구동 → Evidence 캡처 → Cleanup**을 직접 1회 실행한다.
   - Cleanup 후에도 캡처한 증거 파일이 살아남고 프로세스/포트가 깨끗이 정리되었는지 확인한다. 실행해 보지 않은 검증 스킬은 초안일 뿐 납품물이 아니다.
4. **드리프트 유지보수 (`maintain`)**: 앱이 변경된 뒤에는 기능별 소스 대조 + 1회 라이브 패스를 돌려 `clean` | `changed` | `blocked`로 Feature Map을 최신화한다.

## 모드 B: 형식 검증 및 상태차트 (`Formal Verification` & `Statechart`)

단위 테스트가 닿지 못하는 경쟁 상태(Race), 중복 재시도, 락 만료, 순서 역전, 파서 불변식 등 버그 비용이 큰 핵심 로직을 검증한다.

1. **질문에 맞는 도구 선택**:
   - 이벤트 순서/동시성 불변식 → 모델 체커(**TLA+ / PlusCal** 기본) 또는 상태 공간 탐색 스크립트
   - 모든 입력 범위의 코드 속성 → Property-based testing(Hypothesis, fast-check) 또는 SMT 검증기
2. **실패 가능성 증명 (Able to Fail)**:
   - 실패하는 것을 본 적 없는 검증은 아무것도 증명하지 못한다. 실제 코드나 모델의 가드를 하나 제거한 스크래치 변형에서 검증이 **반례(Counterexample)를 잡아내며 실패함**을 먼저 확인한 뒤 원복한다.
3. **시각적 상태차트 (`Statechart`)**:
   - TLA+ 또는 상태 모델의 전이와 불변식 위반 최단 경로를 사용자 관점의 **Mermaid `stateDiagram-v2`**로 렌더링하고, 각 반례 경로를 실제 코드에서도 재현해 모델링 오류와 실제 버그를 구분한다.
   - 검증 범위, 바운드, 동기화된 커밋 SHA(`sync_commit`)를 스킬에 기록해 이후 코드 변경 시 드리프트를 즉시 감지하게 한다.
