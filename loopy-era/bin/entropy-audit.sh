#!/usr/bin/env bash
# entropy-audit.sh — 분기별 시스템 엔트로피 감사 (R6 Phase 3).
# 각 서브시스템·메모리·훅에 "지난 90일 기여 증거"를 요구하고, 증거 없으면
# 제거/통합 후보를 결정 큐에 올린다. 직접 제거하지 않는다.
# launchd: com.comad.entropy-audit (3·6·9·12월 11일 09:37 KST). 1회차 2026-09-11.
# --dry-run: claude 호출 없이 게이트 판정만.
set -uo pipefail
LOG="$HOME/.comad/loopy-era/logs/entropy-audit.log"
POST="$(dirname "$0")/discord-post.sh"
BUSY="$(dirname "$0")/bot-busy.py"
DEC="$HOME/.claude/hooks/lib/decisions.py"
mkdir -p "$(dirname "$LOG")"
[ "${1:-}" = "--dry-run" ] || exec >>"$LOG" 2>&1
echo "=== $(date -Iseconds) entropy-audit ==="

# 콜드스타트 가드: 계측(memory-usage/hook-fires) 시작 2026-06-11. 90일 데이터가
# 쌓이기 전(2026-09-10 이전)에는 감사하지 않는다.
if [ "$(date +%Y%m%d)" -lt 20260910 ]; then
  echo "cold-start guard: instrumentation younger than 90d — skip"; exit 0
fi
if [ -f "$BUSY" ] && python3 "$BUSY"; then
  echo "active bot busy — skip this quarter run (manual: entropy-audit.sh)"; exit 0
fi
if [ "${1:-}" = "--dry-run" ]; then
  echo "dry-run: would run quarterly entropy audit"; exit 0
fi
command -v claude >/dev/null 2>&1 || { echo "claude CLI not on PATH"; exit 1; }

PROMPT="너는 comad 시스템 분기 엔트로피 감사관이다. 원칙: 측정→증거→빼기. 직접 제거 금지, 후보를 결정 큐에만 올려라.

심사 기준표: ~/Programmer/01-comad/comad-world/docs/memory-boundaries.md
증거 데이터:
- ~/.claude/.comad/memory-usage.tsv (메모리 참조 계측)
- ~/.claude/.comad/hook-fires.tsv (HARD 훅 발화)
- ~/.claude/.comad/sdk-usage.tsv (headless 세션)
- ~/.claude/.comad/results.tsv (fix_ratio·ci_first_pass outcome 추세 포함)
- ~/.comad/loopy-era/logs/ (크론 실작동)

심사 대상과 판정:
1. 메모리 은퇴 후보는 **세 조건을 모두** 만족할 때만 올린다 (2026-09-11 교정):
   (a) memory-usage.tsv 90일 무참조 + '승격 완료' 아님
   (b) **인바운드 참조 0** — MEMORY.md 색인·CLAUDE.md·rules/·skills/·agents/·다른 메모리의 [[링크]] 를
       전수 grep 해서 자기 파일 외 히트가 0건. 히트가 있으면 후보에서 뺀다
   (c) **MEMORY.md 훅이 더는 성립하지 않음** — 훅은 «언제 이 파일을 여는가» 이므로, 90일간 그 상황이
       안 왔다는 것과 내용이 틀렸다는 것은 다르다. 코드·실측과 어긋난 근거를 제시할 수 있을 때만 (c) 충족
   detail 에는 항목별로 (a)(b)(c) 각각의 실측값을 적는다. 근거: 2026-09-11 감사가 올린 8건 중
   reference_comad_orchestration_routing 은 인바운드 11건(CLAUDE.md 오케스트레이션 절이 직접 인용)이었다 —
   계측 로그는 «항상 컨텍스트에 있는 인용» 을 구조적으로 못 본다(rules/guard-scope-discipline)
2. HARD 훅 90일 무발화 + 해당 실수 재발 있음 → 패턴 수정 후보 / 재발도 없음 → 성공(보고 불요)
3. launchd 크론 중 90일간 로그상 실작동 0회 또는 출력 무소비 → 비활성화 후보
4. 기억 4계통 중 90일 기여 증거 없는 계통 → 축소/통합 후보
5. outcome 지표(fix_ratio·ci_first_pass) 분기 추세를 한 줄로 판정 (개선/정체/악화)

각 후보는: python3 $DEC add --source entropy-audit --title \"<항목>\" --detail \"<90일 증거 요약>\" --urgency low --option \"<제거/통합>\" --option \"유지\"
끝나면 '감사 완료 — 후보 N건, outcome 추세: <판정>' 한 줄만 출력."

bash "$HOME/.claude/.comad/bin/sdk-usage-log.sh" entropy-audit 2>/dev/null || true
# 2026-09-03 headless 감사: --model 은 메인 세션만 고정하고 서브에이전트(Agent 툴)는 상위 모델(opus/fable)로
# 나가던 것을 고정. 검증: 다음 실행의 트랜스크립트 <session>/subagents/*.jsonl 에서 usage.model 확인.
export CLAUDE_CODE_SUBAGENT_MODEL="${CLAUDE_CODE_SUBAGENT_MODEL:-sonnet}"
SUMMARY=$( (claude -p --model opus --dangerously-skip-permissions "$PROMPT" < /dev/null 2>&1 || echo "claude exited rc=$?") | tail -3 )
echo "$SUMMARY"
bash "$POST" "🧹 **분기 엔트로피 감사 완료**
${SUMMARY}
결정 큐 확인: 다음 월요일 다이제스트 또는 \`decisions.py list\`" || echo "discord post failed"
