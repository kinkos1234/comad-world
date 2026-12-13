> 현재 전체 구현 상태: [2026-09-10 완료·검증 보고서](docs/COMPLETION-2026-09-10.md). 27개 스킬, PR·CI 로컬 감시와 주간 학습, 지식·dream 통합.

# Comad Astra

2026-09-10 Claude Comad 최신 운영 규칙을 Codex/Astra에 맞게 재구성한 로컬 패키지.
Claude 원본, DB, 크론, 인증 정보는 변경하지 않는다.

## 사용

설치 후 새 Codex 대화에서 자연어 요청 또는 `$comad-sdd`, `$comad-taste`,
`$comad-handoff`, `$comad-learn`, `$comad-sync`를 사용한다.
프로젝트를 열고 "이어서 해줘"라고 하면 Claude 메모리 색인·프로젝트 메모리·최신
인수인계를 자동 조회하고 관련 파일을 읽도록 전역 지침이 연결돼 있다. 처음 프로젝트
작업을 시작할 때도 같은 절차를 수행한다. 프로젝트를 특정하지 않은 일반 대화에서는
무관한 프로젝트를 추측하거나 전체 메모리를 읽지 않는다.
기본 설정이 이미 `gpt-6-astra`인 이 PC에서는 모델 변경이 필요 없다.
CLI에서 명시적으로 선택하려면 `codex -p astra`를 사용한다.

설정·스킬·에이전트는 **새 세션**부터 다시 로드한다. 네이티브 훅은 `/hooks`에서
새 정의를 검토하고 신뢰해야 실행될 수 있다. 설치기는 신뢰를 우회하지 않는다.
CLI 훅 계약 기준이며 앱에서의 실제 발동은 별도 확인 대상이다.
메모리 연결은 **전역 AGENTS 지침 + SessionStart 위치 안내** 두 경로로 작동한다.
새 훅의 신뢰가 보류돼도 새 세션의 전역 지침이 조회·읽기 절차를 수행한다.
현재 열린 대화에는 지침이 즉시 다시 로드된다고 가정하지 말고 새 대화를 연다.

## 설치와 복구

Python 3.11 이상, git, macOS/Linux가 필요하다. 추가 런타임 패키지는 없다.

```sh
cd ~/Programmer/01-comad/comad-world/adapters/astra
python3 -m unittest discover -s tests -v
python3 install.py                     # 변경 계획만 출력
python3 install.py --apply             # 백업 후 설치
python3 install.py --doctor
python3 install.py --rollback ID       # 설치 출력의 ID 사용
```

백업은 `${CODEX_HOME:-~/.codex}/.comad/astra/backups/ID/`에 저장된다.
기존 스킬의 symlink도 원래 형태로 보존한다. 롤백은 이후 편집된 파일이 있으면
어떤 파일도 복원하기 전에 중단한다. 생성된 학습 기록은 설정 롤백으로 삭제하지 않는다.
관련 없는 config.toml·MCP·다른 훅은 유지한다. `.bak*` 스킬은 발견 경로 밖으로 보관한다.
모델 분담은 Astra 총괄·Sol 구현이며 `agent-models.json`에 등록된 전문 역할에 설치기가 모델을 적용한다. 기존 역할 지침과 사고 수준은 보존한다. `comad-routine`은 좁고 검증 가능한 반복 작업용 Luna 역할이다. 미분류 역할은 부모 모델을 상속하며, 작은 작업은 직접 수행한다. 메인 모델 자동 전환이 아니라 생성 시 역할·모델을 선택하는 방식이다.

## 훅의 범위

- SessionStart: Claude/프로젝트 메모리와 최근 인수인계의 경로 안내, 최초 관찰 시 git 기준점 생성.
- Stop: 기준점 이후 fix/feat 커밋의 해시·종류·저장소만 Codex 전용 큐에 기록.
- 한 번에 새 기록 50개, 나머지는 다음 Stop에 이어서 처리. git 읽기 실패 시 기준점 유지.
- 작업 사본별 잠금으로 학습 기록을 직렬화. 비 git 프로젝트도 메모리 연결은 가능하나 git 학습 수집은 생략한다.
- 대화 전문·커밋 메시지·diff를 큐에 복제하지 않고 자동 학습·규칙 승격·외부 전송도 하지 않는다.

예전 Comad guard가 감싼 문자열 기반 완료·배포·도구 차단 훅은 등록에서 제외한다.
원본 스크립트는 남고, hooks.json은 백업된다. 이 패키지는 보안 경계나 QA 통과를
기계적으로 보장하지 않는다. 실제 권한은 Codex 권한 정책, 검증은 프로젝트 기준을 따른다.

## 메모리 연결과 보관

`memory_bridge.py --cwd <프로젝트>`는 파일 경로·시각만 반환한다. 실제 관련 내용을
읽는 단계는 에이전트가 수행한다. Claude 원본은 수정하거나 Codex에 통째로 복사하지 않는다.
같은 레포의 Git worktree는 원본 체크아웃의 메모리를 공유해 찾는다. 학습 기준점은
작업 사본별로 유지해 서로 다른 HEAD를 섞지 않는다. 정확한 경로 대응이 없으면 빈 결과를
보고하며, 이름이 비슷한 레포로 자동 연결하지 않는다. 이전/개명한 프로젝트는
`comad-memory`에 설명된 `memory-sources.json`의 명시적 별칭으로 연결할 수 있다.

`comad-handoff`는 프로젝트에 저장한 인수인계를 Codex 전용
`.comad/astra/handoffs/<repo-key>/`에도 보관한다. 일회용 작업 사본 삭제 후에도 재조회된다.
저장은 실제 인수인계 파일을 작성했을 때 수행하며 모든 대화를 자동 수집하는 방식은 아니다.

`install.py --doctor`는 마지막 훅 실행 메타데이터와 전역 AGENTS를 가리는 override 파일
유무를 보여 준다. 기록은 명령 실행을 관찰한 것이며 데스크톱 발동이나 신뢰 상태를 인증하지 않는다.
자세한 필요성 판단은 [후속 검토](docs/ASTRA-FOLLOWUP.md)에 있다.

## 최신 원본 추적

```sh
python3 audit.py             # 원본 변경과 끊긴 참조 검사
python3 audit.py --snapshot  # 검토한 변경을 새 기준으로 기록
```

원본·변환·보류 범위는 [마이그레이션 기록](docs/MIGRATION.md)에 정리했다.
전체 Claude 시스템을 그대로 복제하지 않고 현재 Codex에서 사용할 운영 흐름을 이식한다.

참고: [사용자 제공 Kimi 마이그레이션 가이드](https://hugh-kim.space/kimi-migration-guide.html)의
인벤토리·참조 점검·단계별 검증·유지보수 접근을 반영했다. 해당 문서의 Kimi 명령,
전체 폴더 삭제와 경로 일괄 치환은 사용하지 않는다.
Codex 계약은 [훅](https://learn.chatgpt.com/docs/hooks),
[전문 에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents)를 확인했다.

## 이 PC의 설치 기록

초기 설치 ID: `20260910T102708Z-9938eda3`. 199개 경로를 백업 후 변경했다.
스킬 20개 검증과 동작 테스트 16개가 통과했고, 네이티브 Astra 프로필 로딩을 확인했다.
상세 증거는 [.qa-evidence.json](.qa-evidence.json), [독립 검토](.second-opinion.md)에 있다.
라이브 훅 발동은 새 세션에서 `/hooks` 신뢰 후 확인할 항목이다.

```sh
python3 install.py --rollback 20260910T102708Z-9938eda3
```

후속 메모리 연결 설치 ID: `20260910T110705Z-42ee28f4` (6개 경로).
현재 동작 테스트 **30개**, 스킬 검증 **20개** 통과. 기존 Astra 프로필과 훅 신뢰 기록을
보존했다. 후속 변경만 되돌릴 때는 아래 명령을 사용한다. 초기 설치까지 되돌리려면
후속 변경부터 역순으로 복구해야 하며, 그 뒤 편집한 파일이 있으면 충돌로 중단된다.

```sh
python3 install.py --rollback 20260910T110705Z-42ee28f4
```

## Dream 자동 정리

`dream`, `꿈꿔`, `comad-sleep`, `$comad-dream`으로 현재 프로젝트 메모리를 병합·압축·보관한다. Codex 메모리 작성 후에도 전역 지침이 이 절차를 연결한다. Stop 훅은 완전 중복과 색인만 자동 정리하며, 의미 판단은 실행 중인 Astra가 수행한다. 별도 백그라운드 LLM이나 일정은 없다.

원본은 memory 디렉터리 `.dream/runs/<run>/backup/` 및 `archives/<run>/`에 보관한다. `dream.py restore --directory <memory-dir> --run <run>`으로 복구하며 후속 변경 충돌은 보존한다. 자동 Stop 점검을 끄려면 Codex 상태의 `.comad/astra/dream-config.json`에 `{"enabled":false}`를 저장한다. Claude 원본은 계속 읽기 전용이다.
