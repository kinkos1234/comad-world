#!/usr/bin/env bash
# check-pages-counts.sh — 공개 가이드가 적어 둔 개수와 로컬 실측 개수를 대조한다.
#
# Frontier-Lean v2.0 기준:
#   - 훅(tag.hooks): 번들 카탈로그 훅 진입점 수 (pre-tool-use 22 + stop 12 = 34; 기본 활성은 코어 경계만)
#   - 스킬(tag.skills): 단일 원본 통합 스킬 수 (comad-* 32 + harness-report + prompt-enhancer = 34)
#   - 규칙(tag.rules): 3개 클라이언트(Claude · Codex · Antigravity) Frontier-Lean 상시 헌법 수 (= 3, 각 <= 3.5 KB)
#
# Exit: 0 = 일치(또는 스킵). 1 = 불일치(가이드 갱신 필요).
# Override: COMAD_SKIP_PAGES_SYNC=1
set -uo pipefail

[ "${COMAD_SKIP_PAGES_SYNC:-0}" = "1" ] && { echo "check-pages-counts: skipped (COMAD_SKIP_PAGES_SYNC=1)"; exit 0; }

CW_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
PAGES="${COMAD_PAGES_REPO:-$HOME/Programmer/03-web/kinkos1234.github.io}"
GUIDE="$PAGES/comad/guide/extensions.html"
CLAUDE_DIR="${COMAD_CLAUDE_DIR:-$HOME/.claude}"

[ -f "$GUIDE" ] || { echo "check-pages-counts: guide not found at '$GUIDE', skip"; exit 0; }
[ -d "$CLAUDE_DIR" ] || { echo "check-pages-counts: '$CLAUDE_DIR' not found, skip"; exit 0; }

claim() { grep -oE "data-i18n=\"tag\.$1\">[0-9]+ " "$GUIDE" | head -1 | sed 's/.*>//' | tr -dc '0-9'; }
say_hooks="$(claim hooks)"; say_skills="$(claim skills)"; say_rules="$(claim rules)"

n_hooks=$(ls "$CLAUDE_DIR"/hooks/pre-tool-use/*.sh "$CLAUDE_DIR"/hooks/stop/*.sh 2>/dev/null | wc -l | tr -d ' ')
if [ -d "$CW_ROOT/adapters/core/skills" ]; then
  n_skills=$(ls -d "$CW_ROOT"/adapters/core/skills/*/ 2>/dev/null | wc -l | tr -d ' ')
else
  n_comad=$(ls -d "$CLAUDE_DIR"/skills/comad-*/ 2>/dev/null | wc -l | tr -d ' ')
  n_extra=0
  [ -f "$CLAUDE_DIR/skills/harness-report/SKILL.md" ] && n_extra=$((n_extra + 1))
  [ -f "$CLAUDE_DIR/skills/prompt-enhancer/SKILL.md" ] && n_extra=$((n_extra + 1))
  n_skills=$((n_comad + n_extra))
fi

n_rules=0
[ -f "$CLAUDE_DIR/CLAUDE.md" ] && n_rules=$((n_rules + 1))
[ -f "${CODEX_HOME:-$HOME/.codex}/AGENTS.md" ] && n_rules=$((n_rules + 1))
[ -f "${GEMINI_HOME:-$HOME/.gemini}/config/plugins/comad-world/rules/AGENTS.md" ] && n_rules=$((n_rules + 1))

bad=0
report() {
  if [ -z "$2" ]; then
    echo "   • $1: 가이드에 숫자 표기 없음 (실측 $3) — 태그를 추가하세요"; bad=1
  elif [ "$2" != "$3" ]; then
    echo "   • $1: 가이드 $2 vs 실측 $3  ← 불일치"; bad=1
  else
    echo "   • $1: $3 (일치)"
  fi
}

echo "check-pages-counts: 가이드 표기 vs 실측"
report "훅 카탈로그(pre-tool-use+stop)" "$say_hooks" "$n_hooks"
report "통합 스킬(core/skills)"        "$say_skills" "$n_skills"
report "클라이언트 헌법(3-client)"     "$say_rules"  "$n_rules"

if [ "$bad" = "1" ]; then
  cat <<MSG

⛔ check-pages-counts: 공개 가이드의 개수가 실제와 다릅니다.
   고칠 곳: $GUIDE
     - 히어로 태그(tag.hooks / tag.skills / tag.rules)와 h1
     - 좌측 TOC(toc.hooks / toc.skills / toc.rules)와 각 섹션 h2/h3
     - 표 본문 및 EN/KO 사전 양쪽 (inline 1 + dict 2 = 3곳)
   한 번만 넘기려면: COMAD_SKIP_PAGES_SYNC=1 git push

MSG
  exit 1
fi

echo "✓ check-pages-counts: 가이드 표기와 실측이 일치합니다."
exit 0
