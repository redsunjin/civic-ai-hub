<button id="openSearch" class="btn" aria-haspopup="dialog">기기 AI로 질문하기 <span aria-hidden="true">→</span></button>
<dialog id="aiSearch" aria-labelledby="aiTitle">
<div class="bar"><h2 id="aiTitle" tabindex="-1" autofocus>기기 AI 검색</h2><button class="btn" id="leaveAI">닫기</button></div>
<div class="review">
<div id="aiIntro">
<h3>어떤 지원을 찾으세요?</h3>
<p>MiniLM이 이 기기에서 질문과 가까운 합성 사례를 찾습니다. 답변 근거는 저장된 다섯 사례에서만 가져옵니다.</p>
<p class="dataCost">처음 약 150MB · Wi-Fi 권장</p>
<small>질문은 전송하지 않습니다. 기기 여유 공간과 메모리가 필요하며 다시 다운로드할 수 있습니다.</small>
<button id="loadAI" class="btn primary">모델 불러오기</button>
<details><summary>모델과 사용 범위</summary>
<p>다국어 MiniLM으로 문장의 뜻을 비교합니다. 실제 모집 정보 조회, 자유 대화, 신청은 지원하지 않습니다.</p>
<a href="./ai/NOTICE.txt" target="_blank" rel="noreferrer">모델과 라이선스 보기 ↗</a></details>
</div>
<div id="aiInput" hidden>
<label for="aiQuery">합성 사례에 질문하기</label>
<input type="text" maxlength="80" id="aiQuery" autocomplete="off" autocorrect="off" spellcheck="false" enterkeyhint="search" aria-describedby="aiHint" placeholder="집 구하는 법도 배울 수 있나요?">
<small id="aiHint">개인정보를 빼고 적어 주세요. 닫으면 질문이 지워집니다.</small>
<button id="aiExample">예시 질문 넣기</button>
<button id="askAI" class="btn primary">관련 사례 찾기</button>
</div>
<p id="aiState" role="status" aria-live="polite"></p>
<div id="aiChoices"></div>
<section id="aiEvidence" hidden aria-labelledby="aiMatch">
<h3 id="aiMatch" tabindex="-1"></h3>
<p id="aiFact"></p>
<details><summary>합성 근거 보기</summary><dl id="aiFields"></dl></details>
<small>개별 공고 미확인 · 신청과 자격 판단은 할 수 없습니다.</small>
<button id="continueCase" class="btn">이 사례로 모의 대화 이어가기</button>
</section>
</div>
</dialog>
