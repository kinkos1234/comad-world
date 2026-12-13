---
name: comad-worklog
description: "장시간 자율 실행이나 다단계 작업에서 의사결정·이유·증거·결과를 단일 TSV(decisions.tsv)로 기록하고 대화 트랜스크립트와 대조 감사한다."
---

# Comad Worklog (`pstack` `/show-me-your-work`)

장시간 자율 실행, 다단계 마이그레이션, 또는 사용자가 자리를 비운 작업에서 검토 가능한 단일 의사결정 추적 로그(`decisions.tsv` 또는 `.comad/worklogs/<task-slug>.tsv`)를 유지한다.

## 1. TSV 포맷 (Append-Only)
`references/decision-log-template.tsv` 헤더를 사용하며, 각 셀은 한 줄로 작성한다. 증거(evidence)는 산문 설명이 아니라 **커밋 SHA, PR 번호, `file:line`, 아티팩트/스크린샷 경로** 같은 포인터만 적는다.

컬럼: `ts` (ISO8601) | `phase` | `decision` | `why` | `evidence` | `result`

기록 헬퍼 실행:
```bash
bash "${GEMINI_HOME:-$HOME/.gemini}/config/plugins/comad-world/skills/comad-worklog/scripts/log.sh" \
  "<logfile.tsv>" "<phase>" "<decision>" "<why>" "<evidence>" "<result>"
```

## 2. 기록 규칙
- 모든 사소한 명령이 아니라 **갈림길 선택, 검증이 끝난 작업 단위, 실패로 인한 방향 전환/되돌리기, 발견된 블로커**만 기록한다.
- **Append-Only**: 이전 판단이 틀렸다면 기존 행을 수정·삭제하지 않고 이를 대체(Supersede)하는 새 행을 추가한다.
- 새로운 세션이나 서브에이전트가 기존 로그를 이어받을 때는 첫 행으로 `phase: start`를 기록한다.

## 3. 인계 전 트랜스크립트 대조 감사
- 작업을 마치고 인계하기 전에 로그의 각 행이 실제 수행한 작업 및 존재하는 증거 경로와 일치하는지 대조한다.
- 빠진 주요 방향 전환이나 기각된 시도가 있으면 행을 추가하고, 독립 검토가 필요한 큰 작업은 `nexus-reviewer`로 의사결정 로그의 약한 증거를 점검한다.
