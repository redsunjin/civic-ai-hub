<section id="follow" aria-label="합성 사례 이어 묻기">
<div class="bar">
<button id="inspectTool" aria-haspopup="dialog">사용한 도구 확인 ↗</button>
<button id="clearChat">대화 지우기</button>
</div>
<div id="thread" aria-live="polite"></div>
<div id="prompts">
<button class="btn" id="bothCourses">무료 강좌 두 개 비교</button>
<button class="btn" id="secondCourse">두 번째 강좌는?</button>
</div>
<div class="row">
<input id="followInput" aria-label="합성 강좌 후속 질문" placeholder="예시처럼 강좌를 물어보세요" maxlength="100" autocomplete="off" spellcheck="false">
<button class="btn primary" id="followSend">묻기</button>
</div>
<div id="followError" role="status"></div>
</section>
