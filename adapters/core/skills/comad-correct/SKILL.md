---
name: comad-correct
description: "반복되는 에이전트 실수나 사용자 교정을 발굴해 Trust Pyramid의 가장 높은 구조적 계층(아키텍처 → 타입 → 대안을 알려주는 린트 → 행동 테스트 → 마지막에 규칙 표)으로 원천 차단한다."
---

# Comad Correct (`pstack` `/correct` × The Trust Pyramid)

> "Stop fixing agents in `AGENTS.md`. If the fix is structural, only use the structural fix. The instruction is the symptom."

모든 기여자가 **"방금 연 파일만 보고, 가장 가까운 예시를 복사하며, 컴파일되는 최단 경로를 택하는 에이전트"**라고 가정하고 저장소를 설계한다.

## 1. 실수 클래스(Mistake Classes) 발굴
- 최근 `fix:`/`revert:` 커밋, `~/.gemini/{{COMAD_STATE_REL}}/pending/` 기록, PR 리뷰 코멘트, `AGENTS.md`/규칙 파일, 코드 내 우회 주석을 스캔해 **2회 이상 반복된 실수 패턴**을 클래스별로 묶는다.

## 2. 작동하는 가장 높은 계층에서 차단 (The Trust Pyramid)
각 실수 클래스에 대해 위에서부터 순서대로 적용 가능한 가장 높은 계층을 선택한다:

1. **Level 1 — Architecture (`Eliminate with Architecture`)**:
   - 상태당 단일 소유자(Single Owner)와 작업당 단일 공식 경로를 부여한다.
   - 잘못된 import가 아예 실패하도록 내부 모듈을 숨기고, 에이전트가 복사할 만한 레거시 API나 죽은 코드는 즉시 삭제한다.
2. **Level 2 — Types (`Enforce with Types`)**:
   - 잘못된 상태가 컴파일되지 않도록 타입(Branded types, Discriminated unions, 경계 파서)으로 강제한다.
3. **Level 3 — Deterministic Lint / Check (`Error Names the Fix`)**:
   - 타입으로 막을 수 없으면 **에러 메시지에 대신 사용해야 할 정확한 파일·타입·함수를 명시**하는 커스텀 린트, AST 검사, 또는 CI 스크립트를 추가한다. 기존 코드에 이미 퍼져 있다면 신규 추가분만 실패하도록 ratcheting한다.
4. **Level 4 — Behavioral Test (`Test Behavior, Not Implementation`)**:
   - 사용자 관찰 동작이 깨질 때 실패하고 내부 리팩터링에는 깨지지 않는 테스트를 작성한다.
5. **Level 5 — Prose Rule & Enforcement Table (`Docs Last`)**:
   - 판단이 필요한 영역만 `AGENTS.md`에 기록하고, 반드시 아래 **규칙 ↔ 강제 수단(Enforcer) 대응표**에 등록한다. 이미 산문 규칙이 있었는데도 실수가 재발했다면 이번 변경에서 반드시 Level 1~4로 격상하고 산문 규칙을 대체한다.

## 3. 증명 (Prove It Fails on a Real Past Mistake)
- 새로 만든 타입/린트/테스트를 **실제 과거 실수 사례(또는 재현 스크래치)에 적용해 정확히 실패하는지 실측**한 뒤 정상 코드에서 통과함을 확인한다.

## 4. 보고 형식
- 발굴한 실수 클래스와 근거(커밋/파일)
- 선택한 Trust Pyramid 계층(1~5)과 상위 계층을 쓰지 못한 이유
- 과거 실수 재현 시 실패 출력 및 수정 후 통과 출력
- 갱신된 `Rule ↔ Enforcer` 테이블 항목
