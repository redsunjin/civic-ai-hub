<details id="pair">
<summary>두 AI에 나눠 맡기기 · 모의 체험</summary>
<strong id="pairTitle"></strong>
<small>합성 자료 · 기기 안에서만 처리 · 질문 원문 제외</small>
<label><input type="checkbox" id="allowPeriod" autocomplete="off"> A · 접수 기간 정리 · 0원</label>
<small id="periodFields"></small>
<label><input type="checkbox" id="allowGaps" autocomplete="off"> B · 누락 확인 · <span id="gapCost"></span></label>
<small>강좌 ID, 개별 원문과 마감 시각의 유무</small>
<select id="pairMode" aria-label="협업 상황">
<option value="normal">두 역할 정상</option>
<option value="unknownCost">B 비용 미확인</option>
<option value="failed">B 응답 실패</option>
<option value="mismatch">B 강좌 ID 불일치</option>
</select>
<button class="btn primary" id="runPair" disabled>선택한 역할 한 번 실행</button>
<div role="status" id="pairResult"></div>
</details>
