# 시민의 AI에서 외부 MCP를 고르기 전에

2026-12-28 · 독립 호환성 실험 · 외부 도구 실행 0건

## 외부 도구를 가져오는 방향

| 확인 항목 | 카카오 PlayMCP | Be My Agent |
| --- | --- | --- |
| 첫 후보 | [한국 축제·행사 안내](https://playmcp.kakao.com/mcp/57774809962032945)의 `search_this_week_festivals` | [마켓플레이스 MCP](https://www.be-myagent.ai/mcp/marketplace-mcp)의 `get_mcp_server` |
| 공개 화면 | 도구 5개. 제공자가 TourAPI 사용을 설명하며 기관 인증과 비용은 미확인 | 무료로 표시된 읽기 도구 6개. 정부 혜택 지원금 찾기 에이전트와 별개 |
| 연결 단위 | [도구함](https://playmcp.kakao.com/llms/mcp-connection-guide.md) · [외부 에이전트 인증 안내](https://app.notion.com/p/PlayMCP-AI-3889b97b488880399088dfd930d129e5?pvs=25) | [상품별 사용 시작과 키 설정](https://docs.be-myagent.ai/user-guide/tutorials/mcp-connect) |
| 시험 주소 | https://playmcp.kakao.com/mcp | https://marketplace-mcp.mcp.be-myagent.ai/mcp |
| 응답 | HTTP 401 | HTTP 401 |

각 주소에 인증 정보 없이 MCP 2025-11-25의 initialize만 전송했다. 리디렉션을 따라가지 않고 상태 코드만 확인했다. 인증 후 목록, 비용 차감, 모바일 연결과 실제 응답은 미검증이다.

## Be My Agent 조회 전 모의 검사

2026-12-29 · 마켓플레이스 MCP의 공개 표를 본뜬 합성 자료를 사용한다. 아래 두 명령은 외부에 접속하지 않는다.

```sh
uv run --offline --no-sync python -B -m experiments.market_probe --mock
uv run --offline --no-sync python -B -m unittest tests.test_market_probe -v
```

| 확인 순서 | 중단 사유 | 모의 상품 조회 |
| --- | --- | --- |
| 공개 표 형식 | 무료 여부나 읽기 권한이 바뀌거나 불명확함. 도구 6종의 이름·개수 불일치 또는 잘린 표 | 0건, 초기화 전 중단 |
| 모의 MCP 목록 | 누락·추가·중복·다음 페이지 또는 어느 한 도구의 읽기 권한 변경·미확인 | 0건 |
| 선택 도구 | `get_mcp_server`의 입력 스키마 누락·변경 또는 새로운 출력 스키마 | 0건 |
| 조회 후 응답 | 오류, 다른 상품, 식별자 누락 또는 서로 다른 응답 내용 | 1건, 결과 폐기 후 재시도 없음 |

모의 계약은 6종 모두 읽기 전용이며 파괴적 변경이 없다고 명시해야 한다. 선택 도구에는 필수 문자열 `slug` 하나만 허용한다. 조건이 맞으면 `get_mcp_server`로 `marketplace-mcp` 자체를 한 번 조회하고 같은 식별자가 돌아와야 통과한다. 이 계약은 합성 검사용이다. 실제 인증, 차감 여부, 운영 승인과 Verified 등급은 확인하지 않았다.

## 인증이 필요한 다음 단계

사용자 동의와 무료 조건 재확인 후 Be My Agent의 해당 상품만 허용한 단기 키로 실제 목록과 권한, 입력 형식을 대조한다. 조건이 달라지거나 확인할 수 없으면 중단한다. 승인된 경우에만 자기 상품 설명 한 건을 조회하고 키를 철회한다. 키는 채팅이나 저장소에 넣지 않는다. PlayMCP는 비용과 도구함의 노출 범위를 확인한 뒤 부산 행사 한 건으로 제한한다. 두 후보의 용도가 달라 답변 품질 비교에는 쓰지 않는다.

## 시민 커넥터를 제공하는 방향

[PlayMCP 개발 가이드](https://app.notion.com/p/PlayMCP-2d89b97b4888808a9e1dc17a13e70187)의 원격 Streamable HTTP와 도구 주석 요구사항을 기준으로 전송만 시험했다. 기존 stdio 서버는 그대로 두고 실험용 목록에만 주석 제목을 추가했다.

```sh
python -B -m experiments.market_compat
```

SDK 클라이언트가 프로세스 내부 ASGI 서버에서 초기화, 목록 확인, 합성 조회를 수행한다. 포트를 열지 않는다. MCP 2025-11-25에서 SYNTH-BUSAN-YOUTH-002의 부분 응답이 별도 stdio 프로세스와 조회 시각을 제외하고 일치했다. 원문 누락은 그대로 유지된다.

공개 도메인, HTTPS 운영, Inspector 검사, 공급자 심사와 등록은 진행하지 않았다. Be My Agent 공급자 등록 요건도 별도 확인이 필요하다. 등록이나 코드 병합으로 Community 등급이 바뀌지 않는다.
