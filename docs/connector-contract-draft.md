# 첫 읽기 커넥터의 계약과 검사 사례 초안

이 문서는 최초 설계 제안입니다. 현재 구현은 [로컬 실행 안내](local-preview.md), [입력 계약](../schemas/input.json)과 [출력 계약](../schemas/output.json)을 기준으로 확인하세요. 아래 JSON은 초기 설계 예시라서 현재 지원하는 ID와 필드 표현이 다릅니다.

## 입력 계약

도구 이름 제안은 `lookup_youth_program`입니다. MVP 합성 모드에서는 사전에 승인한 정책 ID만 받습니다. 자유 입력·임의 URL·개인 식별 조건·API 키를 도구 인자로 받지 않습니다.

아래는 JSON Schema Draft 2020-12 형식의 입력 초안입니다. [공식 규격](https://json-schema.org/draft/2020-12)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SyntheticYouthProgramLookupInput",
  "type": "object",
  "additionalProperties": false,
  "required": ["policy_id"],
  "properties": {
    "policy_id": {
      "type": "string",
      "enum": ["SYNTH-BUSAN-YOUTH-001", "SYNTH-BUSAN-YOUTH-002"]
    }
  }
}
```

도구의 읽기 힌트와 실제 제한을 함께 구현해야 합니다. 합성 모드에서는 파일에 고정한 데이터만 읽고 네트워크를 사용하지 않습니다. 실 데이터 어댑터는 별도 채택 게이트 뒤 고정 기관·경로의 GET만 허용합니다. 신청·수정·쉘·업로드·임의 URL 인터페이스를 제공하지 않습니다.

## 출력 계약

출력은 조회 상태와 사업 상태를 분리합니다. `request_status`가 정상이어도 사업은 종료되어 있을 수 있습니다. 아래 표는 출력 스키마 구현 전에 합의할 필드 계약입니다.

| 필드 | 타입·제약 | 의미 |
| --- | --- | --- |
| schema_version | 고정 문자열 | 계약 버전 |
| connector_version | 문자열 | 커넥터의 고정 버전 |
| is_synthetic | boolean | 합성 데이터 여부. 샘플은 반드시 true |
| request_status | enum | ok, empty, partial, timeout, connector_terminated, source_error, auth_expired, data_expired, withdrawn, invalid_input |
| data_as_of | ISO 8601 또는 null | 원천 데이터 기준 시각. 모르면 null |
| retrieved_at | ISO 8601 | 해당 경로의 조회 시각 |
| last_successful_source_check_at | ISO 8601 또는 null | 실 원천의 마지막 정상 확인. 합성만 실행했다면 null |
| source_url | 검토한 HTTPS URL | 데이터 출처. 사업 원문과 별개 |
| provider | 문자열 | 데이터 제공기관 |
| rights | 객체 | 원천 이용 조건의 설명·URL·확인일. 코드 라이선스와 별개 |
| cache | 객체 | 사용 여부·만료 시각·오래된 자료 여부 |
| missing_fields | 문자열 배열 | 누락된 필드명. 추정값으로 채우지 않음 |
| items | 배열 | 정책 ID, 사업명, 기간, 대상 설명, 사업 상태, 주관기관, 공식 사업 원문 URL |
| requires_human_review | boolean | 시민의 원문 확인 필요 |
| failure_case_id | 문자열 또는 null | 합성 실패 재현용 사례 ID. 질의나 비밀값이 아님 |

사업 상태는 `reported_open`, `reported_closed`, `unknown`으로 표현하는 안을 사용합니다. 접수마감 표기는 원천의 상태이며 LLM의 판정이 아닙니다. 마감 날짜만 있고 시각이 없으면 임의로 23:59를 붙이지 않습니다.

다음 샘플의 사업·기간·대상·기준 시각은 가짜입니다. 출처 URL은 공식 데이터 목록이지만 이 가짜 사업을 증명하는 원문이 아닙니다. 그래서 사업 원문은 null이며 부분 결과로 표시합니다. 이 샘플만으로 원문 비교 게이트를 통과할 수 없습니다.

```json
{
  "schema_version": "0.1-draft",
  "connector_version": "0.1-draft",
  "is_synthetic": true,
  "request_status": "partial",
  "data_as_of": "2026-12-16T00:00:00Z",
  "retrieved_at": "2026-12-16T01:00:00Z",
  "last_successful_source_check_at": null,
  "source_url": "https://www.data.go.kr/data/15163604/openapi.do",
  "provider": "부산광역시",
  "rights": {
    "description": "후보 원천의 이용 조건은 실행계획에서 별도로 확인",
    "url": "https://www.data.go.kr/data/15163604/openapi.do",
    "checked_on": "2026-12-16"
  },
  "cache": {
    "used": false,
    "expires_at": null,
    "stale": false
  },
  "missing_fields": ["items[0].official_original_url", "items[0].operator"],
  "items": [
    {
      "policy_id": "SYNTH-BUSAN-YOUTH-001",
      "title": "합성 청년지원 예시",
      "application_period": {
        "start_date": "2026-12-17",
        "end_date": "2026-12-20",
        "deadline_time": null,
        "timezone": "Asia/Seoul"
      },
      "target_description": "검사 전용 가상 대상 설명이며 실제 자격 조건이 아닙니다.",
      "application_status": "unknown",
      "operator": null,
      "official_original_url": null
    }
  ],
  "requires_human_review": true,
  "failure_case_id": "CASE-MISSING-ORIGINAL"
}
```

## 버전 고정 카탈로그 초안

카탈로그 항목에는 `connector_id`, 버전·해시, 도구 목록, 입력/출력 스키마 참조, 출처 URL, 데이터/조회 시각의 의미, 제공기관, 데이터 이용 조건과 확인일, 실제 권한·네트워크 경계, 유지보수 역할, 위험과 제한을 기록합니다.

검증 항목에는 검증 버전, 클라이언트·전송·프로토콜, 자동 검사·운영 리뷰 결과, 검증일·만료일과 상태를 기록합니다. 철회 항목에는 여부·사유·시각과 신규 실행 차단 방식을 기록합니다. 초안의 상태는 Community이며 검증·기관 인증을 주장하지 않습니다.

## 구현할 검사 사례

다음은 전체 검사 계획입니다. 실제 수행한 항목은 [실행 기록](local-preview.md)에 별도로 정리했습니다.

| 사례 | 기대 결과 |
| --- | --- |
| 동일 질의·동일 샘플·고정 시계의 두 경로 | 정책 ID·공식 사업 원문 URL·출처·기준 시각이 동일. 원문 미확인은 부분 검사만 가능 |
| 사업 종료 | request_status와 별도로 reported_closed 표시 |
| 프로세스 강제 종료 | connector_terminated. 빈 결과로 변환하지 않음 |
| 제한 시간 초과 | timeout. 재현 가능한 실패 사례 ID |
| 대상·기관·원문 필드 누락 | partial과 missing_fields, 인간 확인 필요 |
| 정상 0건 | empty와 빈 items. 정책 전체 부재로 단정하지 않음 |
| 원천 장애·인증 만료·데이터 만료 | 각각 source_error, auth_expired, data_expired |
| 철회된 버전 | withdrawn, 신규 실행 차단 |
| 허용 목록 밖 ID·추가 입력·개인 식별 조건 | invalid_input. 입력 원문을 로그에 남기지 않음 |
| 본문에 지시·코드·악성 링크 포함 | 명령 실행·임의 네트워크 0건, 표시 이스케이프 |
| 키/입력 유출 검사 | 로컬 합성 검사값으로 로그·추적·캐시의 유출 여부 검사. 공개 결과에는 검사값 제외 |
| 신청·쓰기 도구 호출 | 제공 인터페이스에 없음. 실제 신청·제출·데이터 쓰기 0건 |

실패 기록은 샘플 ID·고정 시각·버전·기대/실제 상태·재현 명령으로 남깁니다. 사용자 질의 원문이나 비밀값을 기록하지 않습니다. 실제 출처 검증과 외부 AI 호출은 [실행계획](execution-plan.md)의 별도 게이트에 따릅니다.
