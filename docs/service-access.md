# 시민이 쓰는 AI에 공공정보를 연결할 수 있을까

2026-12-26 공개 자료 검토 · 독립 프로젝트. 확인 범위는 아래 링크의 상품과 경로에 한정한다. 미확인은 지원 불가나 무료를 뜻하지 않는다.

## 먼저 고를 수 있는 경로

| 서비스와 공식 근거 | 시민 계정·모바일 | 시민의 AI에서 가능한 일과 비용 | 외부 처리와 중단 조건 |
| --- | --- | --- | --- |
| [Solar Chat](https://solar-chat.upstage.ai/chat) | 웹 대화, 모바일 로그인 조건 미확인 | 외부 이동 후보. 기존 이용권의 앱 연동·도구 등록·요금 미확인 | [처리방침](https://www.upstage.ai/privacy-policy/updated-nov-30-2026-ko) 적용 범위와 대화 보관 기간 재확인 |
| [네이버 AI탭](https://www.navercorp.com/media/pressReleasesDetail?seq=10034429) | 모바일·PC 검색, 로그인 범위 미확인 | 네이버 안의 서비스 연결을 확인했다. 외부 앱 호출·임의 MCP 등록·요금 미확인 | 질문 보관 기간 미확인 |
| [카카오 톡톡박사](https://www.kakaocorp.com/page/detail/12228) | 카카오톡 안에서 에이전트 사용 | 외부 앱 호출·개인 도구 추가·상품별 비용 미확인 | 연결 대상별 보관 기간 미확인 |
| [ChatGPT Pro](https://openai.com/chatgpt/pricing/) | 유료 구독. [개인 시험 기록](progress.md)만 존재 | 구독 포함량과 개발자 API를 분리한다. 일반 공개 앱의 사용권이나 무제한 호출로 확대하지 않는다 | 보관 설정과 추가 지출 한도 재확인 전 보류 |

외부 이동은 안내만 제공한다. 질문이나 조회 결과를 URL에 넣지 않는다. 계정 세션을 복사하지 않는다.

## 개발자가 연결하는 경로

| 후보 | 인증과 비용 | 도구 방향과 데이터 경계 |
| --- | --- | --- |
| [마켓플레이스 MCP](https://www.be-myagent.ai/mcp/marketplace-mcp) | 읽기 6종 무료 표시. [카카오 계정과 상품을 허용한 키](https://docs.be-myagent.ai/user-guide/tutorials/mcp-connect) 필요 | 우리 앱이 마켓 상품을 조회한다. 시민 도구 등록이나 AI 호출 증거는 없다. 검색어 보관 미확인 |
| [정부 혜택 지원금 찾기 1.0.0](https://www.be-myagent.ai/agents/af-agent-c80c2978) | 기본 메시지 무료, Trial 최대 5건. [별도 Agent 권한과 상품 주소](https://docs.be-myagent.ai/user-guide/agent/external-call) 필요 | 질문을 외부로 전송한다. 상품 표기는 결과 1일 보관·학습 미사용. 입력 보관과 시민 MCP 호출은 미확인. 실제 소득·가구 정보 금지 |
| [Solar API](https://console.upstage.ai/docs/getting-started) | 개발자 키와 [모델별 사용료](https://www.upstage.ai/pricing/api) | [모델 기능](https://console.upstage.ai/docs/models/solar-mini-4-5)과 소비자 서비스 권한을 분리한다. 앱이 도구 요청을 검증해야 한다. 보관·학습 조건 확정 전 전송 금지 |
| [CLOVA Studio](https://api.ncloud-docs.com/docs/en/ai-naver-clovastudio-summary) | API 키, [모델·용도·토큰별 과금](https://guide.ncloud-docs.com/docs/clovastudio-spec) | [함수 호출](https://api.ncloud-docs.com/docs/en/clovastudio-chatcompletionsv3-fc) 결과를 앱이 검증하고 도구를 실행한다. AI탭 이용권과 별개다. 보관 기간 미확인 |

개발자 경로의 iPhone 직접 연결은 모두 미검증이다. 공용 키를 앱에 넣지 않는다. 공개 상품 조건은 실행 전에 다시 확인한다. 무료 체험 소진, 비용 미확인, 전송 동의 누락, 출처 누락 시 해당 경로를 중단하고 수동 조회를 남긴다.

## 실증 판정

합성 무료 교육 두 건 비교 후 주거 교실을 다시 묻는다. 실제 서비스가 요청한 도구 이름과 허용 인자를 검사한다. 앱이 보존한 ID·원문·기준 시각과 대조하고 지연·누락·빈 결과·종료를 구별한다. 링크 이동, 상품 검색, 모의 응답, 앱이 미리 조회한 결과 요약은 각각 기록한다. 이들만으로 실제 AI의 MCP 선택이나 G3·G5를 통과시키지 않는다.

## 계정 없이 비교하기

저장소 루트에서 Python으로 실행한다. 비용은 상품 표기이며 개인의 잔여량을 나타내지 않는다. 무료 필터에는 무료 기본 메시지와 무료 조회 도구가 함께 나온다. 대화 후보만 보려면 경로도 지정한다.

```sh
python3 -m civic.services
python3 -m civic.services --cost 무료 --route 'Agent API' --json
python3 -m civic.services --cost 무료 --route '개발자 API'
```

두 번째 명령은 지원금 찾기 한 건, 세 번째는 빈 결과다. 모든 항목은 실행 보류 상태다. 결과에는 공식 안내 링크만 있으며 연결 주소나 키를 받지 않는다. 조건이 바뀌면 근거와 목록을 함께 수정하고 검토 전까지 미확인으로 분류한다.

## P1 C · 목록 검사와 모의 연결

`python -m experiments.market_probe --listing`은 위에 연결된 공개 상품 페이지 한 곳만 읽는다. 리디렉션을 따르지 않는다. 도구 이름, 개수, 읽기 권한이나 무료 표시가 변하면 검토를 중단한다. 이 명령은 수동으로 실행하며 CI에서는 실행하지 않는다.

`python -m unittest tests.test_market_probe`는 가짜 전송 계층에서 MCP 초기화, 도구 목록, 고정 상품 조회 한 번을 검증한다. 권한 변화, 다른 상품 응답, 인증 실패, 리디렉션, 호출 제한에서 멈춘다. 실제 키 입력과 운영 서버 호출 기능은 없다. 상품별 사용자 인증 후 실제 결과와 과금 확인은 보류한다.

## P1 D · Solar 형식에서 로컬 도구까지

[공식 도구 호출 안내](https://console.upstage.ai/docs/capabilities/generate/tool-calling)를 기준으로 모델 메시지만 합성했다. `python -B -m unittest tests.test_service_replay`에서 사용자 선택과 일치하는 단일 요청을 실제 로컬 MCP 서버로 보낸다. 무료 교육 두 건을 받은 후 사용자가 선택한 주거 교실 한 건을 다시 조회한다. 모델 본문은 버리고 도구의 근거를 유지한다.

다중 요청, 쓰기, 중복 인자, 선택과 다른 ID는 도구 실행 전에 거절한다. 원문 URL이 비어 있어 확인 필요 상태다. Solar Chat 계정, 원격 API와 실제 모델의 자율 선택은 검증하지 않았다.

## P1 E · 네이버와 카카오의 경계

[CLOVA Studio 호환 API](https://api.ncloud-docs.com/docs/en/clovastudio-openaicompatibility)의 도구 요청 형식을 가정해 로컬 MCP에서 비교·후속 조회·빈 결과를 검사한다. 단일 요청만 수용한다. 실제 모델별 도구 지원과 응답은 미확인이다. 네이버 AI탭과 카카오톡 톡톡박사에는 이 경로를 적용하지 않는다.

[Be My Agent 외부 호출](https://docs.be-myagent.ai/user-guide/agent/external-call)은 대화 입력을 보내는 별도 인터페이스다. 첫 질문과 후속 질문의 예시 본문만 만들고 가짜 세션 식별자를 두 번째에만 넣었다. 특정 상품이 교육 질의를 처리한다는 뜻은 아니다. 이 본문을 도구 요청으로 넘기면 거절한다. 두 실험은 위와 같은 단위 검사로 재현한다.

다음 판정에는 사용자가 승인한 두 실제 서비스의 호출 기록이 필요하다. 보관·과금 범위, 인증 및 전송 동의가 확인될 때까지 원격 실행과 자동 대체를 보류한다.
