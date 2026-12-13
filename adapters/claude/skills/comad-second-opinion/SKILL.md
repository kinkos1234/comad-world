---
name: comad-second-opinion
description: "구현 또는 명세를 작성자 맥락 없이 적대적 실행 증명으로 독립 검토한다. 2차 리뷰·고위험 변경 검증에 사용한다."
---

# comad-second-opinion

Obtain one bounded, independent adversarial review of the proposed change. Establish the base revision, changed files, user requirements, and checks already executed. One focused reviewer is the default; add extra review lenses only for distinct high-consequence risks (authorization, money, schema migration).

## Execution-Proven Adversarial Review (`/interrogate`)
- Spawn a read-only reviewer (`nexus-reviewer` / `reviewer`) in a **fresh context** without the implementer's conversation history, rationale, or desired verdict. Pass only requirements, base revision, and diff/file pointers using the active client's top reasoning tier.
- **Adopt only defects proven by execution**: The reviewer must try to break the change and report findings backed by a failing test, reproduction command, or concrete broken trace. Unverified stylistic preferences or purely hypothetical concerns are classified as `Dropped` (record count only).
- Fix supported findings in scope and re-check only the resulting delta rather than restarting a full review loop. If independent delegation is unavailable in the current environment, perform an explicitly labeled self-review without calling it independent.

## Recording Policy
- For routine reviews, report verified findings, fixes, and dropped count directly. Write `.second-opinion.md` (scope, revision, findings, dispositions, limits, verdict) only when requested by the user, transferring across sessions, or auditing high-risk boundaries. Review is technical evidence, never authorization to deploy or message externally.
