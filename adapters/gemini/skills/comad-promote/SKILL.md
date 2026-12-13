---
name: comad-promote
description: "반복 교훈을 좁은 실행 규칙이나 검증 가드로 승격한다. HARD 승격·패턴 승격·가드 생성 요청에 사용한다."
---

# comad-promote
Start from evidence-backed lessons, usually at least three independent occurrences of the same failure mechanism. Check existing instructions and guards before proposing another. A stronger rule is useful only if it prevents the observed problem with acceptable false positives.

Define the exact trigger, affected paths, expected behavior, and non-target examples. Prefer a local test or narrow project rule over a global blocking hook when either solves the problem. Build and exercise a concrete candidate in the workspace, including the original failure and legitimate neighboring operations. Count both detected failures and false positives.

Treat runtime hooks as defense in depth rather than a shell security boundary. Do not infer authorization from arbitrary text, write generic approval marker files, or port unsupported hook event names. Verify the currently supported runtime contract before wiring enforcement.

Use authorization already present in the conversation and respect filesystem approval boundaries. A draft request produces a draft; an authorized installation can proceed once validated. Keep rollback information and preserve existing configuration. Report the trigger, tested cases, installation status, and remaining limitations without inventing an extra approval ritual.


## `pstack` Trust Pyramid 승격 원칙
- 반복된 실수(Seen ≥ 2~3)를 승격할 때 임의의 문자열/정규식 블로킹 훅보다 **코드베이스 내부의 아키텍처·타입·린트·행동 테스트**를 우선한다.
- 새 검증 가드는 반드시 **실제 과거 실패 사례에서 실패함을 먼저 증명(Prove It Fails)**한 뒤 정상 이웃 명령에서 오탐(False Positive)이 없음을 확인한다.
