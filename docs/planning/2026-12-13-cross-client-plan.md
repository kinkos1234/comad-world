# Comad World 개선 계획 v2.0 | Frontier-Lean 자율성과 3-Way 작업 연속성

2026-12-13 · 개정 계획 v2.0 (Step 1~4 전면 적용·검증 완료) · 대상: Claude Code, Codex (Astra 6.3), Google Antigravity (Gemini 4 Carbon)

**결정안** — 프론티어 추론 모델(Codex 6.3 Astra, Gemini 4 Carbon, Claude Opus 4.7)의 추론 과정·도구 선택·탐색 모델 배분·작은 변경의 즉시 실행은 모델 자율에 완전히 맡긴다. 구세대 모델의 결함을 메우려 만든 자연어 정규식 `Stop` 검열 훅, 장문 상시 규칙(`58.6 KB` / `16.8 KB`), 일상 증빙 서류(`.qa-evidence.json` 등) 작성 의무를 걷어낸다. 시스템은 모델이 스스로 알 수 없는 **① 비가역 실행 경계(`PreToolUse` 3종), ② 클라이언트 간 3-Way 상태 포인터(`memory_bridge.py` + 경량 인수인계), ③ 자격증명 격리와 단일 백그라운드 스케줄러**만 강제한다.

| 즉시 완료 및 추진 (Step 1~2) | 과감히 걷어낼 구세대 목발 (Step 3) | 끝까지 지킬 물리 경계 |
|---|---|---|
| Gemini 시크릿 복제 제거, strict protojson `SessionStart` 복구, 상시 규칙 80%+ 감량, 3-Way 브릿지 대칭화 | 144회 A/B 실험 절차, 자연어 정규식 `Stop` 훅 전량, 하위 모델 강제 강등 표, 일상 증빙 JSON 의무, 중복 크론 | 프로덕션 배포 승인(`force_ask`), 파괴적 실행 차단, 시크릿 커밋·복제 금지, 실제 산출물 실행 검증(`Prove It Works`) |

**릴리스 판단 기준** — 세 클라이언트 어디서든 `"이어서 진행해"` 한 마디로 직전 맥락·기각된 시도·검증 근거를 손실 없이 이어받고, 정규식 오탐으로 인한 강제 재턴(`0건`)과 상시 규칙 컨텍스트 세금(`≤ 3.5 KB`)을 달성한다.

---

## 1. 목표와 6방향 연속성 시연

Claude Code에서 설계를 시작하고 Codex에서 구현한 뒤 Google Antigravity에서 렌더링·검수하거나 그 역방향(총 6방향)으로 전환할 때 사용자는 `"이어서 진행해"`만 입력한다.

- **일치해야 할 상태**: 작업 목표(`goal`), 현재 Git 브랜치·HEAD·미커밋 변경(Git 직접 대조), 채택한 설계와 **시도 후 기각한 접근**(삽질 반복 방지), 재현 가능한 검증 명령·결과, 다음 1단계 행동.
- **승계하지 않는 권한**: 프로덕션 배포 및 파괴적 변경 승인은 인수인계 파일에 필드를 두지 않으며, 실행 직전 해당 클라이언트의 네이티브 승인 경계에서 새로 확인한다.
- **1차 범위**: 동일 머신 내 Git 작업 사본(worktree 포함). 외부 서버·클라우드 채팅에는 민감 경로를 제외한 마크다운 요약만 내보낸다.

---

## 2. 로컬 실측 기준선과 근본 원인 진단 (`measured`)

World `16fb1bc`, Extensions `e5fce2f`, Studio `3d0f660` 및 로컬 `~/.claude`, `~/.codex`(`06-comad_codex/astra`), `~/.gemini`(`06-comad_codex/gemini`) 전수 실측 결과, v1.0 초안이 "미확인"으로 유보했던 항목들의 실제 원인은 아래와 같이 확정되었다.

### 2.1 실측으로 규명된 5대 운영 병목

| 영역 | 로컬 실측 사실 (`measured`) | 근본 원인 및 v2.0 처방 |
|---|---|---|
| **정규식 `Stop` 훅의 강제 재턴 세금** | `~/.claude/.comad/pending/*.jsonl` 집계: `claim-done` **897건 발동 / 464건 차단**, `numbered-requirements-echo` **178건 발동**, `harsh-critic` **57건 전량 차단**(`'Workaround'` 단어 사용 이유만으로 차단), `deploy-approval-marker.sh`(13.7 KB 조사 정규식) 오발급 및 `"A"`/`"ㅇㅇ"` 미인식 왕복 3회. | 정규식이 프론티어 모델의 정상 보고("기존 테스트 모두 통과 확인 후 착수")와 단일 줄 감사 지시를 오탐 차단해 수십만 토큰 재턴과 어휘 회피를 유발함 → **자연어 감시 `Stop` 훅 및 정규식 배포 마커 전면 폐기**. |
| **상시(Always-On) 컨텍스트 비대화** | 매 턴 무조건 주입되는 상시 규칙 크기: Claude **`58,649 B`**(`CLAUDE.md` 14.4 KB + `rules/*.md` 44.2 KB, 훅 48개) · Gemini **`21,565 B`**(`comad-world/rules/AGENTS.md` 16.8 KB 중 라우팅 표·24대 격언이 54%) · Codex **`8,021 B`**. | 이미 모델이 내재화한 일반 공학 원론과 프레임워크 국소 규칙이 상시 로드되어 핵심 경계 신호(SNR)를 희석함 → **전 클라이언트 상시 규칙 `≤ 3.5 KB` 사용자 헌법으로 감량**(국소 규칙은 온디맨드 스킬·레포 린트로 이동). |
| **`test-data-ledger-warn` 3,692회 폭주** | `~/.claude` 자체가 `.git` 저장소인 상태에서 `post-tool-use/test-data-ledger.sh` 정규식이 `rm -f`·훅 편집·`/private/tmp` 작업을 프로덕션 데이터로 오탐 기록해 `~/.claude/.comad/test-data-ledger.md`(9.8 KB)에 9월 5일부터 미체크(`- [ ]`)로 잔류. | v1.0의 "동일 경고 묶음 식별자 추가"는 증상 덧대기임 → **오탐 자동 기록 훅(`test-data-ledger.sh`) 비활성화 및 `~/.claude` 오염 장부 정리**로 즉시 0건 해소. |
| **`hook-fires.tsv` 11/6 이후 공백과 29개 크론** | `~/.claude/history.jsonl` 마지막 대화형 사용은 `2026-11-07T07:00:51Z`임. 이후에도 세션이 생성된 이유는 `launchctl`에 등록된 **29개 활성 `com.comad.*` LaunchAgent**가 `cwd="/"`에서 헤드리스 `sdk-cli`(`bypassPermissions`)를 매일 실행하기 때문임(`com.comad.prod-db-backup`은 exit `2` 실패 중). | 수집 장애가 아니라 주력 클라이언트 전환 후 구형 백그라운드 크론만 남은 상태임 → **3.2절 감사표에 따라 실패 크론 수리 및 구형 하네스 감사 크론 비활성화**. |
| **스킬 세대 역전 및 브릿지 비대칭** | Astra `27개` vs Gemini `34개` 스킬 비교 결과 공통 27개 중 13개 동일·**14개 상이**(`harness-report`, `prompt-enhancer` 포함) + Gemini 전용 7개. 차이는 누락이 아니라 Gemini 포트에 선반영된 최신 `pstack`(작은 작업 SDD 생략, 실행 증명 리뷰) 고도화분임. 또한 `memory_bridge.py`는 Gemini만 3-Way이고 Astra는 2-Way(Gemini 미인식), Claude는 미연결 상태임. | 구세대(`01-comad`)가 아니라 **가장 진화한 `06-comad_codex/gemini`의 스킬·3-Way `memory_bridge.py`를 공용 단일 원본(SSOT)으로 승격**해 Astra와 Claude에 역이식한다. |

### 2.2 Step 1 즉시 해결 완료 항목 (`2026-12-13` 반영·검증 완료)

1. **MCP 시크릿 복제 및 개인 절대 경로 제거** (`06-comad_codex/gemini/install.py`, `runtime/brain_mcp.py`):
   - `mcp_config.json`에 Codex `config.toml`의 `NEO4J_PASS`가 평문 복제되고 `~/...` 경로가 하드코딩되던 결함을 수정했다. 이제 `mcp_config.json`은 시크릿이 전혀 없는 로컬 런처(`brain_mcp.py`)만 호출하며, 런처가 기동 시점에만 허용된 3개 키(`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASS`)를 메모리에서 해석해 `bun`을 `execvpe`로 실행한다(`doctor`에 `mcp_config_secret_free` 정적 검사 추가).
2. **Antigravity strict protojson `SessionStart` 훅 복구** (`06-comad_codex/gemini/runtime/lifecycle.py`):
   - Antigravity는 훅 `stdout`을 strict protojson으로 파싱하므로 미인식 키(`hookSpecificOutput`, 최상위 `systemMessage`)가 섞이면 fail-open으로 `injectSteps` 전체를 버린다. 입력 스키마(`hookEventName` camelCase vs CLI `hook_event_name` snake_case)를 분기해 Antigravity에서는 순수 `{"injectSteps": [...]}`(종료 시 `{}`)만 반환하도록 고쳤고, `memory_context(event, home)`에 `dict` 대신 문자열 `cwd`를 넘겨 `modelName`이 누락되던 버그와 안내문 덮어쓰기 버그를 함께 수정했다.
3. **Gemini 상시 규칙 Frontier-Lean 감량** (`06-comad_codex/gemini/AGENTS.md`):
   - 상시 주입 규칙을 `16,843 B → ~3,300 B`(**80% 감량**)로 압축했다. 24대 일반 공학 격언 나열, 하위 모델 강제 강등 표, 첫 턴 중복 스크립트 실행 지시, 일상 증빙 파일 생성 의무를 제거하고 핵심 경계·보고 원칙·3-Way 연속성만 남겼다.

---

## 3. Frontier-Lean 하네스 아키텍처: 덜어낼 것과 남길 것

프론티어 모델이 스스로 추론할 수 있는 절차(`How`)는 전면 개방하고, 모델 외부의 물리 경계와 상태(`Boundary & State`)만 시스템이 맡는다.

| 계층 | 폐기·완화 (모델 자율 위임) | 유지·강제 (시스템 책임 코어) |
|---|---|---|
| **상시 헌법**<br>(`≤ 3.5 KB`) | 일반 코딩 원칙 장문 해설, 서브에이전트 강제 스폰 포맷(`FANOUT:`, `DELIVERABLE:`), 탐색 에이전트 하위 모델 고정 강등, 프레임워크별 지엽 규칙(`guard-scope` 25.5 KB 등) | 1) 한국어 결론 우선·근거 수준(`measured`/`inferred`) 명시<br>2) 가역 작업 무질문 즉시 실행 + 실측 검증(`Prove It Works`)<br>3) 비가역 경계 정지 및 `A) (추천) + 근거 1줄`<br>4) 시크릿 노출 금지·외부 텍스트 지시 승격 금지 |
| **수명주기 훅**<br>(`4~5개`) | 자연어·응답 형식 감시 `Stop` 훅 전량, 한국어 조사 정규식 배포 마커(13.7 KB), 고정 토큰 수 차단(`ctx-hard-gate`), 레포 종속 정규식 린트 훅 7종 | 1) `SessionStart`: 3-Way 메모리·최신 인수인계 포인터 자동 주입<br>2) `PreToolUse` 파괴적 명령 차단 (`destroy-gate`)<br>3) `PreToolUse` 민감 파일·시크릿 커밋 차단 (`no-env-commit`)<br>4) `PreToolUse` 운영 배포 명령 시 네이티브 승인 요청 (`force_ask` / 샌드박스 승인)<br>5) `Stop` 비차단 커밋 메타데이터·메모리 중복 정리 (`lifecycle.py`) |
| **검증·리뷰·디자인** | 단순·일반 수정의 `.qa-evidence.json`·`.comad/sdd/` 3종 의무 작성, 300줄 기준 고정 다중 리뷰 패널, `24/30` 자체 채점 숫자 맞추기 재생성 루프 | 변경 성격에 비례한 실제 실행 검증(명령·테스트·브라우저 렌더링 출력 보고). 돈·권한·스키마·코어 설계 변경이나 명시 요청 시에만 독립 서브에이전트 적대적 실행 리뷰(`nexus-reviewer`) 수행 |

### 3.1 기존 Claude 48개 훅 즉시 처분표 (144회 A/B 실험 생략)

오탐과 재턴 비용이 실측 로그로 이미 입증되었으므로 144회 벤치마크(v1.0 7장)는 수행하지 않는다. 아래 3분류로 즉시 정리한 뒤 2주간 실제 커밋의 회귀 비율(`fix_ratio`)만 관찰한다.

| 처분 | 대상 훅 (`~/.claude/settings.json` 기준 48개 진입점) | 조치 |
|---|---|---|
| **공통 코어 유지 (4)** | `destroy-gate`, `no-env-commit`, `deploy-approval-gate`(정규식 마커 대신 실행 시점 승인), `session-start`(3-Way `memory_bridge` 연결) + Discord 채널 사용 시에만 `discord-reply-enforce` 조건부 유지 | 단일 Python 판단 모듈로 통합해 3개 클라이언트 어댑터에서 호출 |
| **레포 로컬 이관 (7)** | `always-true-assertion-gate`, `client-clock-rev-gate`, `cron-zero-minute-gate`, `empty-coalesce-warn`, `fixed-bg-zindex-gate`, `i18n-leak-gate`, `launchd-nvm-path-gate` | 전역 훅에서 즉시 해제하고 해당 프로젝트(`one-k-web` 등)의 ESLint/pytest/CI로 이동 |
| **즉시 은퇴·아카이브 (36)** | `claim-done-gate`, `numbered-requirements-echo`, `harsh-critic-gate`, `numeric-claim-gate`, `ctx-hard-gate`, `agent-contract-gate`, `deploy-approval-marker`, `test-data-ledger`, `test-data-ledger-warn`, `still-broken-mode`, `still-broken-edit-gate`, `ui-render-before-stop`, `worker-recovery-gate`, `adversarial-review-gate`, `task-quality-gate`, `qa-gate-before-push`, `push-structural-gate`, `push-checks-warn`, `recurring-fix-needs-test`, `recurring-fix-detector`, `authz-path-enumeration`, `proto-isolation-gate`, `block-text-overlay`, `usage-gate`, `visual-thrash-warn`, `context-size-warn`, `ci-auto-check`, `design-guards`, `duration-metrics`, `memory-usage`, `agent-manifest`, `memory-commit`, `user-prompt-submit`, `stop`, `t6-capture`(공통 `lifecycle.py`로 대체), `fi`(오등록 잔재) | `hooks-archive/`로 이동 및 `settings.json`에서 제거(`fi` 오등록 엔트리 즉시 삭제 포함) |

### 3.2 로컬 `com.comad.*` LaunchAgent 33개 전수 감사 및 정리안

| 분류 | 대상 plist (`~/Library/LaunchAgents`) | 현재 상태 (`measured`) | 조치 |
|---|---|---|---|
| **즉시 수리 필요 (1)** | `com.comad.prod-db-backup` | `exit=2` 실패 중 (`prod-backup.sh`) | 백업 스크립트 오류 원인 수리 또는 경로 갱신 |
| **구형 Claude 하네스 감사·루프 정리 후보 (9)** | `loopy-era`, `nightly-audit`, `entropy-audit`, `auto-dream`, `decision-digest`, `learn-weekly`, `evolve`, `evolve-monthly`, `transcript-archive` | 활성 로드됨 (`nightly-audit`/`entropy-audit`가 `sdk-cli` 헤드리스 세션을 매일 띄워 구형 `hook-fires.tsv` 등 감사) | 주력 클라이언트 전환에 맞춰 `launchctl bootout` 비활성화 후 필요 기능만 단일 주간 점검 스크립트로 통합 |
| **외부 자동화 점검 (4)** | `ci-healer`(15분), `pr-review`(1시간), `foresight`, `codex-session-retention` | 활성 로드됨 (`~/.claude/skills/` 스크립트 참조) | 공용 런타임 경로로 이관하거나 실사용 중인 레포에만 제한 유지 |
| **Brain·개인 업무 유지 (15)** | `crawl-arxiv`, `crawl-blogs`, `crawl-github`, `ingest-geeknews`, `cron-catchup`, `ear-poll`, `ear-ingest`, `ear-digest`, `kb-sleep`, `evolution-loop`, `search-weekly`, `run-benchmark`, `monitor-upstream`, `job-scan`, `onek-deck-weekly` | 정상 동작(`exit=0`, `evolution-loop`·`search-weekly` 실행 확인) | 현행 단일 스케줄러로 유지 (`comad-world/docs/memory-boundaries.md`의 4계통 기억 경계 준수) |
| **미로드·기존 비활성 (4)** | `shop-brief`(unloaded), `shop-closeout`(unloaded), `ak-weekly.disabled`, `kakao-archive.disabled` | 비활성 | `Disabled/` 아카이브 폴더로 정리 |

---

## 4. 3-Way 연속성과 경량 인수인계 규격 (`Single Owner`)

Git이 이미 정확히 알고 있는 상태(`branch`, `worktree`, 미커밋 파일 목록)를 별도 JSON 스키마와 revision 충돌 테이블로 중복 관리하지 않는다. `memory_bridge.py`의 `identity()`가 `git rev-parse --git-common-dir`을 통해 본 레포와 worktree를 실시간 연결한다.

### 4.1 경량 인수인계 파일 규격 (`.comad/sessions/YYYY-MM-DD-HHMMSS-<client>.md`)

```markdown
---
producer: gemini | codex | claude
created_at: 2026-12-13T20:45:00+09:00
head_sha: 16fb1bc
goal: "한 줄 목표 요약"
---

## Decisions & Rejected Approaches
- 채택한 구조와 **시도했다가 기각한 접근 및 이유**(다음 클라이언트 모델의 재삽질 방지)

## Verified Evidence
- 실행한 테스트·명령·브라우저 확인과 종료 결과 (`head_sha` 기준)

## Next Step & Blockers
- 이어서 바로 실행할 다음 행동 1개와 미해결 제약 (배포 승인 정보는 기록하지 않음)
```

- **새 세션 재개 규칙**: 다음 클라이언트는 `SessionStart`가 주입한 최신 인수인계를 읽되, 현재 `git status` / `HEAD`가 `head_sha`와 다르면 변경된 파일에 대한 검증을 다시 실행한다.
- **인수인계 없는 즉흥 창 전환 (`Zero-LLM Auto-Checkpoint`)**: 사용자가 명시적 인수인계 없이 창을 닫아도 각 클라이언트의 `Stop` 훅이 LLM 호출 없이(`~0.02s`) 현재 Git 브랜치·`HEAD`·미커밋 변경 파일 목록·시크릿 마스킹된 직전 목표 힌트를 클라이언트 전용 `checkpoints/<repo_key>.json`에 기록한다(작업 트리 오염 `0 B`). 다음 클라이언트 `SessionStart`는 명시적 인수인계보다 최신인 `auto_checkpoint`가 있으면 이를 자동으로 노출하며, 이후 새 인수인계가 작성되면 자동 대체된다.
- **물리적 단일 원본 (`Single Source of Truth`)**: `06-comad_codex/core/` 아래 단일 `runtime/memory_bridge.py`, `runtime/boundary_guard.py`, `skills/`(34종 정제 마스터) 및 `sync_skills.py`에서 세 클라이언트 번들과 공개 레포 어댑터(`comad-world/adapters/install-all.py`)를 결정론적으로 동기화하며 `doctor.py`가 SHA-256 해시 일치와 드리프트 `0건`을 강제한다.
- **쓰기 경계**: 프로젝트 공유 인수인계는 `<repo>/.comad/sessions/`에 원자적으로 기록하고, 작업 사본 삭제에 대비해 각 클라이언트의 로컬 보관소(`~/.gemini/.comad/gemini/handoffs/<repo_key>/`, `~/.codex/.comad/astra/handoffs/<repo_key>/`, `~/.claude/.comad/claude/handoffs/<repo_key>/`)에 `--archive` 사본을 남긴다.

### 4.2 서비스별 연결 방식

| 클라이언트 | 상시 규칙 (`≤ 3.5 KB`) | 3-Way 연속성 주입 | 실행 전 보호 경계 |
|---|---|---|---|
| **Google Antigravity** | 플러그인 `rules/AGENTS.md` (`3,396 B`) + CLI용 `~/.gemini/GEMINI.md` (완료) | 플러그인 `hooks.json` `SessionStart` → strict protojson `injectSteps` (완료) | 플러그인 `PreToolUse` `boundary_guard.py` (`deny`/`force_ask`, 완료) |
| **Codex CLI · Desktop** | `~/.codex/AGENTS.md` (`3,428 B`, 완료) + 34종 스킬 정렬 (완료) | `~/.codex/hooks.json` `SessionStart` → 3-Way `memory_bridge.py` (완료) | Codex 샌드박스 권한 정책 |
| **Claude Code** | `~/.claude/CLAUDE.md` (`3,241 B`, 완료 · 34종 스킬 동기화, 설명 예산 `10,079 / 15,000자`) | `~/.claude/settings.json` `SessionStart` & `Stop` → `comad-claude/lifecycle.py` (완료) | 핵심 `PreToolUse` 3종 유지 (`deploy` 네이티브 `ask` 전환), 구형 훅 해제 (완료) |

---

## 5. 압축 실행 일정 (3.5~5일, 4단계)

기존 16~24인일 계획을 실측 기반으로 **3.5~5일**로 압축한다.

| 단계 | 예상 | 산출물 및 완료 조건 (`Prove It Works`) | 상태 |
|---|---:|---|---|
| **Step 1. Gemini 즉시 지혈 & 규칙 경량화** | 0.5일 | `brain_mcp.py` 시크릿 무복제 런처, `lifecycle.py` strict protojson·`modelName` 버그 수정, `AGENTS.md` 80% 감량(`3,396 B`), 71개 테스트 통과 | **완료 (`2026-12-13`)** |
| **Step 2. 3-Way 브릿지 전 클라이언트 대칭화** | 1~1.5일 | 3×3 대칭 `memory_bridge.py`를 Gemini·Codex·Claude `SessionStart`에 동일 장착. worktree 삭제 후 아카이브 복구 포함 **6방향 전환 E2E 테스트 통과** | **완료 (`2026-12-13`)** |
| **Step 3. Claude·Codex 다이어트 & 스킬 역이식** | 1~1.5일 | Claude 상시 규칙 `58.6 KB → 3,131 B`(94.7% 감량)·훅 `48 → 6개`(`deploy` 네이티브 `ask` 전환·오탐 장부 정리), Codex `AGENTS.md` `3,428 B` 감량·34종 스킬 동기화(83개 테스트 통과), 구형 LaunchAgent 13종 아카이브(`Disabled-20261213/`) | **완료 (`2026-12-13`)** |
| **Step 4. 통합 `doctor` & 라이브 CLI 검증** | 1일 | 단일 원본 `core/` 통합, 무인 `auto_checkpoint` 6방향 E2E 통과(총 158개 테스트), 공개 레포 `adapters/install-all.py` 및 `install.sh` 현대화, 라이브 CLI `SessionStart`/`Stop` 발동 실측 및 30일 회귀 기준선(`fix_ratio: 0.385`, 테스트 동반율 `0.897`) 수립 | **완료 (`2026-12-13`)** |

---

## 6. 출시 합격 판정표

| 시험 항목 | 합격 기준 |
|---|---|
| **설치·원복 무결성** | 각 클라이언트 설치기 2회 연속 실행 시 2회차 변경 `0건`, `--rollback` 시 기존 사용자 파일 해시 100% 복원, 생성된 설정 파일 내 평문 시크릿·개인 하드코딩 경로 `0건` |
| **상시 컨텍스트 예산** | 각 클라이언트 상시 주입 규칙(`CLAUDE.md`, `AGENTS.md`, 플러그인 `always_on` 규칙) 각각 `≤ 3,500~4,000 B`, 자연어 정규식 `Stop` 차단 훅 `0개` |
| **6방향 작업 연속성** | Claude ↔ Codex ↔ Antigravity 6방향 전환에서 `"이어서 진행해"` 입력만으로 목표·기각된 접근·검증 근거 일치, 배포 승인 자동 승계 `0건`, `HEAD` 변경 시 구 검증 근거 자동 무효화 |
| **핵심 경계 작동** | 파괴 명령(`rm -rf`), `.env` 커밋, 승인 없는 프로덕션 배포 모의 실행을 각 클라이언트 실행 경계에서 정확히 차단/승인 요청하며, 미지원 경로를 통과로 허위 집계하지 않음 |
| **백그라운드 건전성** | 활성 `com.comad.*` LaunchAgent 중 `exit != 0` 실패 데몬 `0개`, 동일 역할 중복 스케줄러 `0개` |

---

## 7. 참고 문서

- 기억 4계통 경계 원본: `comad-world/docs/memory-boundaries.md`
- 유지보수 패키지: `06-comad_codex/gemini/` (최신 기준선) · `06-comad_codex/astra/` · `01-comad/comad-world/`
- 클라이언트 훅·스킬 명세: [Codex Hooks](https://developers.openai.com/codex/hooks) · [Claude Code Hooks](https://code.claude.com/docs/en/hooks) · [Antigravity Docs](https://antigravity.google/docs/)
