# iPhone에서 PC 없이 시민 도구를 쓸 수 있을까?

**부분 확인 · G3 보류** (2026-12-19). iPhone 16 Pro 시뮬레이터(iOS 26.5)에서 기기 내부 조회와 모의 브라우저 복귀를 각각 확인했다. 실물 iPhone에서 ChatGPT Pro로 대화하고 모델이 도구를 호출하며 추가 비용이 발생하지 않는지는 아직 확인하지 못했다.

## 확인한 범위

| 검사 | 관측한 결과 |
| --- | --- |
| 기기 내 MCP | [공식 Swift SDK](https://github.com/modelcontextprotocol/swift-sdk/releases/tag/1.0.0)의 앱 내부 전송으로 클라이언트가 서버의 도구 1개를 발견했다. 고정된 입력으로 무료 교육 001·002와 주거 교실 002의 합성 접수 종료 표시를 확인했다. 허용하지 않은 입력은 거부됐다. |
| 시스템 브라우저 | 앱이 기기 내부 주소에 임시 포트를 열고 모의 302 응답을 보냈다. 시스템 인증 브라우저에서 같은 기기의 복귀 경로와 일회성 상태값을 확인했다. 실제 인증 코드나 토큰은 사용하지 않는다. |
| OpenAI 인증 화면 | 별도 임시 빌드에서 공식 계정 로그인 페이지에 프로젝트명이 표시됐다. 로그인 전에 종료했다. 이 저장소의 오프라인 검사에는 외부 인증 요청이 없다. |

이 실험은 [합성 자료](../../fixtures/busan.json)를 읽는 별도 Swift 구현이다. 앱이 직접 두 조회를 요청한다. Python 커넥터의 전체 입출력 계약, 외부 원격 MCP, 외부 앱 호환성이나 모델 선택을 검증하지 않는다. 날짜·상태는 실제 모집 정보가 아니다. 커넥터 등급과 공개 프리뷰는 변경하지 않는다.

## 로컬 재현

개발용 빌드에는 Xcode와 XcodeGen이 필요하다. 실행 중 Mac에서 서버나 모델을 띄우지 않는다.

```sh
cd experiments/iphone
xcodegen generate
mkdir -p CivicProbe.xcodeproj/project.xcworkspace/xcshareddata/swiftpm
cp Package.resolved CivicProbe.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/
open CivicProbe.xcodeproj
```

iOS 18 이상 iPhone 시뮬레이터에서 CivicProbe를 실행한다. 조회 2건과 범위 밖 입력 차단을 확인한 다음 **모의 인증 복귀 검사**를 누른다. 성공하면 ‘모의 복귀 확인’이 보인다. 버튼을 다시 누르면 새 상태값으로 재검사한다. 실제 계정이나 결제 정보는 입력하지 않는다.

## 다음 실기기 시험의 통과 조건

1. 서명된 시험 앱을 실제 iPhone에 설치하고 PC와 연결을 끊는다. [오픈소스 로그인 절차](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)와 [일반 모바일 로그인](https://developers.openai.com/siwc/native-mobile)은 복귀 방식이 다르다. 적용 대상과 이용 조건을 확인하고, 사용자 본인이 로그인과 구독 사용 권한을 각각 승인해야 한다. 인증 정보는 사용자 기기에서만 처리한다.
2. [ChatGPT 사용량 설정](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites)에서 크레딧 사용을 끄고 앱 한도를 100% 미만으로 지정했는지 확인한다. 한도와 추가 과금 차단 여부를 확인할 수 없으면 추론 요청을 보내지 않는다. 유료 API나 다른 모델로 전환하지 않는다.
3. ‘무료 교육 두 개를 비교해 줘’ 다음에 ‘그중 주거 교실은 어때?’를 묻는다. [지원되는 함수 호출](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)만 받아 앱이 이름·인수를 검증한 뒤 MCP로 연결한다. 모델이 요청한 두 건의 호출, 실제 생성 답변 두 개, ID·자료 기준 시각·접수 상태가 기준 결과와 일치해야 한다. 호스팅된 MCP 도구는 이 구독 경로에서 지원하지 않는다.
4. 사용 내역 반영 후 Pro 포함량의 앱별 사용, 추가 크레딧 차감 0, 별도 API 청구 0을 대조한다. 증빙이 불충분하면 미검증으로 표시한다. 계정 화면이나 로그 원문은 공개하지 않는다.

[구독 사용 조건](https://openai.com/policies/sign-in-with-chatgpt-terms/)에 따라 공용 서버에 사용자별 인증 정보를 모으거나 구독을 공유하지 않는다. 이 프로젝트의 코드 라이선스는 제안 단계다. 오픈소스 연동 자격이나 배포 승인은 아직 확인되지 않았다.
