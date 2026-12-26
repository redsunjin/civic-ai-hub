# 시민의 AI · 비공개 디자인 자산 v1

- ci/ 폴더는 프로젝트 CI 2.0 일반형 및 축소형 워드마크 원본입니다. [원본과 사용 기준](https://github.com/redsunjin/civic-ai-hub/tree/main/docs/design/ci-2.0/static). 비율과 색상을 유지하세요.
- art/story.png는 이번 시안용으로 생성한 1536×1024 로우폴리 원화입니다. 왼쪽 위부터 가로 순서대로 네 장면입니다. story-web.jpg는 웹용 사본입니다.
- film/film.html에서 영상 문구와 동작을 편집합니다. 해솔동과 생활 지원 안내는 가상 예시입니다. 재생용 MP4와 WebM은 30초 무음입니다.
- web/index.html은 위 자산을 상대경로로 참조합니다. 압축을 풀고 폴더 구조를 유지하세요. 배포용 파일과 구분해 비공개로 보관하세요.

## 영상 출력
macOS에서 Apple SD Gothic Neo, Node.js, Playwright Chromium, FFmpeg가 필요합니다. 이 폴더에서 실행합니다.

    node film/export.cjs film/civic-ai.mp4
    ffmpeg -i film/civic-ai.mp4 -c:v libvpx-vp9 -b:v 0 -crf 29 -speed 5 -row-mt 1 film/civic-ai.webm

SHA256.txt는 이 버전의 원본 확인용입니다. 수정판은 새 버전으로 보관합니다.

web/plan.json은 [저장소의 개발 계획](https://github.com/redsunjin/civic-ai-hub/blob/main/docs/roadmap/plan.json) 사본입니다. 모달은 A~H를 P0~P3으로 묶은 시민용 요약입니다. 원본 변경 시 문구와 PR 연결을 다시 검토하세요.
