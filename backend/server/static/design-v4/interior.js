
const icons = {menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',home:'<path d="m3 10 9-7 9 7v10h-6v-7H9v7H3z"/>',book:'<path d="M12 6c-3-3-6-3-10-2v15c4-1 7-1 10 2 3-3 6-3 10-2V4c-4-1-7-1-10 2v15"/>',chart:'<path d="M5 20v-7m7 7V4m7 16V9"/>',shot:'<path d="M11.5 19.5H5a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2l1.5-2h5l1.5 2H19a2 2 0 0 1 2 2v3"/><circle cx="11" cy="12.5" r="2.75"/><path d="m14.5 17 2.6 2.6 4.9-5"/>',settings:'<circle cx="12" cy="12" r="3"/><path d="m10 3-1 3-3 1-3 3 2 2-1 4 3 2 3-1 2 4 3-1 1-3 4-1 1-3-3-2 1-4-3-2-3 1z"/>',logout:'<path d="M10 3H4v18h6m4-15 6 6-6 6m-6-6h12"/>',undo:'<path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3"/>',pause:'<path d="M9 5v14M15 5v14"/>'};
icons.event = '<path d="M12 3l4 5h-2l4 5h-3l5 6H4l5-6H6l4-5H8zm0 16v2"/>';
const navItems = [
  ['event','이벤트','event'], ['home','홈','home'], ['book','학습','learn'],
  ['chart','학습 통계','stats'], ['shot','인증샷','shot'], ['settings','설정','settings']
];
const rail = document.querySelector('#rail');
const navButton = (icon, label, action) => `
  <button type="button" data-nav="${action}" aria-label="${label}" title="${label}">
    <svg viewBox="0 0 24 24" aria-hidden="true">${icons[icon]}</svg>
  </button>`;
rail.querySelector('.rail-main').innerHTML = navItems.map(item => navButton(...item)).join('');
rail.querySelector('.rail-study').innerHTML = navButton('undo','이전 카드','undo') + navButton('pause','학습 중단','pause');
rail.querySelector('.rail-footer').insertAdjacentHTML('beforeend', navButton('logout','로그아웃','logout') + navButton('menu','메뉴','menu'));

const menuButton = rail.querySelector('[data-nav="menu"]');
const undoButton = rail.querySelector('[data-nav="undo"]');
const mobile = matchMedia('(max-width: 560px)');
const settingsMobile = matchMedia('(max-width: 760px)');

function setMenuExpanded(expanded) {
  rail.classList.toggle('expanded', expanded);
  menuButton.setAttribute('aria-expanded', expanded);
}
setMenuExpanded(!mobile.matches);
mobile.addEventListener('change', event => setMenuExpanded(!event.matches));

let activePage = 'home';
const poster = document.querySelector('#poster');
let posterSource;
let posterObserver;
async function loadPoster() {
  const [linked, relation] = dashboard.relation;
  const data = JSON.stringify({
    streak:dashboard.streak, today:studyToday().total,
    studied:`${formatCount(dashboard.learned)} / ${formatCount(dashboard.scopeCounts[2])}`,
    linked, relation,
  }).replace(/</g, '\\u003c');
  try {
    posterSource ??= await fetch('/static/design-v4/poster.html').then(response => {
      if (!response.ok) throw new Error('인증샷을 불러오지 못했어요.');
      return response.text();
    });
    poster.addEventListener('load', () => {
      const body = poster.contentDocument.body;
      const measure = () => { poster.style.height = `${Math.ceil(body.getBoundingClientRect().height + 4)}px`; };
      posterObserver?.disconnect();
      posterObserver = new ResizeObserver(measure);
      posterObserver.observe(body);
      measure();
    }, {once:true});
    poster.srcdoc = posterSource.replace('__CIT_POSTER_DATA__', () => data);
  } catch (error) {
    byId('app-status').textContent = error.message;
  }
}
function scrollPageToTop() {
  document.querySelector('.shell').scrollTop = 0;
  window.scrollTo(0, 0);
}
function renderPage() {
  if (!dashboard) return;
  const previous = activePage;
  const pathPage = Object.keys(pagePaths).find(page => pagePaths[page] === location.pathname);
  const hashPage = location.hash.slice(1);
  activePage = Object.hasOwn(pagePaths, hashPage) ? hashPage : pathPage ?? 'home';
  document.querySelectorAll('.view').forEach(view => { view.hidden = view.id !== activePage; });
  navItems.forEach(([, , id]) => {
    const button = rail.querySelector(`[data-nav="${id}"]`);
    if (id === activePage) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  });
  const learning = activePage === 'learn';
  rail.querySelector('.rail-study').hidden = !learning;
  document.querySelector('#position').hidden = !learning;
  if (!learning && previous === 'learn') stopPronunciation();
  if (activePage === 'shot') loadPoster();
  if (activePage === 'home' || learning) updateLearningEntry();
  if (activePage === 'stats') refreshStatistics();
  if (learning) document.querySelector('#position').hidden = sessionComplete;
  if (activePage !== previous) scrollPageToTop();
}
function navigate(id) {
  if (Object.hasOwn(pagePaths, id) && (location.pathname !== pagePaths[id] || location.hash)) {
    location.assign(pagePaths[id]);
  }
}
window.addEventListener('hashchange', () => {
  const page = location.hash.slice(1);
  if (Object.hasOwn(pagePaths, page)) navigate(page);
});
rail.addEventListener('click', async event => {
  const command = event.target.closest('button')?.dataset.nav;
  if (command === 'menu') setMenuExpanded(!rail.classList.contains('expanded'));
  else if (command === 'undo') undoRating();
  else if (command === 'pause' && window.confirm('학습을 중단하고 홈으로 이동할까요?')) navigate('home');
  else if (command === 'logout' && window.confirm('로그아웃할까요?')) {
    try {
      await requestJson('/api/session/logout', 'POST');
      location.assign('/');
    } catch (error) {
      byId('app-status').textContent = error.message;
    }
  } else if (navItems.some(item => item[2] === command)) navigate(command);
});
function enterLearning() { navigate('learn'); }
document.querySelector('#start-learning').addEventListener('click', enterLearning);
document.querySelector('#open-shot').addEventListener('click', () => navigate('shot'));

const displayFields = [
  ['full_name', '풀네임'],
  ['dictionary_meaning', '사전적 의미'],
  ['it_definition', 'IT에서의 정의'],
  ['core_content', '핵심 내용'],
  ['common_usage', '자주 사용하는 곳'],
  ['usage_example', '사용 예시']
];
const card = document.querySelector('#card');
const answer = document.querySelector('#answer');
const reveal = document.querySelector('#reveal');
const ratings = document.querySelector('#ratings');
const learningStatus = document.querySelector('#learning-status');
let dashboard = null;
let current = null;
let busy = false;
let sessionComplete = false;
let firstFontUnlock = false;
const pagePaths = {home:'/home', learn:'/learn', stats:'/stats', shot:'/shot', event:'/event', settings:'/settings'};
const fontKeys = {
  noto:'default', 'nanum-barun':'nanum-barun-gothic', ridi:'ridi-batang',
  gmarket:'gmarket-sans', 'nanum-neo':'nanum-square-neo', 'nanum-round':'nanum-square-round',
  maru:'maru-buri', line:'line-seed-kr', gangwon:'gangwon-education-modu', gyeonggi:'gg-century-batang',
};
const designFont = key => Object.keys(fontKeys).find(alias => fontKeys[alias] === key) ?? key;
const byId = id => document.getElementById(id);
const formatCount = value => value.toLocaleString('ko-KR');
const dayMs = 86_400_000;
const dateAt = offset => new Date(Date.parse(dashboard.date) + offset * dayMs).toISOString().slice(0, 10);
const studyToday = () => dashboard.activity[dashboard.date] ?? {total:0, fresh:0, review:0, ratings:[0,0,0]};
const ratingValues = {다시:1, 보통:3, 쉬움:4};

async function requestJson(path, method = 'GET', payload) {
  const response = await fetch(path, {
    method, cache:'no-store',
    ...(payload && {headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)}),
  });
  if (response.status === 401) location.assign('/');
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === 'string' ? data.detail : '요청을 처리하지 못했어요. 다시 시도해 주세요.');
    error.status = response.status;
    throw error;
  }
  return data;
}

function availableFontGroups() {
  const keys = dashboard?.display.available_fonts ?? ['default'];
  return fontGroups.map(group => ({
    ...group, fonts:group.fonts.filter(([key]) => keys.includes(fontKeys[key] ?? key)),
  })).filter(group => group.fonts.length);
}

function syncPreferences() {
  settings.scope = String(dashboard.scope);
  settings.limit = dashboard.summary.daily_new_limit;
  settings.font = designFont(dashboard.display.font_key);
  settings.scale = dashboard.display.font_scale_percent;
  byId('home-scope').textContent = dashboard.summary.scope_label;
  if (settings.font === 'noto') card.style.removeProperty('--study-content-font');
  else card.style.setProperty('--study-content-font', `"Study ${settings.font}", var(--sans)`);
  card.style.setProperty('--study-scale', settings.scale / 100);
}

async function refreshDashboard() {
  const hadPretendard = dashboard?.display.available_fonts.includes('pretendard');
  dashboard = await requestJson('/api/design-v4/dashboard');
  if (hadPretendard === false && dashboard.display.available_fonts.includes('pretendard')) {
    firstFontUnlock = true;
  }
  syncPreferences();
  eventLedger = dashboard.eventLedger;
  decorations = dashboard.decorations;
  updateEventDisplay();
  updateLearningEntry();
}

function updateLearningEntry() {
  if (!dashboard) return;
  const summary = dashboard.summary;
  const completed = sessionComplete || (summary.complete && studyToday().total > 0);
  const start = byId('start-learning');
  start.hidden = summary.complete && !completed;
  start.textContent = completed ? '학습 결과 보기 →' : dashboard.started ? '이어하기 →' : '학습 시작 →';
  byId('study-no-cards').hidden = !summary.complete || completed;
  byId('new-count').textContent = formatCount(summary.new_remaining);
  byId('review-count').textContent = formatCount(summary.review_remaining);
}

function showCompletion() {
  stopPronunciation();
  learningSession.hidden = true;
  learningComplete.hidden = false;
  byId('position').hidden = true;
  completionEvent.hidden = !getEventDay().active;
  pauseButton.hidden = true;
  learningPage.setAttribute('aria-labelledby', 'completion-title');
  completionTitle.textContent = current.message || '오늘의 학습을 완료했습니다';
  byId('completed-terms').textContent = formatCount(current.completed_count);
  byId('again-ratings').textContent = formatCount(current.again_count);
  byId('study-unlock').hidden = !firstFontUnlock;
  scrollPageToTop();
  completionTitle.focus({preventScroll:true});
}

async function loadCurrentCard() {
  if (busy) return;
  busy = true;
  try {
    renderCard(await requestJson('/api/learning/current'));
  } catch (error) {
    byId('app-status').textContent = error.message;
  } finally {
    setRatingBusy(false);
  }
}

function applyCardResponse(data) {
  current = data;
  sessionComplete = data.complete;
  undoButton.hidden = !data.previous_review_id;
  undoButton.setAttribute('aria-label', data.previous_rating == null ? '이전 카드' : '평가 수정 취소');
  undoButton.title = undoButton.getAttribute('aria-label');
  if (data.complete) {
    showCompletion();
  } else {
    const stage = data.learning_stage || 1;
    const phase = data.previous_rating != null
      ? `기존 평가 · ${Object.keys(ratingValues).find(label => ratingValues[label] === data.previous_rating)}`
      : data.phase === 'new' ? `신규 학습 ${data.new_position} / ${data.new_total}` : '복습';
    byId('position').textContent = `${phase} · ${stage}단계`;
    learningStatus.textContent = data.message || '';
  }
}

function setRatingBusy(value) {
  busy = value;
  undoButton.disabled = value || !current?.previous_review_id;
  ratings.querySelectorAll('button').forEach(button => { button.disabled = value; });
}

async function undoRating() {
  if (busy || !current?.previous_review_id) return;
  setRatingBusy(true);
  stopPronunciation();
  try {
    const url = current.previous_rating == null
      ? `/api/learning/rating/${current.previous_review_id}` : '/api/learning/current';
    renderCard(await requestJson(url));
  } catch (error) {
    if (error.status === 409) renderCard(await requestJson('/api/learning/current'));
    learningStatus.textContent = error.message;
  } finally {
    setRatingBusy(false);
  }
}

ratings.addEventListener('click', async event => {
  const rating = ratingValues[event.target.closest('button')?.textContent.trim()];
  if (!rating || busy || !current || current.complete || ratings.hidden) return;
  const previous = current.previous_rating != null;
  const payload = previous ? {rating, revision:current.rating_revision} : {
    rating, term_id:current.term.term_id, expected_review_id:current.latest_review_id,
    expected_rating_revision:current.rating_revision,
  };
  const url = previous ? `/api/learning/rating/${current.previous_review_id}` : '/api/learning/rate';
  setRatingBusy(true);
  stopPronunciation();
  learningStatus.textContent = '저장 중…';
  try {
    const result = await requestJson(url, previous ? 'PUT' : 'POST', payload);
    renderCard(result);
    try {
      await refreshDashboard();
      if (result.complete) byId('study-unlock').hidden = !firstFontUnlock;
      else syncCardDisplay();
    } catch (error) {
      byId('app-status').textContent = error.message;
    }
  } catch (error) {
    if (error.status === 409) {
      try { renderCard(await requestJson('/api/learning/current')); }
      catch (refreshError) { byId('app-status').textContent = refreshError.message; }
    }
    byId('app-status').textContent = error.message;
  } finally {
    setRatingBusy(false);
  }
});

async function initializeDesign() {
  try {
    await refreshDashboard();
    draftFont = settings.font;
    renderSetting(new URLSearchParams(location.search).get('tab') === 'font' ? 2 : settingsMobile.matches ? -1 : 0);
    renderPage();
    document.body.removeAttribute('data-loading');
    if (activePage === 'learn') await loadCurrentCard();
  } catch (error) {
    byId('app-status').textContent = error.message;
  }
}

const learningPage = document.querySelector('#learn');
const learningSession = document.querySelector('#learning-session');
const learningComplete = document.querySelector('#learning-complete');
const completionEvent = document.querySelector('#completion-event');
const completionTitle = document.querySelector('#completion-title');
const pauseButton = rail.querySelector('[data-nav="pause"]');
document.querySelector('#complete-home').addEventListener('click', () => navigate('home'));

const pronunciationAudio = new Audio();
const pronunciationButtons = Array.from(card.querySelectorAll('[data-pronunciation]'));
pronunciationButtons.forEach(button => {
  button.addEventListener('click', () => startPronunciation([button.dataset.pronunciation], true));
});
let pronunciationRun = null;
let pronunciationDelay;

function stopPronunciation() {
  pronunciationRun = null;
  clearTimeout(pronunciationDelay);
  pronunciationAudio.pause();
  pronunciationButtons.forEach(button => button.removeAttribute('data-playing'));
}

async function playPronunciationClip(run) {
  const kind = run.queue.shift();
  pronunciationButtons.forEach(button =>
    button.toggleAttribute('data-playing', button.dataset.pronunciation === kind));
  pronunciationAudio.src = current.term[kind === 'term' ? 'pronunciation_audio' : 'full_name_pronunciation_audio'];
  try {
    await pronunciationAudio.play();
  } catch {
    if (pronunciationRun !== run) return;
    stopPronunciation();
    if (run.manual) learningStatus.textContent = '발음을 재생할 수 없어요. 스피커 버튼으로 다시 시도해 주세요.';
  }
}

function startPronunciation(queue, manual = false) {
  stopPronunciation();
  queue = queue.filter(kind => current?.term?.[kind === 'term' ? 'pronunciation_audio' : 'full_name_pronunciation_audio']);
  if (!queue.length) return;
  pronunciationRun = { queue, manual };
  playPronunciationClip(pronunciationRun);
}

pronunciationAudio.addEventListener('ended', () => {
  const run = pronunciationRun;
  if (!run) return;
  pronunciationButtons.forEach(button => button.removeAttribute('data-playing'));
  if (!run.queue.length) {
    stopPronunciation();
    return;
  }
  pronunciationDelay = setTimeout(() => {
    if (pronunciationRun === run) playPronunciationClip(run);
  }, 240);
});

function visibleFieldsForCard(forSettings = false) {
  const stage = current?.learning_stage ?? 1;
  if (forSettings || (stage >= 2 && dashboard?.display.unlocked && dashboard.display.customized)) {
    return dashboard?.display.field_visibility ?? {};
  }
  const keys = [
    ['full_name','dictionary_meaning'],
    ['full_name','dictionary_meaning','it_definition','common_usage'],
    ['it_definition','core_content','common_usage','usage_example'],
  ][stage - 1];
  return Object.fromEntries(keys.map(key => [key, true]));
}
function playStagePronunciations() {
  const stage = current.learning_stage ?? 1;
  if (stage === 1) startPronunciation(['term','term','full','full']);
  if (stage === 2) startPronunciation(['term','full']);
}
const tagColors = ['#a64c43','#246a62','#6f6046','#635881','#415b85'];
function renderCard(response) {
  applyCardResponse(response);
  if (response.complete) return;
  const data = response.term;
  document.querySelector('#study-unlock').hidden = true;
  learningSession.hidden = false;
  learningComplete.hidden = true;
  completionEvent.hidden = true;
  pauseButton.hidden = false;
  learningPage.setAttribute('aria-labelledby', 'term-name');
  byId('position').hidden = false;
  byId('category').textContent = data.category.name;
  byId('term-name').textContent = data.term;
  byId('term-full').textContent = data.full_name || '';
  pronunciationButtons.forEach(button => {
    const kind = button.dataset.pronunciation === 'term' ? '용어' : '풀네임';
    button.setAttribute('aria-label', `${kind} 발음 듣기`);
    button.title = `${kind} 발음 듣기`;
  });
  syncCardDisplay();
  document.querySelector('#tags').replaceChildren(...data.tags.map(({name, tag_id}) => {
    const tag = document.createElement('span');
    tag.className = 'tag';
    tag.style.setProperty('--tag-color', tagColors[tag_id % tagColors.length]);
    tag.textContent = name;
    return tag;
  }));
  answer.hidden = true;
  ratings.hidden = true;
  reveal.hidden = false;
  card.classList.add('awaiting');
  if (response.previous_rating != null) showAnswer();
  else playStagePronunciations();
}
function syncCardDisplay() {
  const data = current.term;
  if (!data) return;
  const visible = visibleFieldsForCard();
  const stage = current.learning_stage ?? 1;
  byId('term-full').hidden = !data.full_name || !visible.full_name;
  byId('full-pronunciation').hidden = byId('term-full').hidden && !data.full_name_pronunciation_audio;
  pronunciationButtons.forEach(button => {
    const term = button.dataset.pronunciation === 'term';
    button.hidden = term ? stage === 3 || !data.pronunciation_audio : !data.full_name_pronunciation_audio;
  });
  const values = {...data, common_usage:data.common_usage.join(' · '), usage_example:data.usage_example.join(' · ')};
  const paragraphs = displayFields.flatMap(([key]) => {
    if (!visible[key] || !values[key]) return [];
    const paragraph = document.createElement('p');
    paragraph.dataset.field = key;
    paragraph.textContent = values[key];
    const label = key === 'common_usage' ? '사용처' : key === 'usage_example' ? '예시' : '';
    if (!label) return [paragraph];
    const group = document.createElement('section');
    group.className = 'answer-field';
    const heading = document.createElement('h3');
    heading.className = 'answer-field-label';
    heading.textContent = label;
    group.append(heading, paragraph);
    return [group];
  });
  answer.replaceChildren(...paragraphs);
  answer.hidden = !reveal.hidden || paragraphs.length === 0;
}
function showAnswer() {
  if (!current?.term) return;
  answer.hidden = answer.childElementCount === 0;
  ratings.hidden = false;
  reveal.hidden = true;
  card.classList.remove('awaiting');
}
card.addEventListener('click', event => {
  if (!event.target.closest('[data-pronunciation]') && !window.getSelection()?.toString()) showAnswer();
});
reveal.addEventListener('click', showAnswer);
document.addEventListener('keydown', event => {
  if (event.code === 'Space' && activePage === 'learn' && !sessionComplete && !reveal.hidden &&
      !event.target.closest('button, input, a, select, textarea')) {
    event.preventDefault();
    showAnswer();
  }
});
const refreshStatistics = (() => {
  let today;
  const count = new Intl.NumberFormat('ko-KR');
  const shortDate = new Intl.DateTimeFormat('ko-KR', {
    month: 'numeric', day: 'numeric', timeZone: 'UTC'
  });
  const fullDate = new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric', month: 'long', day: 'numeric', weekday: 'short', timeZone: 'UTC'
  });
  const byId = (id) => document.getElementById(id);
  const sum = (values) => values.reduce((total, value) => total + value, 0);
  const ratings = [
    { name: '다시', color: 'again' },
    { name: '보통', color: 'normal' },
    { name: '쉬움', color: 'easy' }
  ];

  let activity = [];
  let schedule = [];

  function renderBars(target, records, series, summary) {
    const ceiling = Math.max(10, Math.ceil(Math.max(...records.map(({ total }) => total)) / 10) * 10);
    const labelIndices = records.length === 7 ? [0, 1, 2, 3, 4, 5, 6] : [0, 0.25, 0.5, 0.75, 1]
      .map((position) => Math.round(position * (records.length - 1)));
    target.dataset.density = records.length === 7 ? 'week' : 'dense';
    target.setAttribute('aria-label', summary);
    target.innerHTML = `
      <div class="bar-axis" aria-hidden="true"><span>${ceiling}</span><span>${ceiling / 2}</span><span>0</span></div>
      <div class="bar-columns" style="--columns:${records.length}" aria-hidden="true">
        ${records.map((record) => {
          const values = series.map(({ key }) => record[key]);
          const details = series.map(({ label }, index) => `${label} ${values[index]}개`).join(' · ');
          return `<div class="bar-item" title="${fullDate.format(record.date)} · ${details}">
            <div class="bar-stack" style="height:${(record.total / ceiling) * 100}%">
              ${values.map((value, index) => record.total > 0 && value > 0
                ? `<i class="${series[index].color}-color" style="height:${(value / record.total) * 100}%"></i>`
                : '').join('')}
            </div>
          </div>`;
        }).join('')}
      </div>
      <div class="bar-labels" style="--labels:${labelIndices.length}" aria-hidden="true">
        ${labelIndices.map((index) => `<span>${shortDate.format(records[index].date).replace(/\.$/, '').replace(/\.\s*/, '/')}</span>`).join('')}
      </div>`;
  }

  function renderRatings(records) {
    const values = ratings.map((_, index) => sum(records.map((record) => record.ratings[index])));
    const total = sum(values);
    const results = ratings.map((rating, index) => ({
      ...rating,
      value: values[index],
      percent: total ? (values[index] * 100 / total).toFixed(1) : '0.0'
    }));
    byId('rating-period').textContent = `최근 ${records.length}일`;
    byId('rating-total').textContent = `총 ${count.format(total)}회 평가`;
    byId('rating-chart').innerHTML = results
      .filter(({ value }) => value > 0)
      .map(({ color, value }) => `<i class="${color}-color" style="flex:${value}" aria-hidden="true"></i>`).join('');
    byId('rating-chart').setAttribute('aria-label', results.map(({ name, percent }) => `${name} ${percent}%`).join(', '));
    byId('rating-values').innerHTML = results.map(({ name, color, value, percent }) =>
      `<div><dt><i class="rating-dot ${color}-color" aria-hidden="true"></i>${name}</dt>
        <dd>${count.format(value)}회 · ${percent}%</dd></div>`).join('');
  }

  function renderActivity(days) {
    const records = activity.slice(-days);
    const total = sum(records.map((record) => record.total));
    const activeDays = records.filter((record) => record.total > 0).length;
    const summary = `최근 ${days}일 · ${activeDays}일 학습 · 하루 평균 ${(total / days).toFixed(1)}개`;
    byId('activity-summary').textContent = summary;
    renderBars(byId('activity-chart'), records, [
      { key: 'fresh', label: '신규', color: 'new' },
      { key: 'review', label: '복습', color: 'review' }
    ], `일별 학습량. ${summary}. 일별 학습량 보기에서 상세 확인.`);
    byId('activity-rows').innerHTML = records.slice().reverse().map((record) =>
      `<tr><th scope="row">${fullDate.format(record.date)}</th><td>${record.fresh}</td>
        <td>${record.review}</td><td>${record.total}</td></tr>`).join('');
    renderRatings(records);
  }

  function renderSchedule(days) {
    const records = schedule.slice(0, days);
    const total = sum(records.map((record) => record.total));
    const summary = `내일부터 ${days}일간 ${count.format(total)}개 예정`;
    byId('due-summary').textContent = summary;
    renderBars(byId('due-chart'), records, [
      { key: 'total', label: '복습 예정', color: 'due' }
    ], `일별 복습 예정량. ${summary}.`);
    byId('due-rows').innerHTML = records.map((record) =>
      `<tr><th scope="row">${fullDate.format(record.date)}</th><td>${record.total}</td></tr>`).join('');
  }

  function renderCalendar() {
    const elapsedWeekdays = (new Date(today).getUTCDay() + 6) % 7;
    const firstDate = today - (77 + elapsedWeekdays) * dayMs;
    const records = new Map(activity.map((record) => [record.date, record.total]));
    const calendar = byId('study-calendar');
    const activeDays = activity.filter((record) => record.date >= firstDate && record.total > 0).length;
    calendar.setAttribute('aria-label', `최근 12주 학습 달력. ${activeDays}일 학습.`);
    calendar.innerHTML = Array.from({ length: 84 }, (_, index) => {
      const date = firstDate + index * dayMs;
      if (date > today) return '<span aria-hidden="true"></span>';
      const total = records.get(date) ?? 0;
      const level = Math.min(4, Math.ceil(total / 5));
      return `<span data-heat="${level}" title="${fullDate.format(date)} · ${total}개" aria-hidden="true"></span>`;
    }).join('');
    byId('calendar-start').textContent = shortDate.format(firstDate);
    byId('calendar-end').textContent = shortDate.format(today);
  }

  function connectPeriod(id, render) {
    const buttons = Array.from(byId(id).querySelectorAll('button'));
    buttons.forEach((button) => {
      button.addEventListener('click', () => {
        buttons.forEach((item) => item.setAttribute('aria-pressed', String(item === button)));
        render(Number(button.dataset.days));
      });
    });
    return () => render(Number(buttons.find(button => button.getAttribute('aria-pressed') === 'true').dataset.days));
  }

  function renderDistribution(id, groups) {
    byId(id).innerHTML = groups.map(([label, total]) =>
      `<div><dt>${label}</dt><dd>${total}개</dd></div>`).join('');
  }

  const updateActivity = connectPeriod('activity-period', renderActivity);
  const updateSchedule = connectPeriod('due-period', renderSchedule);
  return () => {
    today = Date.parse(dashboard.date);
    byId('stats').querySelector('.stats-summary').hidden = false;
    const terms = dashboard.learned;
    const current = studyToday();
    const empty = terms === 0;
    byId('study-empty-stats').hidden = !empty;
    document.querySelectorAll('#stats .stat-section, #stats .actions').forEach(section => { section.hidden = empty; });
    document.querySelectorAll('#stats .stats-summary dd').forEach((element, index) => {
      element.firstChild.textContent = count.format([current.total, terms, dashboard.streak, dashboard.summary.review_remaining][index]);
    });
    const summaryLabels = document.querySelectorAll('#stats .stats-summary small');
    summaryLabels[0].textContent = `신규 ${count.format(current.fresh)} · 복습 ${count.format(current.review)}`;
    summaryLabels[1].textContent = `전체 ${count.format(dashboard.scopeCounts[2])}개 중`;
    summaryLabels[2].textContent = `밀린 복습 ${count.format(dashboard.overdue)}개`;
    if (empty) return;
    activity = Array.from({length:90}, (_, index) => {
      const day = dateAt(index - 89);
      return {date:Date.parse(day), ...(dashboard.activity[day] ?? {total:0,fresh:0,review:0,ratings:[0,0,0]})};
    });
    schedule = Array.from({length:30}, (_, index) => {
      const day = dateAt(index + 1);
      return {date:Date.parse(day), total:dashboard.due[day] ?? 0};
    });
    renderDistribution('stability-list', ['1일 미만','1~6일','7~29일','30일 이상'].map((label, i) => [label,dashboard.stability[i]]));
    renderDistribution('difficulty-list', ['낮음','보통','높음'].map((label, i) => [label,dashboard.difficulty[i]]));
    const progress = byId('stats').querySelector('.stat-progress');
    const allTerms = dashboard.scopeCounts[2];
    progress.max = Math.max(1, allTerms);
    progress.value = terms;
    progress.setAttribute('aria-label', `전체 용어 ${count.format(allTerms)}개 중 ${count.format(terms)}개 학습 시작`);
    const stageSection = progress.closest('section');
    stageSection.querySelectorAll('.stat-list dd').forEach((el,index) => { el.textContent = count.format(dashboard.stages[index]) + '개'; });
    const [termCount, percent] = stageSection.querySelectorAll('.stat-meta strong');
    termCount.textContent = count.format(terms) + '개';
    percent.textContent = (allTerms ? terms / allTerms * 100 : 0).toFixed(1) + '%';
    updateActivity();
    updateSchedule();
    renderCalendar();
  };
})();


const labels = ['학습 범위','하루 신규 학습량','학습 폰트','글자 크기','표시 정보'];
const settingsMenu = document.querySelector('#settings-menu');
settingsMenu.innerHTML = labels.map((name,index) => `
  <button type="button" class="setting-tab" data-index="${index}" aria-expanded="false">${name}</button>
  <div data-slot="${index}"></div>`).join('');
const detail = document.createElement('section');
detail.className = 'detail';
let activeSetting = 0;
const settings = {scope:'1', limit:20, font:'noto', scale:100};
const fontImages = {
  "noto": "/static/design-v4/4d7a4ab1c9f563702295.webp",
  "pretendard": "/static/design-v4/27ca562fa27e225e2611.webp",
  "nanum-square": "/static/design-v4/02555c08de62d856b5d4.webp",
  "nanum-myeongjo": "/static/design-v4/49849f383dad0ca8b7b7.webp",
  "nanum-barun": "/static/design-v4/781fc02ca170dd283283.webp",
  "ridi": "/static/design-v4/74f989faaea158cbeb57.webp",
  "gmarket": "/static/design-v4/e915225617f83cde74d1.webp",
  "nanum-neo": "/static/design-v4/813591a69fa89020bb1f.webp",
  "nanum-round": "/static/design-v4/6e49a79909ea5a3bed60.webp",
  "maru": "/static/design-v4/dca386e94717f16227de.webp",
  "line": "/static/design-v4/5351775e40cbebba5123.webp",
  "gangwon": "/static/design-v4/5f6ddd7f286742a51de5.webp",
  "gyeonggi": "/static/design-v4/d5abcfc240532430069b.webp"
};
const fontGroups = [
  { title: '기본', condition: '', fonts: [['noto', 'Noto Sans KR']] },
  { title: '1차 해금', condition: '첫 학습일 완주', fonts: [['pretendard', 'Pretendard']] },
  { title: '2차 해금', condition: '7일 연속 학습 완주', fonts: [
    ['nanum-square', '나눔스퀘어'], ['nanum-myeongjo', '나눔명조'], ['nanum-barun', '나눔바른고딕'],
    ['ridi', '리디바탕'], ['gmarket', 'Gmarket Sans']
  ] },
  { title: '3차 해금', condition: '서로 다른 카드 500개 학습 완료', fonts: [
    ['nanum-neo', '나눔스퀘어 네오'], ['nanum-round', '나눔스퀘어라운드'], ['maru', '마루부리'],
    ['line', 'LINE Seed KR'], ['gangwon', '강원교육모두체'], ['gyeonggi', '경기천년바탕']
  ] }
];
const fontNames = new Map(fontGroups.flatMap(({fonts}) => fonts));
let draftFont = settings.font;

function renderFontPicker(saveAction) {
  const groups = availableFontGroups();
  const selected = draftFont;
  const options = groups.map(({title, fonts}) => `
    <fieldset class="font-group"><legend>${title}</legend><div class="font-options">
      ${fonts.map(([key, name]) => `
        <label class="font-option">
          <input type="radio" name="study-font" value="${key}" ${key === selected ? 'checked' : ''}>
          <span>${name}</span>
        </label>`).join('')}
    </div></fieldset>`).join('');
  const lockedGroups = fontGroups.filter(group => !groups.some(available => available.title === group.title)).map(({title, condition}) =>
    `<p class="font-locked"><strong>${title}</strong> · ${condition}</p>`).join('');
  return `<div class="font-picker">
    <div class="font-picker-head">
      <p class="font-status">사용 가능한 폰트 ${groups.reduce((sum, group) => sum + group.fonts.length, 0)}개</p>
    </div>
    <form>
      <div class="font-preview">
        <small id="font-preview-name" aria-live="polite">${fontNames.get(selected)}</small>
        <img id="font-preview-image" src="${fontImages[selected]}" width="640" height="140"
          alt="CloudWatch. 클라우드 리소스의 상태를 모니터링하는 서비스.">
      </div>
      ${options}${lockedGroups}${saveAction}
    </form>
  </div>`;
}

detail.addEventListener('change', event => {
  if (event.target.name !== 'study-font') return;
  draftFont = event.target.value;
  detail.querySelector('#font-preview-name').textContent = fontNames.get(draftFont);
  detail.querySelector('#font-preview-image').src = fontImages[draftFont];
  detail.querySelector('[role="status"]').textContent = '';
});

const locked = '<p>서로 다른 용어 100개의 1단계 학습을 완료하면 사용할 수 있습니다.</p>';
const save = '<div class="save-row"><button class="action gold" type="submit">저장 →</button></div>';

const displayUnlocked = () => Boolean(dashboard?.display.unlocked);

function renderDisplaySetting(index) {
  const header = `
    <div class="font-picker-head">
      <p class="font-status">${displayUnlocked() ? '카드 표시 설정 사용 가능' : '카드 표시 설정 잠김'}</p>
    </div>`;
  if (!displayUnlocked()) return header + locked;
  if (index === 3) {
    return header + `<form>
      <div class="font-scale-control">
        <label for="study-scale">학습 카드 글자 크기</label>
        <output id="study-scale-output" for="study-scale">${settings.scale}%</output>
        <input id="study-scale" name="study-scale" type="range" min="50" max="200" step="1" value="${settings.scale}">
        <span class="font-scale-range"><span>50%</span><span>100% 기본</span><span>200%</span></span>
      </div>
      <div class="display-sample" id="scale-sample" style="--sample-scale:${settings.scale/100}">
        <strong lang="en">CloudWatch</strong>
        <p>클라우드 서비스의 상태를 모니터링하는 서비스.</p>
      </div>
      ${save}
    </form>`;
  }
  const visible = visibleFieldsForCard(true);
  return header + `<form>
    <fieldset class="display-fields">
      <legend>카드에 표시할 항목</legend>
      ${displayFields.map(([key,label]) => `
        <label><input name="visible-fields" type="checkbox" value="${key}" ${visible[key] ? 'checked' : ''}>${label}</label>`).join('')}
    </fieldset>
    <div class="display-sample" id="visibility-sample">
      <strong lang="en">CloudWatch</strong>
      <ul>${displayFields.map(([key,label]) => `<li data-display-field="${key}" ${visible[key] ? '' : 'hidden'}>${label}</li>`).join('')}</ul>
      <p id="visibility-empty" ${Object.values(visible).some(Boolean) ? 'hidden' : ''}>선택한 표시 항목이 없어요.</p>
    </div>
    ${save}
  </form>`;
}

detail.addEventListener('input', event => {
  const input = event.target;
  if (input.name === 'study-scale') {
    detail.querySelector('#study-scale-output').value = `${input.value}%`;
    detail.querySelector('#scale-sample').style.setProperty('--sample-scale', Number(input.value) / 100);
  } else if (input.name === 'visible-fields') {
    detail.querySelector(`[data-display-field="${input.value}"]`).hidden = !input.checked;
    detail.querySelector('#visibility-empty').hidden = Boolean(detail.querySelector('[name="visible-fields"]:checked'));
  } else return;
  detail.querySelector('[role="status"]').textContent = '';
});


function placeSetting() {
  if (activeSetting < 0) {
    detail.remove();
    return;
  }
  document.querySelector(settingsMobile.matches ? `[data-slot="${activeSetting}"]` : '#desktop-setting').append(detail);
}

function renderSetting(index) {
  activeSetting = index;
  settingsMenu.querySelectorAll('button').forEach(button =>
    button.setAttribute('aria-expanded', Number(button.dataset.index) === index));
  if (index < 0) {
    detail.remove();
    return;
  }
  const forms = [
    `<form>
      <label class="choice"><input type="radio" name="scope" value="1" ${settings.scope==='1'?'checked':''}>필수<span>${formatCount(dashboard.scopeCounts[1])}개</span></label>
      <label class="choice"><input type="radio" name="scope" value="2" ${settings.scope==='2'?'checked':''}>전체<span>${formatCount(dashboard.scopeCounts[2])}개</span></label>
      <p>학습 범위는 신규 학습에 적용되며 기존 복습 일정은 유지됩니다.</p>${save}
    </form>`,
    `<form><label class="limit">하루에 <input type="number" name="limit" min="1" step="1" required value="${settings.limit}">개 학습</label>
      <p>복습 용어는 신규 학습량에 포함되지 않습니다.</p>
      ${save}</form>`,
    () => renderFontPicker(save),
    () => renderDisplaySetting(3), () => renderDisplaySetting(4)
  ];
  const panel = forms[index];
  detail.innerHTML = `<h2>${labels[index]}</h2>${typeof panel === 'function' ? panel() : panel}<p role="status"></p>`;
  placeSetting();
}
detail.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.target;
  const status = detail.querySelector('[role="status"]');
  const submit = form.querySelector('[type=submit]');
  submit.disabled = true;
  const values = new FormData(form);
  try {
    if (values.has('scope') || values.has('limit')) {
      await requestJson('/api/settings', 'PUT', {
        learning_scope:Number(values.get('scope') ?? settings.scope),
        daily_new_limit:Number(values.get('limit') ?? settings.limit),
      });
    } else if (values.has('study-font')) {
      const key = values.get('study-font');
      await requestJson('/api/design-v4/font', 'PUT', {font_key:fontKeys[key] ?? key});
    } else {
      const selected = new Set(values.getAll('visible-fields'));
      const visibility = form.querySelector('[name="visible-fields"]')
        ? Object.fromEntries(displayFields.map(([key]) => [key, selected.has(key)]))
        : dashboard.display.field_visibility;
      await requestJson('/api/display-settings', 'PUT', {
        font_key:fontKeys[settings.font] ?? settings.font,
        font_scale_percent:Number(values.get('study-scale') ?? settings.scale),
        field_visibility:visibility,
      });
    }
    await refreshDashboard();
    status.textContent = '저장했어요.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
settingsMenu.addEventListener('click', event => {
  const button = event.target.closest('.setting-tab');
  if (!button) return;
  const index = Number(button.dataset.index);
  if (index === 2 && activeSetting !== 2) draftFont = settings.font;
  renderSetting(settingsMobile.matches && activeSetting === index ? -1 : index);
});
settingsMobile.addEventListener('change', () => {
  if (!settingsMobile.matches && activeSetting < 0) renderSetting(0);
  else placeSetting();
});
(() => {
  const section = document.querySelector('#learning-posters');
  const windowFrame = section.querySelector('.poster-window');
  const track = section.querySelector('.poster-track');
  const posters = Array.from(track.querySelectorAll('img'));
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let inView = false;
  let current = 0;
  let timer;

  posters.slice(0, 3).forEach((poster) => {
    const copy = poster.cloneNode();
    copy.alt = '';
    copy.setAttribute('aria-hidden', 'true');
    copy.setAttribute('data-copy', '');
    track.append(copy);
  });

  function updatePosition(reset = false) {
    if (reset) track.setAttribute('data-reset', '');
    const gap = parseFloat(getComputedStyle(track).columnGap);
    const distance = posters[0].getBoundingClientRect().width + gap;
    track.style.setProperty('--poster-offset', `-${current * distance}px`);
    if (reset) {
      void track.offsetWidth;
      track.removeAttribute('data-reset');
    }
  }

  function schedule() {
    clearTimeout(timer);
    if (activePage !== 'home' || !inView || document.hidden || reducedMotion.matches) return;
    timer = setTimeout(() => {
      if (current === posters.length) {
        current = 0;
        updatePosition(true);
      }
      current += 1;
      updatePosition();
      schedule();
    }, 4200);
  }

  new ResizeObserver(() => {
    if (current === posters.length) current = 0;
    updatePosition(true);
  }).observe(windowFrame);
  new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    schedule();
  }, {threshold: .25}).observe(windowFrame);
  document.addEventListener('visibilitychange', schedule);
  window.addEventListener('hashchange', schedule);
  reducedMotion.addEventListener('change', () => {
    current = 0;
    updatePosition(true);
    schedule();
  });
})();


const eventSeason = {
  start: '2026-12-10', end: '2026-12-31', total: 40, threshold: 10
};
const seoulDate = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Seoul', year:'numeric', month:'2-digit', day:'2-digit'
});
const eventOrnaments = [
  {
    "color": "#EAC071"
  },
  {
    "name": "분홍 하트",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 22 4.8 15q-5-6 .5-9Q9 4.7 12 9q3-4.3 6.7-3 5.5 3 .5 9z\" fill=\"#eb8c9b\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"M5.7 10q.8-1.5 2.4-1.6\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "민트 별",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 6l2.6 5.9 6.4.6-4.8 4.2 1.4 6.4-5.6-3.3-5.6 3.3 1.4-6.4L3 12.5l6.4-.6z\" fill=\"#add4b8\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><circle cx=\"12\" cy=\"12\" r=\"0.6\" fill=\"#fff0ce\"/><circle cx=\"9\" cy=\"16\" r=\"0.6\" fill=\"#fff0ce\"/><circle cx=\"15\" cy=\"16\" r=\"0.6\" fill=\"#fff0ce\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "color": "#A6D1D2"
  },
  {
    "name": "아이보리 종",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 6c-7 0-6 9-9 12q-1 1 1 2h16q2-1 1-2c-3-3-2-12-9-12z\" fill=\"#fff0ce\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"M6 17h12\" fill=\"none\" stroke=\"#f5c773\" stroke-width=\"1.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><circle cx=\"12\" cy=\"21\" r=\"1.65\" fill=\"#f5c773\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "사탕 지팡이",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M8 22V10a5 5 0 1 1 10 0v2\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"4.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><path d=\"m6 19 4-2m-4-4 4-2m.7-6.3 2.1 3.3m4.2-2 1.2 3.6\" fill=\"none\" stroke=\"#d86b6d\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
  },
  {
    "color": "#DF8D9A"
  },
  {
    "name": "라일락 리본",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 13C8 8 3 5 3 10v6c0 4 6 2 9-3 3 5 9 7 9 3v-6c0-5-5-2-9 3z\" fill=\"#c2aed9\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"m12 14-4 9 4-2 4 2-4-9z\" fill=\"#eb8c9b\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><circle cx=\"12\" cy=\"13\" r=\"2.1\" fill=\"#fff0ce\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/></svg>"
  },
  {
    "color": "#FFF0CE"
  },
  {
    "name": "파란 눈송이",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"12\" cy=\"15\" r=\"8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><path d=\"M12 8v14m-6-10 12 6M6 18l12-6m-8-2 2 2 2-2m-4 10 2-2 2 2\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "진저브레드",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 6q-4 0-4 4l1 2-4 1q-2 2 1 3l3-1-2 6q1 3 4 0l1-3 1 3q3 3 4 0l-2-6 3 1q3-1 1-3l-4-1 1-2q0-4-4-4z\" fill=\"#ac634d\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><circle cx=\"10.7\" cy=\"9.7\" r=\"0.7\" fill=\"#fff0ce\"/><circle cx=\"13.3\" cy=\"9.7\" r=\"0.7\" fill=\"#fff0ce\"/><circle cx=\"12\" cy=\"14\" r=\"0.7\" fill=\"#fff0ce\"/><circle cx=\"12\" cy=\"16\" r=\"0.7\" fill=\"#fff0ce\"/></svg>"
  },
  {
    "color": "#BBA8D1"
  },
  {
    "name": "체리 한 쌍",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"7.8\" cy=\"17.5\" r=\"4.3\" fill=\"#d86b6d\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"16.1\" cy=\"18.8\" r=\"4.1\" fill=\"#eb8c9b\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><path d=\"M8 14q.6-4 4-9 2 4 4 10m-4-10q5-1 6.7 2.3\" fill=\"none\" stroke=\"#add4b8\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
  },
  {
    "name": "초승달",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M15 6q-7 4-4 10 2 4 8 3-2 5-8 4Q3 21 4 13q1-6 11-7z\" fill=\"#f5c773\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><circle cx=\"15.8\" cy=\"10\" r=\"0.8\" fill=\"#fff0ce\"/><circle cx=\"18.6\" cy=\"13\" r=\"0.8\" fill=\"#fff0ce\"/><circle cx=\"7.4\" cy=\"17\" r=\"0.8\" fill=\"#fff0ce\"/></svg>"
  },
  {
    "color": "#D67F70"
  },
  {
    "name": "겨울 벙어리장갑",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M8 21 6 13q-1-2 1-3 1-.6 3 2V8q0-2 2-2 5 0 6 4l-1 11z\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"8\" y=\"18\" width=\"9\" height=\"4\" rx=\"1\" fill=\"#fff0ce\"/><path d=\"M11 10q1-1 2 0m-2 3 3 2\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
  },
  {
    "color": "#8DB5D6"
  },
  {
    "name": "빨간 선물 상자",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><rect x=\"4.5\" y=\"10\" width=\"15\" height=\"12\" rx=\"1.5\" fill=\"#d86b6d\"/><rect x=\"3.5\" y=\"9\" width=\"17\" height=\"4\" rx=\"1\" fill=\"#eb8c9b\"/><rect x=\"11\" y=\"9\" width=\"2\" height=\"13\" rx=\"0\" fill=\"#fff0ce\"/><path d=\"M12 9Q6 3 6 7q0 2 6 2 6-6 6-2t-6 2\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
  },
  {
    "name": "사탕 포장",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"m6 11-4-3v13l4-3h12l4 3V8l-4 3z\" fill=\"#c2aed9\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"6\" y=\"10\" width=\"12\" height=\"10\" rx=\"3\" fill=\"#eb8c9b\"/><path d=\"m8 16 3-4m1 6 4-5\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
  },
  {
    "color": "#F3D38A"
  },
  {
    "name": "보라 다이아몬드",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"m12 6 8.7 9-8.7 8.5L3.3 15z\" fill=\"#c2aed9\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"m4 15 8 .8 8-.8m-8-8 3 8-3 7-3-7z\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"0.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "유리 물방울",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 6c-1 5-7 8-7 12 0 6 14 6 14 0 0-4-6-7-7-12z\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"M8 16q-2 3 1 4\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "color": "#B3CA97"
  },
  {
    "name": "목도리 눈사람",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"12\" cy=\"17.6\" r=\"5.5\" fill=\"#fff0ce\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"12\" cy=\"10.6\" r=\"3.6\" fill=\"#fff0ce\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><rect x=\"8\" y=\"12\" width=\"8\" height=\"2\" rx=\"1\" fill=\"#d86b6d\"/><rect x=\"13\" y=\"13\" width=\"1.8\" height=\"4\" rx=\"1\" fill=\"#d86b6d\"/><circle cx=\"10.7\" cy=\"10\" r=\"0.58\" fill=\"#684735\"/><circle cx=\"13.2\" cy=\"10\" r=\"0.58\" fill=\"#684735\"/><circle cx=\"12\" cy=\"18\" r=\"0.58\" fill=\"#684735\"/><circle cx=\"12\" cy=\"21\" r=\"0.58\" fill=\"#684735\"/></svg>"
  },
  {
    "color": "#D76568"
  },
  {
    "name": "청록 랜턴",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M8 8h8l2.5 5v7L16 23H8l-2.5-3v-7z\" fill=\"#add4b8\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"M4 13 8 8h8l4 5z\" fill=\"#f5c773\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"9\" y=\"13\" width=\"6\" height=\"7\" rx=\"1\" fill=\"#fff0ce\"/><path d=\"M12 13v7\" fill=\"none\" stroke=\"#ac634d\" stroke-width=\"0.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "빨간 양말",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M8 7h9v12q-1 4-7 4H6q-4-1-2-5l4-1z\" fill=\"#d86b6d\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"7\" y=\"6\" width=\"11\" height=\"4\" rx=\"1\" fill=\"#fff0ce\"/><path d=\"M8 17q-1 2-4 2m13 0q-3 1-3 3\" fill=\"none\" stroke=\"#fff0ce\" stroke-width=\"1.25\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "color": "#FFE0BC"
  },
  {
    "name": "은빛 고드름",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"m12 6 4 5-4 12-4-12z\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"m12 8 1.2 5-1.2 8-1.2-8z\" fill=\"#fff0ce\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "name": "목마",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"m6 17 3-5 1-4 5-2 4 3 2 5-5 1-2-2-1 3 5 3-2 2-5-3-3 3-4-1z\" fill=\"#ac634d\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"M3 20q9 6 18 .5\" fill=\"none\" stroke=\"#f5c773\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><circle cx=\"15.8\" cy=\"9.3\" r=\"0.72\" fill=\"#fff0ce\"/></svg>"
  },
  {
    "color": "#A9D7CC"
  },
  {
    "name": "솔방울",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M12 6q-5 2-6 8-1 7 6 9 7-2 6-9-1-6-6-8z\" fill=\"#ac634d\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"m9 10 3 2 3-2m-7 4 4 2 4-2m-7 4 3 2 3-2\" fill=\"none\" stroke=\"#f5c773\" stroke-width=\"0.85\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><rect x=\"9.7\" y=\"5\" width=\"4.6\" height=\"2.6\" rx=\"1\" fill=\"#f5c773\"/></svg>"
  },
  {
    "color": "#C97891"
  },
  {
    "name": "곰 얼굴",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"6\" cy=\"10\" r=\"3.2\" fill=\"#d69070\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"18\" cy=\"10\" r=\"3.2\" fill=\"#d69070\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"12\" cy=\"15.5\" r=\"7.2\" fill=\"#d69070\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"12\" cy=\"18\" r=\"3.1\" fill=\"#fff0ce\"/><circle cx=\"9\" cy=\"14\" r=\"0.82\" fill=\"#684735\"/><circle cx=\"15\" cy=\"14\" r=\"0.82\" fill=\"#684735\"/><circle cx=\"12\" cy=\"17\" r=\"0.82\" fill=\"#684735\"/></svg>"
  },
  {
    "name": "푸른 꽃송이",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"12\" cy=\"9\" r=\"3.8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"17.5\" cy=\"13\" r=\"3.8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"15.4\" cy=\"19\" r=\"3.8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"8.6\" cy=\"19\" r=\"3.8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"6.5\" cy=\"13\" r=\"3.8\" fill=\"#96ccd7\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"12\" cy=\"14.3\" r=\"3.15\" fill=\"#f5c773\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/></svg>"
  },
  {
    "color": "#AED8E7"
  },
  {
    "name": "캔디 나무",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"m12 6 5 6h-2l4 5h-3l5 4H3l5-4H5l4-5H7z\" fill=\"#add4b8\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"10.5\" y=\"20\" width=\"3\" height=\"2.5\" rx=\"1\" fill=\"#ac634d\"/><circle cx=\"12\" cy=\"11\" r=\"0.9\" fill=\"#eb8c9b\"/><circle cx=\"9\" cy=\"16\" r=\"0.9\" fill=\"#eb8c9b\"/><circle cx=\"14.5\" cy=\"16\" r=\"0.9\" fill=\"#eb8c9b\"/><circle cx=\"12\" cy=\"19\" r=\"0.9\" fill=\"#eb8c9b\"/></svg>"
  },
  {
    "name": "베리 리스",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><circle cx=\"12\" cy=\"15\" r=\"8\" fill=\"#add4b8\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\"/><circle cx=\"12\" cy=\"15\" r=\"4.5\" fill=\"#416957\"/><circle cx=\"8\" cy=\"10\" r=\"1.1\" fill=\"#d86b6d\"/><circle cx=\"16\" cy=\"10\" r=\"1.1\" fill=\"#d86b6d\"/><circle cx=\"6\" cy=\"16\" r=\"1.1\" fill=\"#d86b6d\"/><circle cx=\"17\" cy=\"17\" r=\"1.1\" fill=\"#d86b6d\"/><circle cx=\"10\" cy=\"21\" r=\"1.1\" fill=\"#d86b6d\"/><path d=\"m12 7-5-2 1 5 4-1 4 1 1-5z\" fill=\"#eb8c9b\"/></svg>"
  },
  {
    "color": "#E9AF5D"
  },
  {
    "name": "눈 덮인 집",
    "art": "<svg viewBox=\"0 0 24 25\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M12 5V3q0-2 2-2\" fill=\"none\" stroke=\"#eed49b\" stroke-width=\".85\" stroke-linecap=\"round\"/><path d=\"M5 13 12 7l7 6v9H5z\" fill=\"#d69070\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><path d=\"m3 14 9-8 9 8-2 1-7-6-7 6z\" fill=\"#fff0ce\" stroke=\"#684735\" stroke-opacity=\".52\" stroke-width=\".65\" stroke-linejoin=\"round\"/><rect x=\"10.5\" y=\"17\" width=\"3\" height=\"5\" rx=\"0.6\" fill=\"#ac634d\"/><rect x=\"7\" y=\"15\" width=\"2\" height=\"2\" rx=\"0.4\" fill=\"#f5c773\"/><rect x=\"15\" y=\"15\" width=\"2\" height=\"2\" rx=\"0.4\" fill=\"#f5c773\"/></svg>"
  }
];
function roundOrnament(color) {
  return `<svg viewBox="0 0 24 25" aria-hidden="true" focusable="false">
    <path d="M12 5V3q0-2 2-2" fill="none" stroke="#eed49b" stroke-width=".85" stroke-linecap="round"/>
    <circle cx="12" cy="15.4" r="7.8" fill="${color}" stroke="#684735" stroke-opacity=".48" stroke-width=".64"/>
    <path d="M7.2 14.6q.45-2.1 2.4-3" fill="none" stroke="#fff5dd" stroke-opacity=".76" stroke-width="1.25" stroke-linecap="round"/>
    <rect x="9.7" y="5" width="4.6" height="2.6" rx="1" fill="#ebc581"/>
  </svg>`;
}
const eventTreeHosts = Array.from(document.querySelectorAll('[data-event-tree]'));
const eventFloat = document.querySelector('#event-float');
let eventLedger = {};

function makeEventTrees() {
  const rows = [[2,23,12],[3,31,21],[4,39,31],[5,48,44],[6,57,51],[6,66,59],[7,75,70],[7,82,77]];
  const positions = rows.flatMap(([count,y,width],row) =>
    Array.from({length:count}, (_, index) => ({
      x: 50-width/2+index*width/(count-1),
      y: y+((index+row)%3-1)*1.2
    })));
  const drawing = `<svg class="tree-art" viewBox="0 0 300 375" aria-hidden="true" focusable="false">
  <ellipse cx="150" cy="355" rx="107" ry="12" fill="#8a6551" opacity=".12"/>
  <path d="M120 316h60v23q-1 9-9 11h-42q-8-2-9-11z" fill="#a76655"/>
  <path d="M125 319h49" stroke="#edb39a" stroke-width="2" stroke-linecap="round"/>
  <path d="M150 42c12 21 27 39 47 56 6 5 1 13-7 12l-9-1c15 23 31 40 51 56 8 6 4 16-6 16l-16-1c17 25 37 46 58 61 7 6 5 16-6 17l-20-2c18 23 34 40 47 51 6 5 4 14-5 16-39 9-86 11-134 11s-95-2-134-11c-9-2-11-11-5-16 13-11 29-28 47-51l-20 2c-11-1-13-11-6-17 21-15 41-36 58-61l-16 1c-10 0-14-10-6-16 20-16 36-33 51-56l-9 1c-8 1-13-7-7-12 20-17 35-35 47-56z" fill="#234b40"/>
  <path d="M150 42c12 21 27 39 47 56 6 5 1 13-7 12l-9-1c15 23 31 40 51 56 8 6 4 16-6 16-62 11-90 9-152 0-10 0-14-10-6-16 20-16 36-33 51-56l-9 1c-8 1-13-7-7-12 20-17 35-35 47-56z" fill="#3d6654"/>
  <path d="M150 42c12 21 27 39 47 56 6 5 1 13-7 12-24 6-56 6-80 0-8 1-13-7-7-12 20-17 35-35 47-56z" fill="#62826a"/>
  <path d="M93 156c35 10 79 8 111-6M59 226c49 17 115 14 179-8M40 293c55 14 132 15 219-4" fill="none" stroke="#d8bc7d" stroke-width="2" stroke-linecap="round" stroke-dasharray="1 7" opacity=".7"/>
  <path d="m150 4 7.4 14.4 16.1 2.3-11.6 11.3 2.7 16-14.6-7.5-14.6 7.5 2.7-16-11.6-11.3 16.1-2.3z" fill="#edbd73" stroke="#f6daa0" stroke-width="1.5" stroke-linejoin="round"/>
  <path d="M67 82v16m-8-8h16m154 30v14m-7-7h14M29 180v15m-7.5-7.5h15m241 19v13m-6.5-6.5h13" stroke="#cc9279" stroke-width="2" stroke-linecap="round"/>
</svg>`;
  eventTreeHosts.forEach(host => {
    host.innerHTML = drawing;
    for (let index=0; index<eventSeason.total; index+=1) {
      const {x,y} = positions[(index*17)%eventSeason.total];
      const ornament = document.createElement('span');
      ornament.className = 'tree-ornament';
      ornament.style.setProperty('--tree-x', `${x}%`);
      ornament.style.setProperty('--tree-y', `${y}%`);
      host.append(ornament);
      if (host === decorationTree) {
        const place = document.createElement('button');
        place.type = 'button';
        place.className = 'placement-slot';
        place.dataset.slot = index;
        place.setAttribute('aria-label', `자리 ${index+1}`);
        place.style.setProperty('--tree-x', `${x}%`);
        place.style.setProperty('--tree-y', `${y}%`);
        place.hidden = true;
        host.append(place);
      }
    }
  });
}

function getEventDay() {
  const date = dashboard?.date ?? seoulDate.format(new Date());
  return {date, active:date>=eventSeason.start && date<=eventSeason.end};
}

function countEventOrnaments(ledger) {
  return Object.entries(ledger).reduce((sum,[key,entry]) => {
    if (key<eventSeason.start || key>eventSeason.end || !entry) return sum;
    return sum + Number(Boolean(entry.ten)) + Number(Boolean(entry.goal));
  },0);
}

function getEventProgress() {
  const {date,active} = getEventDay();
  const today=eventLedger[date];
  const count=today?.count ?? 0;
  const total=countEventOrnaments(eventLedger);
  return {date,active,count,today,total:Math.min(eventSeason.total,total)};
}

function updateEventDisplay() {
  const {date,active,count,today,total} = getEventProgress();
  eventFloat.hidden = !active;
  document.body.classList.toggle('event-visible', active);
  if (activePage === 'event') eventFloat.setAttribute('aria-current','true');
  else eventFloat.removeAttribute('aria-current');
  eventFloat.setAttribute('aria-label', `크리스마스 이벤트, 12월 31일까지 오너먼트 ${total}/${eventSeason.total}`);
  renderDecoratedTrees(total);
  decorationOpen.disabled = !active;
  if (decorationDialog.open) renderDecorationEditor();
  document.querySelectorAll('[data-event-total]').forEach(element => {
    const slash = element.hasAttribute('data-event-compact') ? '/' : ' / ';
    element.textContent = `${total}${slash}${eventSeason.total}`;
  });
  document.querySelector('#event-ten').textContent = today?.ten ? '획득' : `${Math.min(eventSeason.threshold,count)} / ${eventSeason.threshold}개`;
  document.querySelector('#event-goal').textContent = today?.goal ? '획득' : '완료 전';
  const todaysStamps = Number(Boolean(today?.ten))+Number(Boolean(today?.goal));
  document.querySelector('#event-daily').textContent = active ? (visibleDecorations(total).length===eventSeason.total ? '오너먼트 40개로 트리를 완성했어요.' : `오늘 받은 오너먼트 ${todaysStamps} / 2개`)
    : date<eventSeason.start ? '12월 10일부터 참여할 수 있어요.' : '이벤트가 끝났어요.';
  document.querySelector('#completion-event-today').textContent = active ? `오늘 받은 오너먼트 ${todaysStamps} / 2개` : '크리스마스 이벤트 기록';
}

const decorationDialog = document.querySelector('#ornament-dialog');
const decorationTree = document.querySelector('#ornament-editor-tree');
const decorationCatalog = document.querySelector('#ornament-catalog');
const decorationOpen = document.querySelector('#event-choose-ornament');
const decorationAttach = document.querySelector('#ornament-attach');
let decorations = [];
let chosenDesign = null;
let chosenSlot = null;

function ornamentArt(index) {
  const {color,art} = eventOrnaments[index];
  return color ? roundOrnament(color) : art;
}

function visibleDecorations(total) {
  return decorations.slice(0,total);
}

function renderDecoratedTrees(total) {
  const bySlot = new Map(visibleDecorations(total).map(({slot,design}) => [slot,design]));
  for (const host of eventTreeHosts) {
    host.querySelectorAll('.tree-ornament').forEach((ornament,index) => {
      const design = bySlot.get(index);
      ornament.classList.toggle('earned', design !== undefined);
      const rendered = design === undefined ? '' : String(design);
      if (ornament.dataset.shown !== rendered) {
        ornament.dataset.shown = rendered;
        ornament.innerHTML = design === undefined ? '' : ornamentArt(design);
      }
    });
  }
}

function renderDecorationEditor() {
  const {total,active} = getEventProgress();
  const visible = visibleDecorations(total);
  const usedDesigns = new Set(visible.map(({design}) => design));
  const usedSlots = new Set(visible.map(({slot}) => slot));
  const remaining = total-visible.length;
  const canChoose = active && remaining > 0;
  if (!canChoose || usedDesigns.has(chosenDesign)) chosenDesign = null;
  if (chosenDesign === null || usedSlots.has(chosenSlot)) chosenSlot = null;
  document.querySelector('#ornament-available').textContent = `달 수 있는 오너먼트 ${remaining}개`;

  decorationCatalog.querySelectorAll('button').forEach(button => {
    const design = Number(button.dataset.design);
    const used = usedDesigns.has(design);
    button.disabled = !canChoose || used;
    button.toggleAttribute('data-used',used);
    button.setAttribute('aria-pressed',String(chosenDesign===design));
  });
  decorationTree.querySelectorAll('.placement-slot').forEach(button => {
    const slot = Number(button.dataset.slot);
    button.hidden = chosenDesign === null || usedSlots.has(slot);
    button.setAttribute('aria-pressed',String(chosenSlot===slot));
  });

  decorationAttach.disabled = chosenSlot === null;
  document.querySelector('#ornament-hint').textContent = !active ? '이벤트 기간에 오너먼트를 달 수 있어요.'
    : visible.length === eventSeason.total ? '오너먼트 40개를 모두 달았어요.'
    : !remaining ? '학습을 하고 오너먼트를 모아보세요.'
    : chosenDesign === null ? '마음에 드는 장식을 골라보세요.'
    : chosenSlot === null ? '트리에서 장식을 달 자리의 원을 눌러보세요.'
    : '선택한 자리에 오너먼트를 달 수 있어요.';
}

function initializeDecorationEditor() {
  decorationCatalog.innerHTML = eventOrnaments.map(({name},index) => {
    const label = name || `둥근 볼 ${index+1}`;
    return `<button class="ornament-choice" type="button" data-design="${index}" aria-label="${label}" title="${label}" aria-pressed="false">${ornamentArt(index)}</button>`;
  }).join('');
  decorationOpen.addEventListener('click', () => {
    chosenDesign = null;
    chosenSlot = null;
    renderDecorationEditor();
    decorationDialog.showModal();
  });
  document.querySelector('#ornament-close').addEventListener('click', () => decorationDialog.close());
  decorationCatalog.addEventListener('click', event => {
    const button = event.target.closest('[data-design]');
    if (!button || button.disabled) return;
    chosenDesign = Number(button.dataset.design);
    chosenSlot = null;
    renderDecorationEditor();
  });
  decorationTree.addEventListener('click', event => {
    const button = event.target.closest('[data-slot]');
    if (!button || button.hidden) return;
    chosenSlot = Number(button.dataset.slot);
    renderDecorationEditor();
  });
  decorationAttach.addEventListener('click', async () => {
    const {total,active} = getEventProgress();
    if (!active || chosenSlot === null || chosenDesign === null || decorations.length >= total) return;
    decorationAttach.disabled = true;
    try {
      decorations = await requestJson('/api/design-v4/ornaments', 'POST', {slot:chosenSlot, design:chosenDesign});
      decorationDialog.close();
    } catch (error) {
      decorationDialog.querySelector('[role="status"]').textContent = error.message;
      return;
    } finally {
      decorationAttach.disabled = false;
    }
    updateEventDisplay();
  });
}

makeEventTrees();
initializeDecorationEditor();
updateEventDisplay();
eventFloat.addEventListener('click', () => navigate('event'));
document.querySelector('#completion-event-link').addEventListener('click', () => navigate('event'));
window.addEventListener('hashchange',updateEventDisplay);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) updateEventDisplay();
});


// Original bell recordings of three public-domain melodies.
const carolTracks = [
  "/static/design-v4/6599c1dd0ffe5faa607a.mp3",
  "/static/design-v4/a8bb467c01b09b331548.mp3",
  "/static/design-v4/b380bc7d5b76894d2ca0.mp3",
  "/static/design-v4/93f2df5e06178788f4c7.mp3",
  "/static/design-v4/50999925c68346e331de.mp3",
  "/static/design-v4/8e5d922dfc82ee928b09.mp3",
  "/static/design-v4/4aad8205b999f8782d9b.mp3",
  "/static/design-v4/9c69951e9a78dce3729f.mp3",
  "/static/design-v4/c918a8b46b7824c91ce2.mp3",
  "/static/design-v4/80f867cd7d8fac40d21a.mp3"
];
(() => {
  const carolPlayer = new Audio();
  carolPlayer.preload = 'none';
  carolPlayer.volume = .13;
  let nextTrack = 0;
  let hoverTimer;
  let attempt = 0;

  function stopCarol() {
    clearTimeout(hoverTimer);
    attempt += 1;
    carolPlayer.pause();
  }

  eventFloat.addEventListener('pointerenter', event => {
    if (event.pointerType !== 'mouse') return;
    hoverTimer = setTimeout(async () => {
      if (eventFloat.hidden || document.hidden || !pronunciationAudio.paused) return;
      const request = ++attempt;
      carolPlayer.src = carolTracks[nextTrack];
      try {
        await carolPlayer.play();
        if (request === attempt) nextTrack = (nextTrack + 1) % carolTracks.length;
      } catch {
        // Audible autoplay can require a regular page interaction first.
      }
    }, 320);
  });
  eventFloat.addEventListener('pointerleave', stopCarol);
  eventFloat.addEventListener('click', stopCarol);
  pronunciationAudio.addEventListener('play', stopCarol);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stopCarol();
  });
  window.addEventListener('hashchange', stopCarol);
})();


byId('study-open-fonts').addEventListener('click', () => location.assign('/settings?tab=font'));
initializeDesign();
