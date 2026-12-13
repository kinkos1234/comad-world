---
name: comad-sdd
description: "기능의 명세, 완료기준, 구현 계획과 검증 증거를 연결한다. 여러 완료기준이 있는 복합 기능 개발이나 SDD 요청에 사용한다."
---

# comad-sdd

Turn a multi-criterion feature into a closed loop of specification, implementation, and observed acceptance.

## 1. Frontier-Lean Scope Gate (`Laziness Protocol`)
- **The best spec is code for small edits**: For single-file edits, obvious bug fixes, or self-contained local changes, skip `.comad/sdd/` document creation altogether and prove correctness directly through minimal code and behavioral tests (`sequence-verifiable-units`).
- **Use SDD documents only when warranted**: Create `.comad/sdd/<feature>/spec.md`, `plan.md`, and `evidence.md` only when a feature spans multiple acceptance criteria, crosses module boundaries, or modifies irreversible contracts (money, schema, authorization, external APIs).

## 2. Specification & Data-First Plan
- **Data shape first (`Model the Domain`)**: Define core data structures, types, and single state ownership before writing control flow. For money, schema, or authorization changes, verify permitted, denied, and boundary cases upfront.
- **Observable criteria**: State purpose, boundaries, assumptions, and 3–7 concrete acceptance criteria mapped to an executable command, test, or browser interaction. Preserve user-accepted requirements when refining the plan.
- **Throughput Checkpoint**: When considering parallel execution (`comad-parallel`), state 1) blocking prerequisites, 2) independent work streams, 3) shared mutable state separation, and 4) smallest verifiable units.

## 3. Implementation & Verification
- Implement and record each applicable criterion as `PASS`, `FAIL`, or `NOT_RUN` with real execution output. A failed criterion returns to implementation; unresolved product decisions remain explicit.
- Link `comad-qa-evidence` or `comad-second-opinion` only when high-risk boundaries or user instructions call for them, and `comad-handoff` when transferring work across sessions or clients.
