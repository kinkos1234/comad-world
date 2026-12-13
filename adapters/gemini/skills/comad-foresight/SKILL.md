---
name: comad-foresight
description: 축적 지식과 최신 근거를 10개 전략 렌즈로 분석해 반증 가능한 예측·관찰 지표·실무 액션을 만든다. 사실과 해석을 구분한다.
---

# Foresight
Start with the user's topic, decision and time horizon. Use `comad-recall` when an available knowledge store is relevant; otherwise use supplied documents and current primary sources. Browse for unstable claims and current trends. Do not assume the original brain/eye pipeline, daemon, cluster script, webhook or local model is installed. Read source articles rather than treating an index/snippet as the full evidence. Record publication and event dates separately when they differ.

Read [lenses.md](references/lenses.md) and select the lenses that reveal distinct mechanisms. Ten lenses are prompts for scrutiny, not ten mandatory claims or independent confirmations. Identify affected actors (including buyers, procurement, regulators and operators), incentives, constraints, feedback loops and a plausible counter-explanation. Shared source material across lenses does not increase evidential independence.

Build an evidence pack following [evidence.md](references/evidence.md). Distinguish observations, inference and conditional forecasts; cite each factual premise. Expose data gaps and conflicting sources. Use probabilities only with a defensible basis; otherwise state qualitative confidence. Give a deadline, observable test, invalidation condition and a monitoring signal for each prediction. Recommend reversible actions proportionate to evidence; never claim historical evaluation scores from the original skill as Astra results.

Write a report with scope/as-of date, observed dynamics, useful lens insights, cross-lens patterns, counterarguments, predictions and concrete actions. Attach the evidence pack. Optionally run `python3 scripts/report.py <pack.json> --output <report.md>` for validated evidence/prediction tables, then add the actual analysis. The helper validates source references and forecast fields; it does not establish truth or generate analysis. Its output is an evidence appendix, not a completed strategic report.

A supplied watchlist can inform report mentions and trigger assessments. Updating an external decision queue, sending a message or scheduling recurring reports requires the user's request and an actual callable tool. This skill does not install launchd jobs or reuse Claude credentials.
