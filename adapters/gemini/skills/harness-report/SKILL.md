---
name: harness-report
description: "Astra Comad의 실제 운영·검증·학습 지표를 측정한다. 시스템 점수나 개선 추세 요청에 사용하며 측정 불가 값은 구분한다."
---

# harness-report
Measure outcomes separately from activity. Inspect available Astra state, project evidence, and runtime logs before choosing metrics; do not assume old Loopy collectors or transcript formats work. Define the time window, repository set, numerator, denominator, and missing sources for every metric.

Useful observations include applicable acceptance checks passing, independent reviews completed, pending learning dispositions, repeated observed defects, and first-attempt CI outcomes when accessible. Counts of installed guards or written rules are activity, not demonstrated quality. A fix-commit ratio is only a proxy and needs context about the work mix.

Report unknown values as unavailable. Zero observed incidents without an active detector is not a clean result. Compare trends only across the same schema and scope. If a composite score is requested, expose the formula and calibration limitations; do not inherit historical weights as validated Astra benchmarks.

Write a dated report under `.comad/reports` or the Astra state report directory when requested. Keep token usage separate from quality and distinguish estimated list-price equivalents from actual billing. Do not create monitoring jobs during a one-time report.

Start with `python3 "${GEMINI_HOME:-$HOME/.gemini}/config/plugins/comad-world/skills/harness-report/scripts/status.py"` for installed capability, runtime dependency, hook observation and schedule inventory. It is read-only, never prints auth configuration or memory contents, and deliberately returns no synthetic quality score. Native app automation status remains authoritative if no local automation files are present.
