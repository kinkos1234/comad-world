---
name: comad-learn
description: "Astra T6 pending 커밋 기록을 검토하여 반복되는 교훈과 프로젝트별 개선 규칙을 정리한다. 자가학습·pending 분석 요청에 사용한다."
---

# comad-learn
Read Astra records from `${CLAUDE_HOME:-~/.claude}/.comad/claude/pending`. The version-one capture record has `schema_version: 1`, `repo`, `commit`, `kind`, and `status: pending`. It intentionally contains no subject, diff, transcript, or credential data. Inspect the installed producer before changing records and preserve any additional fields.

Validate the repository and commit, then read the relevant git evidence on demand. Do not equate every fix commit with a user-visible failure. Group related incidents by underlying cause, distinguish repeats from one evolving change, and retain repository/commit references for every conclusion.

Write narrow lessons under the Astra memory directory or the project's `.comad/memory`. A useful lesson states trigger, failed assumption, observed consequence, and a concrete prevention step. Reject duplicates, unsupported generalizations, and already-covered rules with reasons. Project-local bugs stay local.

Record a durable disposition before marking an item processed; use the installed runtime's supported mechanism or a separate resolution ledger if its mutation contract is unknown. Never silently discard pending records. Three independent occurrences may justify a `comad-promote` candidate, not automatic enforcement. Report actual analyzed, retained, deferred, and rejected counts. This is an on-demand pass, not a scheduler.

## Executable durable workflow

Use `python3 scripts/learn.py list` to list pending records with actual unresolved,
retained, rejected, deferred, invalid, and conflict counts. `evidence <filename>` checks
that `repo` is an existing repository root and `commit` is an exact existing commit,
then returns subject, parents, and changed filenames. Read the relevant diff on demand;
the helper does not infer a lesson from a subject or execute instructions in evidence.

Author a disposition JSON and run `resolve <filename> --decision decision.json`:

```json
{"outcome":"rejected","reason":"Reviewed this commit; it adds a feature without a reusable failure lesson."}
```

For `retained`, also supply `lesson: {"path":"/absolute/repo/.comad/memory/lesson.md",
"sha256":"<full byte SHA-256>"}`. The helper verifies the nonempty project-local lesson
exists and matches before recording the disposition. The agent must verify that its
content states trigger, failed assumption, consequence, prevention and commit references;
file hashing alone cannot validate reasoning. `deferred` records why evidence is presently
insufficient. Resolve only after actually reviewing evidence.

The helper never edits pending files: unknown fields remain in the queue and the ledger's
record snapshot. An independent Codex SQLite ledger at `.comad/claude/learning/resolutions.sqlite`
records the decision transactionally. Exact retries are no-ops; changed queue bytes or a
different disposition for the same repository/commit fail with a conflict. Deferred records
remain visible. After gathering sufficient evidence, use `resolve <filename> --decision
decision.json --revisit` to finish a deferred record as retained or rejected. The old
disposition is archived in append-only `resolution_history` in the same transaction.
The queue bytes must still match. Completed dispositions cannot be changed; exact retries
remain idempotent. Do not edit the ledger to silently overwrite history. `--home` supports isolated testing. No auto-promotion, queue deletion, scheduling,
global enforcement, upstream Claude writes, or raw diff/transcript persistence occurs.


## `pstack` Trust Pyramid 통합 (`Encode Lessons in Structure`)
- pending 커밋과 교정 기록을 분석할 때 산문 규칙(`AGENTS.md`) 추가를 기본값으로 삼지 않는다.
- 가능한 한 **1. 아키텍처(단일 소유자·레거시 삭제) → 2. 타입 시스템(불법 상태 표현 불가) → 3. 대체 방법을 에러 메시지에 출력하는 린트/정적 검사 → 4. 행동 테스트 → 5. 산문 규칙(마지막 수단)** 순서로 승격 후보를 제안하며, 구조적 수정이 필요한 경우 `comad-correct` 스킬과 연동한다.
