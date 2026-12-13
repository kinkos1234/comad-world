---
name: comad-parallel
description: "독립 구현·검증 단위를 네이티브 서브에이전트 또는 격리된 worktree에 병렬 위임하고 결과를 통합한다."
---

# comad-parallel

Prefer direct execution (single-agent Turn Batching) for small, sequential, or tightly coupled edits (≤ 5 files). Parallel delegation pays off only when independent modules, slices, or competitive prototypes can progress without shared mutable state conflicts.

## 1. Ownership & Isolation Contract
- Define core data structures and shared interfaces in the parent before fanning out (`separate-before-serializing-shared-state`).
- Give every worker an explicit contract: owned files or output directory, required interface, executable acceptance check, and stopping condition. Use isolated git worktrees when parallel workers touch overlapping build/test state.
- Pass minimal pointers (file paths, revision, spec) in a fresh context rather than cloning full conversation transcripts. Never launch nested CLI sessions that bypass user permission boundaries.

## 2. Frontier Routing & Patterns (`Swarm` / `Arena`)
- **Model selection**: Keep complex planning, ambiguous diagnosis, and integration review on the primary reasoning tier; assign well-specified module implementation to balanced worker tiers, and narrow repetitive extraction/hygiene slices to lightweight routine tiers.
- **Swarm (independent slices)**: Fan out across disjoint packages, test shards, or audit targets and reconcile results via actual integration tests—a worker's text summary alone is not proof.
- **Arena (competitive variants)**: When design or refactoring shape is genuinely open, generate 2–3 isolated variants in parallel, pick the cleanest base by observable behavior, graft any distinct advantage from runners-up, and verify end-to-end (`prove-it-works`).
