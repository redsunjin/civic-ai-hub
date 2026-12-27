const film = document.querySelector('dialog');
const video = film.querySelector('video');
document.querySelector('#play').onclick = () => {
  film.showModal();
  video.play().catch(() => { video.controls = true; });
};
film.onclose = () => video.pause();

const roadmap = document.querySelector('#roadmap');
const phases = document.querySelector('#phases');
const stamp = document.querySelector('#stamp');
const refresh = document.querySelector('#refresh');
const summaries = {
  P0: ['맥락과 도구를 함께 검토해요', '공유한 기준과 도구를 각각 검토하고, 함께 쓸 때 필요한 권한과 비용을 확인합니다.'],
  P1: ['공공정보를 찾아 원문과 비교해요', '휴대폰에서 도구를 고르고, 조회 결과와 출처를 한곳에서 확인할 수 있게 합니다.'],
  P2: ['여러 AI와 함께 일해요', '각 AI에 맡길 일을 확인하고, 같은 근거로 결과를 비교할 수 있게 합니다.'],
  P3: ['쓸 수 있는 서비스를 넓혀요', '다양한 AI와 전문 도구를 연결하고, 이용 조건을 보고 고를 수 있게 합니다.']
};

function add(parent, tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.append(element);
  return element;
}

function render(data) {
  const requests = new Map(data.prs.map(pr => [pr.number, pr]));
  const stages = new Map();
  const linked = new Set();
  const expanded = new Set([...phases.querySelectorAll('details[open]')].map(item => item.dataset.key));
  const content = document.createDocumentFragment();
  for (const item of data.plan) {
    const key = item.title.match(/^P\d+\b/)?.[0] || '기초 작업';
    if (!stages.has(key)) stages.set(key, []);
    stages.get(key).push(item);
  }
  function link(parent, number) {
    const pr = requests.get(number);
    const state = pr?.isDraft ? '초안' : {MERGED:'병합', OPEN:'검토 중', CLOSED:'종료'}[pr?.state];
    const anchor = add(parent, 'a', 'PR #' + number + ' · ' + (state || '상태 미확인') + ' ↗');
    anchor.href = 'https://github.com/redsunjin/civic-ai-hub/pull/' + number;
    anchor.target = '_blank';
    anchor.rel = 'noopener';
  }
  const order = key => key === '기초 작업' ? Infinity : Number(key.slice(1));
  for (const key of [...stages.keys()].sort((a,b) => order(a) - order(b))) {
    const card = add(content, 'article', '');
    const items = stages.get(key);
    if (summaries[key]) {
      add(card, 'h3', summaries[key][0]);
      add(card, 'p', summaries[key][1]);
    }
    const details = add(card, 'details', '');
    details.dataset.key = key;
    details.open = expanded.has(key);
    add(details, 'summary', '개발 상세 보기 · ' + key);
    for (const item of items) {
      add(details, 'strong', item.title);
      add(details, 'p', item.desc);
      const deps = item.deps.map(id => data.plan.find(node => node.id === id)?.title || id);
      if (deps.length) add(details, 'p', '선행 작업 · ' + deps.join(', '));
      if (item.pr) {
        linked.add(item.pr);
        link(details, item.pr);
      } else add(details, 'span', '연결된 PR 없음');
    }
  }
  const extra = add(content, 'details', '');
  extra.dataset.key = 'extra';
  extra.open = expanded.has('extra');
  add(extra, 'summary', '그 밖의 PR 보기');
  for (const pr of data.prs.filter(pr => !linked.has(pr.number))) {
    add(extra, 'strong', pr.title);
    link(extra, pr.number);
  }
  phases.replaceChildren(content);
}

let lastDate;
async function update() {
  if (!roadmap.open || refresh.disabled || document.hidden) return;
  refresh.disabled = true;
  stamp.textContent = '갱신 확인 중';
  try {
    const response = await fetch('roadmap.json', {cache:'no-store', signal:AbortSignal.timeout(9000)});
    if (!response.ok) throw Error();
    const data = await response.json();
    if (lastDate !== data.date) render(data);
    lastDate = data.date;
    stamp.textContent = '로드맵 기준 ' + lastDate + ' (한국 시간)';
  } catch {
    stamp.textContent = '갱신 확인 실패' + (lastDate ? ' · 마지막 확인 ' + lastDate : ' · 다시 확인해 주세요.');
  } finally {
    refresh.disabled = false;
  }
}
document.querySelector('#road-open').onclick = () => {
  roadmap.showModal();
  update();
};
refresh.onclick = update;
setInterval(update, 300000);
document.addEventListener('visibilitychange', update);
