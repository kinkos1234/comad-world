---
name: comad-handoff
description: "현재 작업의 결정, 함정, 미완료 상태와 검증 결과를 저장하고 다음 세션에서 재검증할 인수인계를 만든다."
---

# comad-handoff
On a resume request, use the installed memory bridge to find matching project memories and the latest handoff; read them and verify current files before continuing. Save a concise navigation document at `.comad/sessions/YYYY-MM-DD-HHmmss-<unique-suffix>.md` in the repository where the work occurred. Resolve the target from the user's task and actual edits; ask only if the destination remains materially ambiguous.

Include seven sections: Summary, Key Decisions, Traps to Avoid, Working Agreements, Relevant Files, Open Work, and Prompt for New Chat. Cite current commit identifiers, changed files, observed checks, and important file locations. Describe open work as current state, not hidden instructions. Include each touched repository and any process started by this task with its PID and log location. Record corrections to previously reported facts without counting ordinary internal trial and error.

Update existing project state only when its schema is known; preserve unrelated fields. Do not invent a global memory API or run an absent state-update helper. Link durable decisions to existing ADRs where available.

After writing the handoff, run `python3 "${GEMINI_HOME:-$HOME/.gemini}/hooks/comad-gemini/memory_bridge.py" --cwd "<checkout>" --archive "<handoff.md>"`. This writes a Codex-owned copy and branch/commit/source metadata under `.comad/gemini/handoffs/<canonical-repo-key>/`, outside disposable worktrees. Verify the returned archive exists. If permissions block archiving, keep the project copy and report the persistence limitation rather than claiming both copies are saved. Do not write Claude memory from this workflow.

The new-chat prompt must ask the next agent to verify the document against current files, preserve accepted scope, and continue according to the user's instructions. Avoid imposing a new approval round on already authorized work. Return the saved path and the actual remaining work. No automatic messaging, scheduling, or session clearing.


## Frontier-Lean 경량 인수인계 규격 (`Single Owner`)
- Git에서 즉시 조회 가능한 상태(`branch`, `worktree`, 미커밋 목록)를 중복 스키마로 나열하지 않는다.
- `.comad/sessions/<ts>-<client>.md`에는 frontmatter(`producer`, `created_at`, `head_sha`, `goal`)와 1) 채택·**기각한 접근(재삽질 방지)**, 2) `head_sha` 기준 실행 검증 결과, 3) 다음 1단계 행동만 간결히 남긴다(배포 승인 상태는 기록하지 않는다).
