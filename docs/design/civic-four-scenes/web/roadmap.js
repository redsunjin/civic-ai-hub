const roadmap = document.querySelector('#roadmap');
const repo = 'redsunjin/civic-ai-hub';
const source = 'https://raw.githubusercontent.com/' + repo + '/main/docs/roadmap/index.html';
const stamp = document.querySelector('#stamp');
const list = document.querySelector('#phases');
const cacheKey = repo + '/roadmap-v2';
let data = JSON.parse(document.querySelector('#initial-plan').textContent);
const originalTitles=new Map(data.plan.map(n=>[n.id,n.title]));
const copy = {
 A: ['비용과 이용 조건을 비교해요','AI마다 얼마를 내야 하는지, 어떻게 로그인하는지, 입력한 정보를 보관하는지 비교할 수 있게 하려 합니다.'],
 B: ['내게 맞는 AI를 골라요','무료로 쓸 수 있는 기능과 구독이나 별도 결제가 필요한 기능을 구분해 안내하려 합니다.'],
 C: ['어디에서 쓸 수 있는지 살펴봐요','앱에서 바로 쓸 수 있는 기능과 다른 서비스로 이동해야 하는 기능을 구분해 안내하려 합니다.'],
 D: ['AI에 도구를 연결해요','선택한 AI가 필요한 정보를 찾아올 수 있도록 도구를 연결하려 합니다.'],
 E: ['선택할 수 있는 서비스를 넓혀요','자주 쓰는 서비스를 연결할 때 필요한 권한과 이용 조건을 확인하려 합니다.'],
 F: ['AI를 바꿔도 출처를 확인해요','두 AI가 같은 자료를 참고했는지 원문과 자료 기준일을 대조할 수 있게 하려 합니다.'],
 G: ['도구가 바뀌면 함께 살펴봐요','요금이나 권한이 달라진 도구를 시민이 다시 살펴보고 검토 결과를 확인할 수 있게 하려 합니다.'],
 H: ['휴대폰에서 직접 찾아봐요','휴대폰 안에서 AI가 검색을 돕는 방법을 살핍니다. AI를 쓰기 어려울 때도 직접 자료를 찾을 수 있게 하려 합니다.']
};
function valid(d) {
 return d?.repo === repo && typeof d.date === 'string' && Array.isArray(d.prs) &&
 d.prs.every(p=>Number.isInteger(p.number) && typeof p.title==='string') &&
 Array.isArray(d.plan) && d.plan.length && d.plan.every(n=>typeof n.id==='string' &&
 typeof n.title==='string' && typeof n.desc==='string' && Array.isArray(n.deps));
}
function add(parent,tag,text) {
 const el=document.createElement(tag);
 el.textContent=text;
 parent.append(el);
 return el;
}
function prLink(parent,number,prs) {
 const pr=prs.get(number);
 const status=pr?.isDraft?'초안':({MERGED:'병합',OPEN:'검토 중',CLOSED:'병합 없이 종료'})[pr?.state] || '상태 미확인';
 const link=add(parent,'a','PR #'+number+' · '+status+' ↗');
 link.href='https://github.com/'+repo+'/pull/'+number;
 link.target='_blank';
 link.rel='noopener';
}
function render(d) {
 const expanded=new Set([...list.querySelectorAll('details[open]')].map(el=>el.dataset.key));
 const prs=new Map(d.prs.map(p=>[p.number,p]));
 const grouped=new Map();
 const other=[];
 for(const node of d.plan){
  const stage=node.title.match(/^P(\d+)\b/i);
  if(!stage){other.push(node);continue}
  const key=Number(stage[1]);
  if(!grouped.has(key))grouped.set(key,[]);
  grouped.get(key).push(node);
 }
 const fragment=document.createDocumentFragment();
 function details(container,key,label){
  const el=add(container,'details','');
  el.dataset.key=key;
  el.open=expanded.has(key);
  add(el,'summary',label);
  return el;
 }
 function technical(el,node){
  add(el,'strong',node.title);
  add(el,'p',node.desc);
  if(node.deps.length)add(el,'p','선행 작업 · '+node.deps.map(id=>d.plan.find(n=>n.id===id)?.title||id).join(', '));
  if(Number.isInteger(node.pr)&&node.pr>0)prLink(el,node.pr,prs);
  else add(el,'span','연결된 PR 없음');
 }
 for(const [key,nodes] of [...grouped].sort((a,b)=>a[0]-b[0])){
  const card=add(fragment,'article','');
  const summaries=nodes.map(n=>{
   if(n.citizenTitle && n.citizenDesc)return [n.citizenTitle,n.citizenDesc];
   if(originalTitles.get(n.id)===n.title && copy[n.id])return copy[n.id];
   return [n.title.replace(/^P\d+\s*·?\s*/i,''),''];
  });
  add(card,'h3',summaries[0][0]);
  const body=summaries.map(([title,text],i)=>{
   if(i===0)return text;
   const n=nodes[i];
   if(n.citizenTitle || originalTitles.get(n.id)!==n.title)return [title,text].join(' ');
   if(n.id==='G')return text;
   if(n.id==='B')return '무료 이용과 구독, 추가 결제도 구분해요.';
   return '';
  });
  add(card,'p',body.filter(Boolean).join(' '));
  const dev=details(card,'P'+key,'개발 상세 보기 · P'+key);
  nodes.forEach(n=>technical(dev,n));
 }
 const extra=details(fragment,'more','기초 작업과 그 밖의 PR 보기');
 other.forEach(n=>technical(extra,n));
 const linked=new Set(d.plan.map(n=>n.pr));
 for(const pr of d.prs.filter(p=>!linked.has(p.number))){
  add(extra,'strong',pr.title);
  prLink(extra,pr.number,prs);
 }
 list.replaceChildren(fragment);
}
function showStatus(prefix){
 stamp.textContent=prefix+' · 원본 기준 '+data.date+' (한국 시간)';
}
try{
 const cached=JSON.parse(localStorage.getItem(cacheKey));
 if(valid(cached)&&cached.date>=data.date)data=cached;
}catch{}
render(data);
let busy=false;
async function refresh(){
 if(busy || !roadmap.open)return;
 busy=true;
 showStatus('갱신 확인 중');
 try{
  const response=await fetch(source,{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(9000)});
  if(!response.ok)throw Error();
  const raw=await response.text();
  const match=raw.match(/<script\b[^>]*\bid=["']data["'][^>]*>([\s\S]*?)<\/script>/i);
  const latest=JSON.parse(match[1]);
  if(!valid(latest)||latest.date<data.date)throw Error();
  if(JSON.stringify(latest)!==JSON.stringify(data)){
   render(latest);
   data=latest;
   try{localStorage.setItem(cacheKey,JSON.stringify(data))}catch{}
  }
  showStatus('GitHub 원본 확인');
 }catch{showStatus('갱신 확인 실패 · 저장본 표시')}
 finally{busy=false}
}
document.querySelector('#road-open').onclick=()=>{
 roadmap.showModal();
 refresh();
};
document.querySelector('#refresh').onclick=refresh;
setInterval(()=>{if(!document.hidden)refresh()},300000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
