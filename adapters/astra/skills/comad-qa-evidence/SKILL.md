---
name: comad-qa-evidence
description: "실행한 테스트와 사용자 동작 검증을 기록한다. 명시적 QA 증거 요청, 세션 인계, 고위험 변경 검증에 사용한다."
---

# comad-qa-evidence

Prove behavior through observable execution, not ceremonial paperwork. For routine local edits, report the actual command, test, or render output directly in your response without writing `.qa-evidence.json` into the repository. Create or update `.qa-evidence.json` only for high-risk changes (money, authorization, schema, core architecture), cross-session handoffs, or explicit user/CI validator requests.

When writing `.qa-evidence.json`, first inspect the project's existing schema, validator, and test commands so unrelated evidence is preserved. If no project schema exists, write a concise versioned record containing scope, repository revision, timestamp, checks, artifacts, limitations, and verdict; never claim compatibility with an absent validator.

Each check records the exact command or UI interaction, result (`PASS`, `FAIL`, or `NOT_RUN`), and observed output. Report real test counts only when reported by the runner; missing dependencies or unavailable environments are `NOT_RUN`, never `PASS`. Invalidate affected checks whenever underlying files change.

Match verification depth to behavioral risk: compilation checks syntax, UI changes require actual rendering and interaction, and authorization changes require both allowed and denied paths. When `.agents/skills/verify-<app>/SKILL.md` exists, run its runtime verification flow (or generate one via `comad-verify-gen` for repeatedly verified apps).
