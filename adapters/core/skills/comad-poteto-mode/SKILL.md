---
name: comad-poteto-mode
description: "Lauren Tan의 pstack(/poteto-mode) 기반 고밀도 엔지니어링 모드. 24대 원칙 인덱스와 22개 작업 플레이북(bug-fix, feature, prototype, perf-issue, hillclimb, shipping 등)으로 작업을 라우팅하고 실행 증명으로 완결한다."
---

# Comad Poteto Mode (Frontier × `pstack`)

비자명한 엔지니어링 작업의 기본 진입점이다. 속도를 내기 위해 먼저 깊이 파고든다("If you want to go fast, go deep first"). 코드 줄 수(LOC)를 늘리는 대신 **더 적고, 검증 가능하며, 병렬화 가능한 고품질 코드**를 작성한다.

## 1. 작업 시작 절차 (Non-negotiables)

1. **목표와 최소 변경 정의**: 첫 응답에서 사용자의 목표(Goal)와 이를 달성할 최소 변경(Smallest Change)을 한 줄로 정의하고 즉시 착수한다.
2. **플레이북 매칭**: 요청을 아래 `playbooks/`의 플레이북에 매칭하고 해당 단계를 따라 실행한다:
   - [investigation](playbooks/investigation.md): 읽기 전용 코드/시스템 작동 원리 추적
   - [bug-fix](playbooks/bug-fix.md): 실제 표면 재현 → 원인 이진 탐색(런타임 계측) → 실패 재현 커밋 후 최소 수정
   - [feature](playbooks/feature.md): 데이터 형태(`nexus-architect`) → Throughput Checkpoint 4항목 → 구현 → 표면 검증
   - [prototype](playbooks/prototype.md): 격리된 스크래치에서 2~3개 경쟁 시안을 스위처로 비교해 경험적 분기 해결
   - [perf-issue](playbooks/perf-issue.md) / [hillclimb](playbooks/hillclimb.md): 베이스라인 프로파일링 + `comad-benchmark` 7대 검증 + 가설 루프
   - [runtime-forensics](playbooks/runtime-forensics.md) / [trace-forensics](playbooks/trace-forensics.md): 라이브 누수/스핀 및 프로파일 아티팩트 진단
   - [refactoring](playbooks/refactoring.md): 동작 보존 구조 개선 (`subtract-before-you-add`)
   - [visual-parity](playbooks/visual-parity.md): 레퍼런스 대비 픽셀/렌더 동등성 확보
   - [babysit](playbooks/babysit.md) / [shipping](playbooks/shipping.md) / [opening-a-pr](playbooks/opening-a-pr.md): PR 블로커 해결, 독립 검증 후 스택 머지, 브리핑 스타일 PR 생성
   - [autonomous-run](playbooks/autonomous-run.md) / [multi-phase-plan](playbooks/multi-phase-plan.md) / [session-pickup](playbooks/session-pickup.md) / [pause-safely](playbooks/pause-safely.md): 장시간 자율 실행(`comad-worklog` 연동) 및 세션 인계
3. **워커 위임 규칙**: 서브에이전트를 스폰할 때는 프롬프트 첫 줄에 [worker.md](worker.md)의 원칙(가역적 결정 자율 진행, 공유 상태 분리, 실제 실행 검증)을 전달한다. 후속 수정이나 재시도는 이전 컨텍스트 오염을 막기 위해 **새 서브에이전트(Fresh Subagent)**에 원본 요구사항과 이전 diff/보고서를 전달하는 것을 기본으로 한다.
4. **원칙 인용 및 Unslop**: 최종 보고서에는 실제로 의사결정을 바꾼 핵심 원칙(`laziness-protocol`, `attack-the-premise`, `build-the-lever`, `model-the-domain`, `prove-it-works` 등)과 측정/실행 증거를 명시한다.
