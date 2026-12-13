---
name: comad-unslop
description: "코드에서 서술형 주석·우회 변명·린트/타입 억제를 제거(comment-sicko 연동)하고, 문서·PR·보고서에서 AI 상투어와 장황한 표현을 제거(unslop & technical-writing)한다."
---

# Comad Unslop (`pstack` `/no-comments` + `/unslop` + `/technical-writing`)

코드와 산문 양쪽에서 AI가 만들어낸 군더더기(Slop)를 걷어낸다.

## Part 1: 코드 슬롭 & 주석 제거 (`/no-comments`)

1. 대상 파일 또는 현재 diff에 대해 `comment-sicko` 서브에이전트를 실행하거나 동일한 엄격 기준으로 감사한다.
2. **생존 허용 주석(Keep List 5종)**:
   - 라이선스/법적 헤더
   - 수정 불가능한 외부 의존성·플랫폼·프로토콜의 증명된 비자명한 제약
   - 스타일 전용 `prettier-ignore`
   - 공개 API 계약을 정의하는 독스트링
   - 코드로 표현 불가능한 외부 제약의 이슈/RFC 링크
3. **즉시 정리 및 `MUST KILL` 리팩터링**:
   - 내레이션 주석, 배너, 주석 처리된 코드는 즉시 삭제한다.
   - 우리 코드의 기이한 동작을 변명하는 주석(`IMPORTANT`, `do not remove`, `fine for now`)과 정확성/안전성 규칙 억제(`@ts-ignore`, `eslint-disable`)는 단순 주석 복원이 아니라 **주석 없이도 동작이 자명하도록 죽은 경로 삭제·함수/타입 재설계·실제 API 사용으로 근본 원인을 수정**한다.
   - 지켜야 할 도메인 제약 주석은 타입·런타임 체크·테스트·CI 린트로 인코딩(`encode-lessons-in-structure`)한 뒤 주석을 지운다.

## Part 2: 산문·문서·PR 슬롭 제거 (`/unslop` & `/technical-writing`)

보고서, README, ADR, PR 설명, 커밋 메시지에서 아래 AI 패턴을 제거한다:
- 의미 없는 분사구문 꼬리("...하며 신뢰성을 보장합니다", "highlighting...", "ensuring...") 삭제
- 모호한 권위 인용("전문가들에 따르면") 및 추상 은유 명사(substrate, paradigm, flywheel, north star, nexus, harness) 대신 구체적 메커니즘과 수치 명시
- AI 상투 어휘(delve, crucial, pivotal, testament, underscore, vibrant, "단순히 X가 아니라 Y입니다") 금지
- 장식용 이모지, 문장 중간 연결용 콜론/긴 대시(em-dash), 챗봇 인사말("도움이 되었기를 바랍니다") 금지
- 한 문장에 하나의 생각만 담고, 능동태로 행위자와 실제 수치를 명시한다.
