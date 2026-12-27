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

다음은 무료 표시와 상품별 권한 범위가 명확한 Be My Agent부터 확인한다. 사용자 동의와 비용 재확인 후 해당 상품만 허용한 단기 키로 목록을 대조한다. 권한이 늘거나 목록이 바뀌면 중단한다. 승인된 경우에만 자기 상품 설명 한 건을 조회하고 키를 철회한다. 키는 채팅이나 저장소에 넣지 않는다. PlayMCP는 비용과 도구함의 노출 범위를 확인한 뒤 부산 행사 한 건으로 제한한다. 두 후보의 용도가 달라 답변 품질 비교에는 쓰지 않는다.

## 시민 커넥터를 제공하는 방향

[PlayMCP 개발 가이드](https://app.notion.com/p/PlayMCP-2d89b97b4888808a9e1dc17a13e70187)의 원격 Streamable HTTP와 도구 주석 요구사항을 기준으로 전송만 시험했다. 기존 stdio 서버는 그대로 두고 실험용 목록에만 주석 제목을 추가했다.

```sh
python -B -m experiments.market_compat
```

SDK 클라이언트가 프로세스 내부 ASGI 서버에서 초기화, 목록 확인, 합성 조회를 수행한다. 포트를 열지 않는다. MCP 2025-11-25에서 SYNTH-BUSAN-YOUTH-002의 부분 응답이 별도 stdio 프로세스와 조회 시각을 제외하고 일치했다. 원문 누락은 그대로 유지된다.

공개 도메인, HTTPS 운영, Inspector 검사, 공급자 심사와 등록은 진행하지 않았다. Be My Agent 공급자 등록 요건도 별도 확인이 필요하다. 등록이나 코드 병합으로 Community 등급이 바뀌지 않는다.
