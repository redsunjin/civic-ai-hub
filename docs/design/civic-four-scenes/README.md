# 시민의 AI · 네 컷 소개와 영상

![시민이 AI를 고르고 원문을 확인한 뒤 함께 검토하는 네 컷](art/story.png)

v3의 원화와 CI를 사용해 AI 선택, 맥락과 MCP 도구 제작·공유, 시민 공동 검토·승인, 각자의 AI에서 활용하는 과정을 설명합니다. 원화의 네 장면, 기존 CI, 한국어 문구와 영상을 함께 보존했습니다. 원본을 비교할 때 아래 커밋에서 이 폴더 전체를 열어 주세요.

| 버전 | 보존한 내용 | 커밋 |
| --- | --- | --- |
| v1 | 최초 소개 페이지와 30초 무음 영상 | 9e618dc |
| v2 | 같은 영상과 PR 로드맵 연동 화면 | 950e3df |
| v3 | 도구 권한 확인, 원문 대조, 오류 재현, 수정본 재검토 | bee3e4d |

[홈페이지 원본](web/index.html) · [기준 영상](film/civic-ai.mp4) · [편집용 장면과 대사](film/film.html)

폴더 전체를 내려받아 브라우저에서 web/index.html을 여세요. 저장 당시의 로드맵과 요청 시 읽어 오는 GitHub 최신 자료는 달라질 수 있습니다. 원래 화면을 재현할 때는 오프라인으로 여세요. 당시 화면의 ‘비공개’ 표기는 배포 전 시안에 사용한 문구입니다. 이 공개 저장소의 파일은 누구나 볼 수 있습니다.

## 제작 자료

- ci/ 폴더는 프로젝트 CI 2.0 일반형 및 축소형 워드마크 원본입니다. [원본과 사용 기준](https://github.com/redsunjin/civic-ai-hub/tree/main/docs/design/ci-2.0/static). 비율과 색상을 유지하세요.
- art/story.png는 이번 시안용으로 생성한 1536×1024 로우폴리 원화입니다. 왼쪽 위부터 가로 순서대로 네 장면입니다. story-web.jpg는 웹용 사본입니다.
- film/film.html에서 영상 문구와 동작을 편집합니다. 이전 소개와 영상은 [v3 기준 폴더](https://github.com/redsunjin/civic-ai-hub/tree/1d7769023a7136cea534a4e01fd4fbbebf0ee257/docs/design/civic-four-scenes)에서 복원할 수 있습니다. 재생용 MP4와 WebM은 30초 무음입니다.
- web/index.html은 위 자산을 상대경로로 참조합니다. 압축을 풀고 폴더 구조를 유지하세요. 배포용 파일과 구분해 비공개로 보관하세요.

## 영상 출력
macOS에서 Apple SD Gothic Neo, Node.js, Playwright Chromium, FFmpeg가 필요합니다. 이 폴더에서 실행합니다.

    node film/export.cjs film/civic-ai.mp4
    ffmpeg -i film/civic-ai.mp4 -c:v libvpx-vp9 -b:v 0 -crf 29 -speed 5 -row-mt 1 film/civic-ai.webm

SHA256.txt는 이 버전의 원본 확인용입니다. 수정판은 새 버전으로 보관합니다.


web/roadmap.js는 로드맵을 열 때와 열어 둔 동안 5분마다 GitHub main의 docs/roadmap/index.html에서 data JSON을 읽습니다. 실패 시 브라우저 저장본 또는 내장본을 사용합니다. 개발 상세는 원본 기준입니다. 시민용 문구는 단계별 작업 ID에 연결되어 있습니다. 작업의 의미가 달라지면 copy를 검토하세요. 새 항목은 citizenTitle과 citizenDesc가 있으면 우선 사용하며 없으면 작업 제목을 사용합니다.

v3에서는 웹과 영상의 네 장면을 조회 도구의 권한 확인, 원문 대조, 오류 재현, 수정 버전 재검토로 맞췄습니다.
