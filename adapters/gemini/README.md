# Comad Gemini (Gemini 4 + pstack)

Claude Code(`~/.claude`, `01-comad/comad-world`)와 Codex Astra(`~/.codex`, `06-comad_codex/astra`)의 Comad World 환경을 제미나이(Antigravity IDE / Antigravity 2.0 / Gemini CLI)에서 사용할 수 있도록 구축한 운영 패키지입니다.

특히 **Gemini 4의 향상된 추론·실행 성능에 맞춘 높은 자율성**과 Lauren Tan(`@poteto`)의 AI Engineer 발표(*"All Code Is Slop (Except Mine)"*, `O_zcc6Xl12g`) 및 [`cursor/plugins/pstack`](https://github.com/cursor/plugins/tree/main/pstack)의 엔지니어링 규율을 통합했습니다.

## 핵심 설계 및 개선 사항

1. **3-Way 메모리 브릿지 (`runtime/memory_bridge.py`)**
   - Claude(`~/.claude/projects/*/memory/`), Codex Astra(`~/.codex/.comad/astra/{memory,handoffs}/`), 프로젝트 로컬(`.comad/{memory,sessions}/`), 제미나이(`~/.gemini/.comad/gemini/{memory,handoffs}/`) 4곳의 경로를 동시에 탐색합니다.
   - Claude나 Codex에서 하던 프로젝트를 제미나이에서 열고 `"이어서 해줘"`라고 하면 즉시 최신 인수인계와 메모리를 찾아 이어받습니다.
   - Claude와 Codex 원본은 절대 수정하지 않는 **읽기 전용(Read-Only)** 경계를 유지합니다.

2. **Gemini 4 고자율성 (`Never Block on the Human` + `Prototype Empirical Forks`)**
   - 가역적 작업(코드 수정, 테스트, 로컬 브랜치/worktree, 검증 스크립트, 서브에이전트 위임, MCP 조회)은 사전 질문 없이 즉시 수행 후 결과를 보고합니다.
   - 실험으로 결판낼 수 있는 기술적 갈림길은 질문 대신 격리된 프로토타입을 직접 실행해 관찰 결과와 추천안을 제시합니다.
   - 프로덕션 배포·데이터 삭제·공유 브랜치 force-push·외부 메시지 발송 등 비가역적 경계와 순수 제품/취향 결정에서만 정지합니다.

3. **The Trust Pyramid & Anti-Slop (`All Code Is Slop` / `pstack` 통합)**
   - **The Trust Pyramid (`comad-correct`)**: 반복되는 에이전트 실수는 `AGENTS.md`에 산문을 덧붙이는 대신 **1. 아키텍처(단일 소유자·레거시 즉시 삭제) → 2. 타입 시스템(불법 상태 표현 불가) → 3. 대체 방법을 에러 메시지에 명시하는 린트 → 4. 행동 테스트 → 5. 산문 규칙 및 `Rule ↔ Enforcer` 테이블** 순서의 가장 높은 구조적 계층에서 차단합니다.
   - **실행 증명 기반 독립 리뷰 (`comad-second-opinion` × `/interrogate`)**: 독립 리뷰어(`nexus-reviewer`)의 지적 사항은 **실제 코드 실행(실패 테스트, 재현 스크립트, 명령 출력)으로 증명된 결함만 생존**하며, 실행해 보지 않은 추측성 스타일 지적은 `Dropped` 처리합니다.
   - **런타임 & 형식 검증 생성 (`comad-verify-gen`)**: 저장소를 인터뷰해 앱을 실제 구동하는 프로젝트 전용 `.agents/skills/verify-<app>/SKILL.md`와 `features/` 맵을 생성·증명하고, 경쟁 상태/재시도/상태머신은 TLA+·속성 기반 테스트·Mermaid Statechart로 검증합니다.
   - **주석 및 슬롭 제거 (`comment-sicko` + `comad-unslop`)**: 서술형 주석, 죽은 코드, 우회 변명(`IMPORTANT`, `fine for now`), 정확성 린트/타입 억제(`@ts-ignore`, `eslint-disable`)를 `MUST KILL` 근본 원인 리팩터링 대상으로 사냥하고, 문서/PR의 AI 상투어를 제거합니다.
   - **영향 반경 & 벤치마크 게이트 (`comad-blast-radius`, `comad-benchmark`, `comad-worklog`)**: 변경이 안전한 단 하나의 사실(One Safety Fact)을 실제 코드 실행으로 증명하고, 성능 수치는 7대 체크리스트로 검증하며, 장시간 자율 실행은 `decisions.tsv`에 기록합니다.

## 구성 요소

- **플러그인 설치 경로**: `~/.gemini/config/plugins/comad-world/`
  - `plugin.json`: Antigravity 플러그인 매니페스트
  - `rules/AGENTS.md` & `~/.gemini/GEMINI.md`: 24대 엔지니어링 원칙 인덱스 + 자율성 + QA 게이트 지침 (12.5KB, 24KB 제한 준수)
  - `mcp_config.json`: 공유 `comad-brain-neo4j` 컨테이너(`bolt://localhost:7688` / `7689`)에 연결된 `comad-brain` GraphRAG MCP 서버
  - `hooks.json` & `~/.gemini/hooks/comad-gemini/{lifecycle.py,memory_bridge.py}`: Antigravity `injectSteps` 및 CLI 호환 `SessionStart` / `Stop` 훅
  - `agents/*.md` (**8종**): `nexus-architect`, `nexus-debugger`, `nexus-designer`, `nexus-reviewer`, `volt-security-auditor`, `comment-sicko`, `comad-sleep`, `comad-routine`
  - `skills/*/SKILL.md` (**34종**): 기존 Comad Astra 27종(Gemini 4 + pstack 업그레이드) + 신규 `pstack` 파워 스킬 7종(`comad-poteto-mode`, `comad-verify-gen`, `comad-correct`, `comad-blast-radius`, `comad-benchmark`, `comad-unslop`, `comad-worklog`)

## 설치 및 검증 명령

```bash
cd ~/Programmer/01-comad/comad-world/adapters/gemini
python3 -m unittest discover -s tests -v
python3 audit.py --snapshot
python3 install.py                     # 읽기 전용 설치 계획 확인
python3 install.py --apply             # 백업 후 설치 적용
python3 install.py --doctor            # 설치 상태 및 24KB 제한·브릿지 진단
python3 install.py --rollback <ID>     # 충돌 감지 롤백
```
