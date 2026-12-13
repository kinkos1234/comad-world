> 아래 초기 이식 기록 이후의 최신 범위는 [전체 구현·검증 보고서](COMPLETION-2026-09-10.md)를 기준으로 한다. brand-factory/foresight/PR-review/CI-healer/photo/sound와 Codex 사실·관계·임베딩 검색, 주간 로컬 학습이 추가되었다. 기존 서비스 재배포나 외부 게시 자동화는 하지 않았다.

# Claude Comad → Astra migration audit

Audit date: 2026-09-10. This document records inspected sources and package design. It does not assert that the package is installed, hooks are executing, or external services are healthy.

## Source of truth

The current Claude system identifies `~/.claude` as its tracked source of truth. Its `CLAUDE.md` documents the 2026-09-03 overhaul and later changes through September 9; `comad-world-extensions` is described as a deployment copy. The existing `~/Programmer/01-comad/comad-world/adapters/README.md` describes the April 30 port. Its `comad-world` references require revalidation because that directory was absent from the audited top-level listing.

Direct `*/SKILL.md` inventory: Claude 90 skill directories, including 20 Comad skills; Codex 58 directories, including 29 backup directories and 13 nonbackup Comad skills. These are filesystem counts, not claims about runtime discovery. Backup directories containing SKILL.md explain duplicate entries in the supplied Codex catalog and should live outside the discovery tree after a backed-up migration.

## Source-to-package map

All source paths below are absolute. The source root abbreviation in this table is `~/.claude/skills`.

| Astra skill | Inspected source |
|---|---|
| comad-sdd | `~/.claude/skills/comad-sdd/SKILL.md` |
| comad-taste | `~/.claude/skills/comad-taste/SKILL.md`, `references/design-dna.md` |
| comad-handoff | `~/.claude/skills/handoff/SKILL.md` |
| comad-recall | `~/.claude/skills/comad-recall/SKILL.md` |
| comad-learn | `~/.claude/skills/comad-learn/SKILL.md`, current CLAUDE.md T6 |
| comad-qa-evidence | `~/.claude/skills/comad-qa-evidence/SKILL.md` |
| comad-second-opinion | `~/.claude/skills/comad-second-opinion/SKILL.md` |
| comad-parallel | `~/.claude/skills/comad-parallel/SKILL.md`, current CLAUDE.md orchestration |
| comad-init-project | `~/.claude/skills/comad-init-project/SKILL.md` |
| comad-promote | `~/.claude/skills/comad-promote/SKILL.md` |
| comad-evolve | `~/.claude/skills/comad-evolve/SKILL.md` |
| comad-memory | `~/.claude/skills/comad-memory/SKILL.md` |
| comad-image | `~/.claude/skills/comad-image/SKILL.md` |
| comad-pptx | `~/.claude/skills/comad-pptx/SKILL.md` |
| comad-motion | `~/.claude/skills/comad-motion/SKILL.md` |
| comad-infographic | `~/.claude/skills/comad-infographic/SKILL.md` |
| comad-app-prototype | `~/.claude/skills/comad-app-prototype/SKILL.md` |
| harness-report | `~/.claude/skills/harness-report/SKILL.md` |
| prompt-enhancer | `~/.codex/skills/prompt-enhancer/SKILL.md`; no current Claude file at the equivalent path |

## Preserved and adapted

The 19 rewritten entrypoints retain acceptance criteria tied to evidence, rendered visual inspection, a concrete six-direction design reference, one independent review followed by a bounded delta review, explicit worker ownership and recovery, handoff revalidation, source-index recall, and narrow evidence-backed learning. Design principles are adapted prose rather than a copied dependency tree. No private swipe corpus, transcripts, database, or credentials are bundled.

Astra uses native tools and task-based subagent models (Astra coordination and important review, Sol bounded implementation, opt-in Luna routine work). Unclassified roles inherit the parent. Independent review requests an empty history. Native artifact skills own image, slide, PDF, site, and visualization workflows when available. PPTX is no longer forced into flattened slide images. Missing helpers are disclosed rather than invoked as if installed.

The T6 skill consumes the new metadata-only pending record contract: `schema_version: 1`, `repo`, `commit`, `kind`, `status: pending`. Git evidence is read on demand. Runtime installation and capture behavior must be verified separately; the skills do not imply an active learner or scheduler.

## Assumptions deliberately retired

- Claude model aliases, Agent/Workflow/Skill calls, scratchpad paths, and Claude transcript records are not native Codex contracts.
- The fixed 200k/300k context thresholds and historical benchmark scores are not calibrated Astra limits.
- CLI image feature flags and an assumed `/imagen` command are replaced by discovered native image capabilities.
- Blanket approval-marker rituals and text-regex approval inference are not a replacement for the current user authorization and sandbox model.
- The old bypass-sandbox launcher is not an appropriate default.
- Automatic Discord replies, background jobs, global memory commits, and recursive CLI workers are not generic desktop behavior.
- The historical QA JSON schema and validators must not be claimed compatible with a new record without checking them.
- Hook count and drafted-rule count measure activity, not improved outcomes. Unknown detector coverage cannot be reported as zero failures.

Relevant guard lessons are in `~/.claude/rules/guard-scope-discipline.md`: restrict scope, report causal evidence, reproduce the original failure, and test legitimate neighboring commands. The source documents repeated deployment guard false positives through September 8 and missed marker issuance on September 9. `~/.claude/hooks/lib/transcript.py` parses Claude-specific tool-use and Discord queue records; copying its paths would not adapt that schema.

## Deferred services and automations

The audit did not migrate or start Neo4j, ear ingestion, Discord channel state, a graph MCP server, PR review cron, CI healer, foresight, brand factory, external harvest jobs, or memory consolidation agents. Historical database ports, node counts, and credentials in old documents are not current health evidence and are not reproduced here.

Current lifecycle wiring was inspected selectively in `~/.claude/settings.json` and `~/.claude/hooks/_registry.json`. The Loopy executable link `~/.comad/loopy-era/bin` points to `~/Programmer/01-comad/comad-world/loopy-era/bin`. These references identify separate existing infrastructure, not package dependencies.

The September overhaul specifies a single learn-weekly learner, with duplicate Loopy phase04 draining removed. Recreating competing learners would undo that change. Any future recurring task requires an actual scheduling request and separate verification of its inputs, ownership, and destination.

## Verification boundary

The package subsequently added `comad-sync` as its twentieth skill and an
upstream hash inventory (`audit.py`, `source-manifest.json`). This follows the
user-provided [Kimi migration guide](https://hugh-kim.space/kimi-migration-guide.html)
at the level of component inventory, reference validation and deliberate updates.
No Kimi commands, blanket directory replacement or copied authentication config
are used. The existing Comad Brain MCP answered its read-only stats call during
this session; no server registration, database copying or service restart was needed.

Skill validation checks file shape and references, not runtime tool availability or task quality. Installation, rollback, and hook tests are separate package responsibilities. No deployment, live interaction, or automated learning rollout is claimed by this document.

## comad-memory FTS — 2026-09-10

Added standalone stdlib SQLite cache with scoped incremental SHA-256 sync, FTS5 search, type/project filters, live-source trace and stats. Search syncs on demand. Claude files/DB remain read-only; Codex cache is scope-specific. Plain notes are indexed as note; MEMORY.md and recursive archives/transcripts are excluded. kb_* extraction/relations, embeddings, quota estimation and dream remain unported.

## Dream — 2026-09-10

Claude comad-sleep의 메모리 병합/압축/보관/색인/백업을 Codex 소유 범위로 이식했다. 자동 Stop 경로는 바이트 동일 중복과 색인만 변경하고, 의미 병합은 Astra가 SHA-256 입력 계획을 만든 후 적용한다. 전체 원문 백업, 원문 archives, 충돌 검출 restore, 중단 journal, 링크 remap과 delta index 편집을 제공한다. Claude 공유 sleep state·크론·autoDreamEnabled와 사용량 추정·임베딩은 이식하지 않는다. 오래된 메모리의 임의 폐기 및 자동 백업 삭제도 하지 않는다.

## 2026-09-23 model routing

User-authorized GPT-6 routing is maintained in `agent-models.json` and applied to existing named roles by the backup/rollback installer. Role instructions and reasoning effort are preserved; unrelated roles and the main config/profile are preserved. The standalone `comad-routine` Luna agent is installed from this bundle. Cross-model tasks use a fresh context and explicit requirements, ownership, and verification criteria. This is spawn-time routing, not automatic replacement of the main model. Claude source drift (`CLAUDE.md`, `agents/comad-sleep.md`) was observed but is unrelated and deferred; the audit baseline was not advanced.
