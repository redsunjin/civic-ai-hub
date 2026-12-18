<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'">
<title>시민의 AI · 대화 실험</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#fdfdfb;color:#202625;font:16px/1.58 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main{width:min(100%,740px);min-height:100dvh;display:flex;flex-direction:column;margin:auto;padding:0 18px}
header,footer>div{display:flex;gap:8px;align-items:center;justify-content:space-between}
header{padding:16px 0;border-bottom:1px solid #d5e0db;flex-wrap:wrap}
h1{font-size:21px;letter-spacing:-.06em;margin:0}h1 span,summary{color:#145e52}
h2{font-size:26px;letter-spacing:-.05em;line-height:1.3;margin:0 0 16px}
p{margin:8px 0}small{display:block;font-size:14px;color:#53675f}
button,textarea{font:inherit;color:#145e52;padding:10px 14px;background:#fff;border-radius:12px;border:1px solid #bbcec7;min-height:46px}
button,summary{cursor:pointer;font-weight:650}
button:disabled{opacity:.55;cursor:default}
button:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid #f49d23;outline-offset:2px}
.primary{background:#145e52;color:white;border-color:#145e52}
#consent{margin:auto;padding:38px 0;max-width:465px}
#consent small{margin:14px 0 20px}
#agree{width:100%}
#chat{flex:1;padding:22px 0}
#suggest{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0}
.mine{background:#e3f1ec;margin:16px 0 12px auto;max-width:88%;width:fit-content;padding:10px 16px;border-radius:16px}
.reply{white-space:pre-line;padding:4px 0 12px}
.card{padding:14px;background:#f0f5f2;border:1px solid #d5e0db;border-radius:14px;margin-bottom:22px}
.card strong{color:#145e52}
summary{padding:10px 0}
#status{color:#86480c}
footer{position:sticky;bottom:0;background:#fdfdfb;padding:12px 0 max(14px,env(safe-area-inset-bottom));border-top:1px solid #d5e0db}
textarea{flex:1;width:100%;min-width:0;resize:vertical;color:inherit;line-height:1.4}
footer small{margin-top:6px;font-size:13px}
[hidden]{display:none!important}
</style>
</head>
<body><main>
<header><h1>시민의 <span>AI</span></h1><small>합성 자료 · 실험용</small><button id="clear" hidden>대화 지우기</button></header>
<section id="consent">
<h2>청년지원 예시로<br>대화해 보세요.</h2>
<p>질문하면 NVIDIA Nemotron이 필요한 사례를 고르고, 읽기 전용 MCP 도구가 근거를 확인합니다.</p>
<p>실제 공고 조회와 신청은 할 수 없습니다.</p>
<small>Vercel AI Gateway를 통해 최근 대화 두 쌍과 새 질문, 합성 조회 결과를 전송합니다. NVIDIA는 무료 모델의 입력과 답변을 제품 개선용으로 기록합니다. 개인정보나 비밀은 적지 마세요.</small>
<button id="agree" class="primary">외부 전송에 동의하고 시작</button>
</section>
<section id="chat" hidden>
<small>NVIDIA Nemotron · 무료 체험</small>
<div id="suggest"><button>무료 교육 두 개를 비교해 줘</button><button>집 구하는 법을 배우고 싶어</button><button>창업 교육도 있어?</button></div>
<div id="messages" role="log"></div>
<p id="status" role="status"></p>
</section>
<footer hidden id="compose">
<div><textarea id="question" rows="2" maxlength="160" spellcheck="false" autocomplete="off" aria-label="합성 사례 질문" placeholder="교육이나 상담에 대해 물어보세요"></textarea>
<button id="send" class="primary">보내기</button></div>
<small>외부 AI 기록 · 개인정보 제외 · 신청 불가</small>
</footer>
</main><script src="/chat.js"></script></body></html>
