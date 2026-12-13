---
name: prompt-enhancer
description: "모호한 작업 요청을 목표·문맥·제약·산출물로 정리한다. 프롬프트 개선 요청이나 해석 차이가 중요한 짧은 요청에 사용한다."
---

# prompt-enhancer
Clarify the intended task without expanding it. Organize the request into target, relevant context, constraints, and expected deliverable. Infer a technology stack or existing convention from the actual project instead of inventing one. Preserve exact strings, accepted decisions, and user-specified tools.

When the user asks for a rewritten prompt, return the improved prompt. When the user asks for action, use the structure to guide execution rather than replacing the task with a prompt-writing exercise. A short request can be perfectly clear; do not apply a character-count gate or require JSON for every message.

State an important assumption briefly and continue work that does not depend on a missing answer. Ask only for information that materially affects correctness, scope, or the desired result. Never convert a request to inspect into an unrelated implementation or deployment.

Honor a request for literal or unmodified text, including a `!raw:` convention if used. This skill does not install a prompt-submit hook, change global feature flags, or silently inject extra requirements. No extra approval ceremony is needed for ordinary interpretation.


## `pstack` `/sharpen` 심화 규칙 (Make It Deeper, Not Bigger)
프롬프트를 길고 장황하게 늘리는 대신 아래 4가지를 먼저 도출해 **더 깊은(Deeper) 작업 지시**로 재작성한다:
1. 이 분야의 최고 전문가가 요청받지 않았더라도 당연히 수행할 핵심 단계는 무엇인가?
2. 요약된 2차 자료가 아닌 가장 원시적인 원본 재료(Rawest material: 실제 소스, 로그, 프로파일, 커밋 기록)는 무엇인가?
3. 사용할 구체적인 방법론과 검증 도구는 무엇인가?
4. 에이전트나 사용자의 주관이 아닌, 결과가 옳음을 증명할 외부의 객관적 체크(Outside check)는 무엇인가?
- 실험으로 결판낼 수 있는 선택지는 에이전트가 직접 프로토타입을 돌려 관찰 결과로 추천하게 하고, 실험으로 결정할 수 없는 순수 제품·취향 선택만 사용자에게 남긴다.
