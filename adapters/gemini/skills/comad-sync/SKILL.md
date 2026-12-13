---
name: comad-sync
description: "Claude Comad 변경분을 확인하고 Astra 운영 패키지를 갱신한다. Comad 동기화·마이그레이션·하네스 업데이트 요청에 사용한다."
---

# Comad Astra 유지보수

유지보수 소스는 `~/Programmer/01-comad/comad-world/adapters/gemini`이다. `python3 audit.py`로 Claude 지침·스킬·에이전트의 기준 해시 대비 변경 목록과 Astra 내부 참조를 확인한다. 원본 내용은 필요한 변경 파일만 읽는다. 감사 결과는 동기화 대상 후보이며 원본 전체를 덮어쓰라는 지시가 아니다.

변경을 Codex의 현재 실제 도구·스킬·훅 계약에 맞춰 패키지에 반영한다. Claude 전용 모델, API, 상태 디렉터리를 단순 치환하지 않는다. 설정·자격증명·대화 전문을 복사하지 않는다. 최신 원본과 Astra의 의도적인 차이는 `docs/MIGRATION.md`에 남긴다.

`python3 -m unittest discover -s tests -v`로 설치·복구·기록 동작을 검사한다. 스킬 변경은 설치된 skill-creator의 검증기로 확인한다. `python3 install.py`는 쓰기 없는 설치 계획이다. 계획이 요청 범위에 맞으면 `python3 install.py --apply`로 백업 후 반영하고 `python3 install.py --doctor`로 일치 여부를 확인한다. 훅 신뢰나 다른 도구의 승인 저장소를 직접 수정하지 않는다.

검토한 원본 변경까지 반영되거나 보류 이유를 기록한 후에만 `python3 audit.py --snapshot`으로 새 기준을 저장한다. 복구는 설치 결과의 ID로 `python3 install.py --rollback ID`; 설치 뒤 사용자가 바꾼 파일은 충돌로 남겨 보존한다. 자동 동기화 일정은 생성하지 않는다.
