# 시민의 AI · 비공개 디자인 자산 v3

- ci/ 폴더는 프로젝트 CI 2.0 일반형 및 축소형 워드마크 원본입니다. [원본과 사용 기준](https://github.com/redsunjin/civic-ai-hub/tree/main/docs/design/ci-2.0/static). 비율과 색상을 유지하세요.
- art/story.png는 이번 시안용으로 생성한 1536×1024 로우폴리 원화입니다. 왼쪽 위부터 가로 순서대로 네 장면입니다. story-web.jpg는 웹용 사본입니다.
- film/film.html에서 영상 문구와 동작을 편집합니다. 해솔동과 생활 지원 안내는 가상 예시입니다. 재생용 MP4와 WebM은 30초 무음입니다.
- web/index.html은 위 자산을 상대경로로 참조합니다. 압축을 풀고 폴더 구조를 유지하세요. 배포용 파일과 구분해 비공개로 보관하세요.

## 영상 출력
macOS에서 Apple SD Gothic Neo, Node.js, Playwright Chromium, FFmpeg가 필요합니다. 이 폴더에서 실행합니다.

    node film/export.cjs film/civic-ai.mp4
    ffmpeg -i film/civic-ai.mp4 -c:v libvpx-vp9 -b:v 0 -crf 29 -speed 5 -row-mt 1 film/civic-ai.webm

SHA256.txt는 이 버전의 원본 확인용입니다. 수정판은 새 버전으로 보관합니다.


web/roadmap.js는 로드맵을 열 때와 열어 둔 동안 5분마다 GitHub main의 docs/roadmap/index.html에서 data JSON을 읽습니다. 실패 시 브라우저 저장본 또는 내장본을 사용합니다. 개발 상세는 원본 기준입니다. 시민용 문구는 단계별 작업 ID에 연결되어 있습니다. 작업의 의미가 달라지면 copy를 검토하세요. 새 항목은 citizenTitle과 citizenDesc가 있으면 우선 사용하며 없으면 작업 제목을 사용합니다.

v3에서는 웹과 영상의 네 장면을 조회 도구의 권한 확인, 원문 대조, 오류 재현, 수정 버전 재검토로 맞췄습니다.
