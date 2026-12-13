# 조사 근거와 강의 대응표

확인일: 2026-11-01. 목적: 공개 강의의 제작 방법을 Comad의 향후 게임 제작 절차로 전환한다.

## 확인 범위

- [요청한 강의 소개](https://fastcampus.co.kr/biz_online_opneai)의 공개 HTML과 공개 세부 커리큘럼 데이터를 확인했다. 웹 검색에는 [동일 강의의 next 주소](https://next.fastcampus.co.kr/biz_online_opneai)도 노출된다.
- 페이지가 연결한 [공식 교육과정소개서 PDF](https://cdn.day1company.io/prod/uploads/202610/160732-1893/-패스트캠퍼스--교육과정소개서-openai-게임-해커톤-대상·리니지-이터널-pm의-1인-ai-게임-제작의-모든것.pdf)를 내려받아 텍스트를 확인하고 일부 페이지를 렌더해 대조했다. 13쪽, 소개서 수정일 2026-10-20.
- 유료 강의 영상·실습 코드·수강 자료는 열람하지 않았다. 강의를 수강 완료하거나 내부 구현을 검증한 상태가 아니다. 홍보상의 수상·경력은 본 설계의 품질 증거로 사용하지 않는다.
- 공개 목록은 10파트·36챕터·106클립, 약 15시간이다. Part 1~4는 재생 시간이 표시되고 Part 5~10은 공개 예정이다. 안내 일정은 10/30, 11/13, 11/27이며 실제 후속 공개 여부는 재확인이 필요하다. [강의 소개](https://fastcampus.co.kr/biz_online_opneai)

원문 전체와 106개 제목은 저장소에 복제하지 않았다. 아래 학습 주제는 요약이며, 오른쪽 운영 방안은 **Comad의 설계 제안**이다. 이후 문서의 수치·구조·게이트도 별도 표기가 없으면 제안이다.

## 10파트를 운영 체계로 전환

| 파트 / 클립 수 | 공개 주제 요약 | Comad에서 사용할 산출물 |
|---|---|---|
| 1 / 6 | 아이디어·작업 환경·기본 규칙 | 프로젝트 브리프, 핵심 경험·제외 범위 |
| 2 / 7 | 전투·적 행동·승패 | 핵심 플레이 프로토타입, 행동·종료 규칙 |
| 3 / 3 | 버전 보관·복원 | 정상 빌드 기준점, 복구 절차 |
| 4 / 7 | 직업·보스·회복 확장 | 콘텐츠 데이터, 역할·상성·확장 회귀 |
| 5 / 11 | 요청 분할·판단·인계 | 작업 계약, 원본 파일표, 결정·인계 기록 |
| 6 / 14 | 정보 전달·타격감·지형·조정 도구 | 이벤트 타이밍표, 조정 데이터, 전술 비교 |
| 7 / 25 | 아트 기준·캐릭터·배경·UI·통합 | 아트 기준서, 자산 승인 공정 |
| 8 / 7 | 재현·데이터 검사·자동 전투 | 회귀 묶음, 오류 탐지 시험, 밸런스 실험 |
| 9 / 16 | 도입부·영상·신규 사용자·웹 공개 | 첫 플레이 관찰, 미리보기 검수, 피드백 기록 |
| 10 / 10 | Windows 포장·상점·업로드 | 플랫폼 빌드 검증, 출시 체크리스트 |

출처: [강의 공개 커리큘럼](https://fastcampus.co.kr/biz_online_opneai), [공식 소개서](https://cdn.day1company.io/prod/uploads/202610/160732-1893/-패스트캠퍼스--교육과정소개서-openai-게임-해커톤-대상·리니지-이터널-pm의-1인-ai-게임-제작의-모든것.pdf). 표의 학습 주제를 넘어 구체적인 강의 설명을 추정하지 않는다.

## 채택할 제작 방법과 보완할 공백

공개 소개는 작업을 **현재 상태·바꿀 것·유지할 것·완료 조건**으로 요청하고, 구현 결과를 플레이로 검사하며 복구·문서화하는 방식을 설명한다. 이를 [작업 요청서](templates/work-order.md)의 기본 구조로 채택한다. [공개 제작 흐름](https://fastcampus.co.kr/biz_online_opneai)

소개서의 조정 도구·아트 규격·자동 전투 주제는 각각 반복 비용 절감, 결과의 일관성, 조건을 통제한 비교의 출발점으로 해석했다. 이것은 공개 목차에 대한 분석이며 영상에서 다룬 구현 품질의 판정이 아니다. [교육과정소개서](https://cdn.day1company.io/prod/uploads/202610/160732-1893/-패스트캠퍼스--교육과정소개서-openai-게임-해커톤-대상·리니지-이터널-pm의-1인-ai-게임-제작의-모든것.pdf)

전문 제작에 필요한 다음 항목은 공개 목차만으로 충분한 깊이를 확인할 수 없어 공식 문서와 별도 설계로 보완했다. 강의에 없다고 단정하지 않는다.

| 보완 항목 | 운영 설계에서의 처리 |
|---|---|
| 투자·범위 통제 | 대표 장면의 실제 단위 비용, 위험 목록, 단계별 계속/축소/중단 판단 |
| 기술·데이터 계약 | 규칙/표현 분리, 고유 ID, 저장 형식 버전, 빌드 출처 |
| 품질 검증 | 실제 대상 기기, 저장 호환, 접근성, 성능, 전체 진행 회귀 |
| 사람의 재미 판단 | 처음 보는 플레이어 관찰과 선택의 이유, 봇 결과와 분리 |
| 콘텐츠 양산 | 아트·음향·번역 기준서, 원본·생성물·승인물 연결 |
| 출시·사후 운영 | 상점과 빌드 일치, AI 자산 기록, 복구·핫픽스·세이브 보호 |

## 공식 보완 자료

아래는 문서를 실제 열어 확인한 사실이다. 문서 버전과 서비스 정책은 게임 착수·출시 전에 다시 확인한다. 표의 운영 적용은 Comad의 제안이다.

| 출처 | 확인한 범위 | 운영 적용·주의 |
|---|---|---|
| [Phaser 소개](https://docs.phaser.io/phaser/getting-started/what-is-phaser) | 웹 기술 기반 2D, JS/TS, 별도 도구로 네이티브 포장 | 웹 2D 후보. 3D 기능·플랫폼 지원을 자동 가정하지 않음 |
| [Godot stable CLI](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html) | headless 내보내기, preset 이름, export template 필요 | 엔진·템플릿·preset 고정. `stable` 링크 자체는 버전 고정이 아님 |
| [Unity 6000.3 테스트 CLI](https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/test-framework-introduction/running-tests/run-tests-from-command-line) | batchmode 테스트와 결과 파일 경로 | 선택 버전의 테스트 결과를 증거화. 실제 플레이 별도 |
| [Unreal 자동 테스트](https://dev.epicgames.com/documentation/unreal-engine/run-automation-tests-in-unreal-engine) | CLI 테스트와 JSON·HTML 보고서, 확인 당시 5.8 문서 | 엔진 버전·플러그인에 맞춰 실행 계약 확정 |
| [Unreal 게임 기능](https://www.unrealengine.com/uses/games) | 3D·애니메이션·월드·오디오·네트워크 도구 | 3D 후보 근거. 소규모 팀의 생산성 보장은 아님 |
| [Electron 보안](https://www.electronjs.org/docs/latest/tutorial/security) | 격리·샌드박스·탐색 제한·IPC 검증 | Windows 포장 시 권한 경계 점검 |
| [XAG 101 텍스트](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/101) | 가독성·크기 조절·확대 대응 | 실제 해상도·문자·언어에서 확대 검수 |
| [XAG 107 입력](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/107) | 대체 입력·재매핑·과도한 반복/유지 입력의 장벽 | 키보드 등 선택 입력으로 전체 흐름 점검 |
| [Steam Playtest](https://partner.steamgames.com/doc/features/playtest) | 본 게임에 연결된 별도 appID, 참여 통제 | 외부 테스트 확대 시 후보. 현재 생성하거나 배포하지 않음 |
| [Steam 콘텐츠 설문](https://partner.steamgames.com/doc/gettingstarted/contentsurvey?language=english) | 플레이어가 소비하는 AI 생성 출시 콘텐츠, 런타임 생성의 가드레일 설명 | 자산 기록과 실제 빌드에 맞춰 작성. 설문이 권리·출시 승인을 보장하지 않음 |
| [Steam 출시 절차](https://partner.steamgames.com/doc/store/releasing) | 상점·빌드 체크리스트/심사, Coming Soon 최소 2주, 수동 출시 | 일정과 출시에 필요한 실제 권한을 프로젝트별 확인 |
| [Steam 심사](https://partner.steamgames.com/doc/store/review_process) | 지원 OS 실행, 표기 기능 구현, 통상 3~5영업일·최소 7영업일 여유 권고 | 상점 주장과 빌드 대조, 심사 기간을 보장 일정으로 쓰지 않음 |
| [Steam Onboarding](https://partner.steamgames.com/doc/gettingstarted/onboarding) | 등록·신원·세금·결제, 첫 몇 타이틀의 앱 비용 결제 후 대기기간과 Coming Soon 기간 | 출시 일정의 독립 조건을 기록하고 실제 계정별 가능일 재확인 |
| [Steam Cloud](https://partner.steamgames.com/doc/features/cloud) | Auto-Cloud 경로·사용자별 구분, 기기별 설정 제외 권고, 다른 PC·지원 OS 테스트 | 해당 기능 선택 시에만 저장 동기화·충돌·기기 간 재개 검증 |

XAG는 접근성 설계 참고 자료로 사용하며 이 문서의 점검으로 인증이나 법적 준수를 판정하지 않는다. AI 설문은 단순 개발 효율 향상 전체를 동일하게 취급하는 대신 출시 콘텐츠를 중심으로 설명한다. 코드 보조만 썼다는 이유로 모든 AI 콘텐츠를 일괄 기재하거나, AI로 만든 아트·번역을 기록에서 누락하지 않는다. [Steam 설문](https://partner.steamgames.com/doc/gettingstarted/contentsurvey?language=english)

## 재확인할 항목

- 2026-11-13과 11-27 이후 공개 목차·소개서 변경 여부를 재확인한다. 자동 재확인 일정은 생성하지 않았다.
- 사용자가 합법적으로 제공한 영상 노트·실습 산출물이 생기면 현재 요약과 대조한다. 비공개 내용을 추정해 채우지 않는다.
- 엔진이 정해지면 해당 고정 버전의 라이선스·빌드·테스트·성능 문서를 추가한다. 이번 조사에는 실제 엔진 성능 비교 실험이 없다.
- 첫 대표 장면 결과로 임계치·작업 크기·역할 분담을 갱신한다. 문서상의 제안을 관측값으로 바꾸어 기록한다.

## 이 문서 패키지의 검증

### v0.1 최초 검수

- Markdown lint: 문서 8개와 루트 README, 총 9개 파일에서 오류 0건.
- 내부 파일 링크 28개와 로컬 제목 앵커의 존재를 확인했다.
- 독립 리뷰에서 G0에도 빌드 증거를 요구하던 공통 규칙을 발견해 문서/실행 증거로 구분했고, 수정 재검토 후 차단 결함이 남지 않았다.
- 이 결과는 문서의 정합성 검수다. 실제 게임 제작·엔진 실행·성능·플레이 재미·배포는 검증하지 않았다.

### v0.2 재검증과 보완

재검증 범위는 수동 제작에 사용할 문서·템플릿과 공식 출처다. 제작 자동화는 후속 작업으로 유지한다.

- 규칙 기준본이 없어 구현별 해석이 달라질 수 있는 공백을 발견해 [게임 설계서](templates/game-design.md)를 추가하고 G2·작업 요청서에 연결했다.
- 작업별 상한·누적 실제+잔여 예상 비용·범위 변경 판단 기록을 추가했다.
- 적용할 판정 기준을 관찰 전에 고정하고, 알파의 전체 진행과 베타의 콘텐츠 통합·안정화를 구분했다.
- 수동 적용 순서, 저장 환경·클라우드 검증, Steam 등록·대기기간·심사 일정 확인을 보완했다.
- 최종 문서 검증과 독립 리뷰의 상세 기록은 프로젝트 로컬 `.comad/reports/game-studio/2026-11-01/`에 남긴다. 이 기록은 git에 포함되지 않으며 실제 게임의 품질 판정과 구분한다.
