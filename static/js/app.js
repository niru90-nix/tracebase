'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
const paths = {
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M16.3 12a4.3 4.3 0 1 1-8.6 0 4.3 4.3 0 1 1 8.6 0',
  moon: 'M20.5 14.2A9 9 0 0 1 9.8 3.5 9 9 0 1 0 20.5 14.2Z',
  user: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4.5 21v-2a5 5 0 0 1 5-5h5a5 5 0 0 1 5 5v2',
  lock: 'M6 10h12a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 18 21H6a1.5 1.5 0 0 1-1.5-1.5v-8A1.5 1.5 0 0 1 6 10ZM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  eye: 'M2 12s3.7-7 10-7 10 7 10 7-3.7 7-10 7S2 12 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hide: 'M3 3l18 18M9 5.5a11 11 0 0 1 13 6.5l-3 4M6 7l-4 5s4 7 10 7l4-1m-6-8a3 3 0 0 0 4 4',
  wrench: 'M21 6a6 6 0 0 1-8 7L6 20a2.2 2.2 0 0 1-3-3l7-7a6 6 0 0 1 7-8l-4 4 4 4Z',
  shield:'M12 2 3.5 5.5V11q0 7 8.5 11 8.5-4 8.5-11V5.5ZM8.5 12l2.5 2.5 4.8-5',
  spark: 'M10 4c.8 6.1 2 7.3 8 8-6 .8-7.2 2-8 8-.8-6-2-7.2-8-8 6-.7 7.2-1.9 8-8ZM19 2v5m-2.5-2.5h5M19 17v4m-2-2h4',
  down:'m6 9 6 6 6-6', right:'m9 6 6 6-6 6', close:'m6 6 12 12M18 6 6 18', plus:'M12 4v16M4 12h16',
  list:'M9 6h12M9 12h12M9 18h12M3 6h1m-1 6h1m-1 6h1',
  panel:'M4 4h16q1 0 1 1v14q0 1-1 1H4q-1 0-1-1V5q0-1 1-1ZM9 4v16',
  logout:'M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5m-1-9h12m-5-5 5 5-5 5',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
  upload:'M12 16V3M7 8l5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  git:'M6 8v8m12-8c0 5-3 5-8 6l-3 2M9 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm0 14a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM21 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  code:'m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  copy:'M10 8h9q2 0 2 2v9q0 2-2 2h-9q-2 0-2-2v-9q0-2 2-2ZM15 5V4q0-1-1-1H5Q3 3 3 5v9q0 1 1 1h1',
  expand:'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5',
  shrink:'M3 8h5V3m8 0v5h5M8 21v-5H3m18 0h-5v5',
  history:'M3 4v6h6M3.4 10a9 9 0 1 1 1.9 8M12 7v5l3 2',
  book:'M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1Zm0 0v14',
  flow:'M3 3h7v6H3zm11 12h7v6h-7zM6.5 9v6q0 3 3 3H14m3-9V6m-3 0h6',
  alert:'M10.2 4a2.1 2.1 0 0 1 3.6 0l8 14a2 2 0 0 1-1.8 3H4a2 2 0 0 1-1.8-3ZM12 9v4.5M12 17h.01',
  send:'M12 19V5m-6 6 6-6 6 6',
  folder:'M2 6a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2Z',
  open:'M3 18V6q0-2 2-2h4l3 3h7q2 0 2 2M3 18l3-7h16l-3 9H5q-2 0-2-2Z',
  db:'M4 6c0-5 16-5 16 0s-16 5-16 0Zm0 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0',
  coffee:'M3 9h14v5q0 6-6 6H9q-6 0-6-6Zm14 1h2a3 3 0 1 1 0 6h-2M6 6V3m4 3V2m4 4V3',
  upvote:'M7 10H3v11h4zm0 0c2-1 4-4 5-8 3 0 4 2 3 7h5q2 0 1.5 3l-2 7q-.5 2-3 2H7',
  downvote:'M7 14H3V3h4zm0 0c2 1 4 4 5 8 3 0 4-2 3-7h5q2 0 1.5-3l-2-7Q19 3 16.5 3H7',
  note:'M4 4h16v12H9l-5 4ZM8 8h8m-8 4h5'
};
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'icon');
  path.setAttribute('d', paths[name]);
  svg.append(path);
  return svg;
}
function icons(root = document) {
  $$('[data-icon]', root).forEach(item => item.replaceChildren(icon(item.dataset.icon)));
}
function action(label, handler, className = 'secondary', symbol) {
  const b = el('button', className);
  b.type = 'button';
  b.title = label;
  b.setAttribute('aria-label', label);
  if (symbol) b.append(icon(symbol));
  if (!className.includes('icon-button')) b.append(label);
  b.onclick = handler;
  return b;
}
function theme(mode) {
  document.documentElement.dataset.theme = mode;
  $('.theme').replaceChildren(icon(mode === 'light' ? 'moon' : 'sun'));
  localStorage.setItem('theme', mode);
}
icons();
theme(localStorage.getItem('theme') || 'dark');
$('.theme').onclick = () => theme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');

let toastTimer;
function notify(message) {
  clearTimeout(toastTimer);
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 3500);
}
async function request(url, data, stream = false) {
  const options = {headers: {'X-Tracebase': '1'}};
  if (data !== undefined) {
    options.method = 'POST';
    if (data instanceof FormData) options.body = data;
    else {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(data);
    }
  }
  const response = await fetch('/api/' + url, options);
  if (response.status === 401 && url !== 'login') location.replace('/login');
  if (!response.ok) {
    const json = await response.json().catch(() => ({}));
    throw new Error(json.detail || 'Request failed. Try again.');
  }
  return stream ? response : response.json();
}
function errorIn(root, error) {
  let box = $('.error', root);
  if (!box) { box = el('p', 'error'); box.setAttribute('role', 'alert'); root.append(box); }
  box.textContent = error.message;
  box.hidden = false;
}
function signIn() {
  const form = $('#login-form');
  const update = () => $$('.account').forEach(row => row.setAttribute('aria-pressed',
    String(row.dataset.user === $('#username').value && row.dataset.pass === $('#password').value)));
  $$('.account').forEach(row => row.onclick = () => {
    $('#username').value = row.dataset.user;
    $('#password').value = row.dataset.pass;
    $('#login-error').hidden = true;
    update();
  });
  form.oninput = update;
  $('#reveal').onclick = () => {
    const show = $('#password').type === 'password';
    $('#password').type = show ? 'text' : 'password';
    $('#reveal').replaceChildren(icon(show ? 'hide' : 'eye'));
    $('#reveal').title = show ? 'Hide password' : 'Show password';
    $('#reveal').setAttribute('aria-label', $('#reveal').title);
  };
  form.onsubmit = async event => {
    event.preventDefault();
    $('button[type=submit]', form).disabled = true;
    try { await request('login', Object.fromEntries(new FormData(form))); location.replace('/'); }
    catch (e) { errorIn(form, e); $('button[type=submit]', form).disabled = false; }
  };
}

const desk = $('#desk');
const modal = $('#modal');
const chat = $('#conversation');
const viewer = desk?.dataset.role === 'Read_Only_Viewer';
const small = matchMedia('(max-width: 800px)');
const collapsed = new Set();
const conversations = new Map();
let files = [], selected, generation = 0, busy = false, previousId = null;
function show(title, template) {
  $('#dialog-title').textContent = title;
  const body = $('#modal-body');
  body.replaceChildren();
  if (template) { body.append($(template).content.cloneNode(true)); icons(body); }
  modal.showModal();
  return body;
}
function fileIcon(lang) {
  if (lang === 'COBOL') return el('b', 'cobol-icon', 'C');
  const item = el('i', lang === 'Java' ? 'java-icon' : 'sql-icon');
  item.append(icon(lang === 'Java' ? 'coffee' : 'db'));
  return item;
}
function drawTree() {
  const tree = $('#tree');
  tree.replaceChildren();
  const filter = $('#filter').value.toLowerCase().trim();
  const groups = [['sample', 'Samples'], ['upload', 'Uploads'], ['git', 'Repositories']];
  for (const [group, label] of groups) {
    const items = files.filter(f => (group === 'git' ? ['github','local'].includes(f.origin) : f.origin === group)
      && (f.name + ' ' + f.language).toLowerCase().includes(filter));
    if (!items.length) continue;
    const open = !collapsed.has(group) || Boolean(filter);
    const folder = action(label, () => {
      if (open) collapsed.add(group); else collapsed.delete(group);
      drawTree();
    }, 'folder');
    folder.prepend(icon(open ? 'down' : 'right'), icon(open ? 'open' : 'folder'));
    folder.append(el('small', '', items.length));
    folder.setAttribute('aria-expanded', String(open));
    tree.append(folder);
    if (!open) continue;
    const list = el('div', 'files');
    for (const f of items) {
      const row = action(f.name, () => choose(f.id), 'file');
      const duplicate = files.filter(x => x.name === f.name && x.origin === f.origin).length > 1;
      row.replaceChildren(fileIcon(f.language), el('span', '', f.name));
      if (duplicate) row.append(el('small', '', '#' + f.id));
      row.title = f.location + ' · ' + f.digest;
      if (selected?.id === f.id) row.setAttribute('aria-current', 'page');
      list.append(row);
    }
    tree.append(list);
  }
  if (!tree.childElementCount) tree.append(el('p', 'empty', 'No matching files.'));
}
function mobilePane(pane) {
  desk.dataset.pane = pane;
  $$('.tabs button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.pane === pane)));
}
function sidebar(open) {
  desk.classList.toggle('drawer', open && small.matches);
  desk.classList.toggle('no-files', !open && !small.matches);
  $('#backdrop').hidden = !(open && small.matches);
}
function jump(start, end) {
  $$('.marked').forEach(item => item.classList.remove('marked'));
  for (let n = start; n <= end; n++) $('#L' + n)?.classList.add('marked');
  $('#cursor').textContent = 'Ln ' + start;
  const row = $('#L' + start);
  if (row) $('#source').scrollTop = Math.max(0, row.offsetTop - 65);
  mobilePane('code');
}
function renderSource(m) {
  $('#type-icon').replaceChildren(fileIcon(m.language));
  $('#filename').textContent = m.name;
  $('#language').textContent = m.language;
  $('#line-count').textContent = m.code.split('\n').length + ' lines';
  $('#cursor').textContent = 'Ln 1';
  const fragment = document.createDocumentFragment();
  m.highlighted.split('\n').forEach((html, idx) => {
    const row = el('div', 'line');
    row.id = 'L' + (idx + 1);
    const content = el('span', 'syntax');
    // The only HTML sink accepts the server's Pygments-escaped token output.
    content.innerHTML = html;
    row.append(el('span', 'ln', idx + 1), content);
    fragment.append(row);
  });
  $('#source').replaceChildren(fragment);
  $('#source').scrollTo(0, 0);
  if (!viewer) $('#context').replaceChildren(fileIcon(m.language), el('span', '', m.name));
}
async function choose(id, range) {
  if (busy) return notify('Wait for the current analysis to finish.');
  if (small.matches) sidebar(false);
  if (id !== selected?.id) {
    const turn = ++generation;
    try {
      const m = await request('modules/' + id);
      if (turn !== generation) return;
      if (selected && !viewer) {
        conversations.set(selected.id, {nodes: Array.from(chat.children), previousId,
          scroll: $('#chat-body').scrollTop, draft: $('#question').value});
      }
      selected = m;
      drawTree();
      renderSource(m);
      clearChat();
      const cached = conversations.get(m.id);
      if (cached) {
        conversations.delete(m.id);
        previousId = cached.previousId;
        chat.replaceChildren(...cached.nodes);
        $('.welcome').hidden = Boolean(chat.childElementCount);
        $('#chat-body').scrollTop = cached.scroll;
        $('#question').value = cached.draft;
        $('#send').disabled = !cached.draft.trim();
      }
    } catch (e) { return notify(e.message); }
  }
  if (range) jump(range.start, range.end);
  else mobilePane('code');
}
async function refresh(id) {
  files = await request('modules');
  drawTree();
  if (files.length) await choose(id || files[0].id);
}
function details() {
  if (!selected) return;
  const body = show('Snapshot details');
  body.append(el('h3', '', selected.name), el('p', 'subtle', selected.location),
    el('p', 'meta', selected.language + ' · ' + selected.origin + ' · ' + selected.digest),
    el('h3', '', 'Commit history'));
  if (!selected.commits.length) body.append(el('p', 'subtle', 'No Git history for this snapshot.'));
  for (const c of selected.commits) {
    const item = el('div', 'log-row');
    item.append(el('code', '', c.sha.slice(0,8) + ' · ' + c.date.slice(0,10)), el('p', '', c.message));
    body.append(item);
  }
}
function importDialog(repo) {
  const body = show(repo ? 'Import from Git' : 'Upload file', repo ? '#repo-template' : '#upload-template');
  const form = $('form', body);
  if (repo) {
    form.elements.source.onchange = () => {
      for (const field of ['repository', 'ref']) {
        form.elements[field].disabled = form.elements[field].parentElement.hidden = form.elements.source.value === 'local';
      }
    };
  } else {
    const input = $('input', form);
    const drop = $('.drop', form);
    input.onchange = () => { if (input.files.length) $('strong', drop).textContent = input.files[0].name; };
    drop.ondragover = e => { e.preventDefault(); drop.classList.add('hover'); };
    drop.ondragleave = () => drop.classList.remove('hover');
    drop.ondrop = e => {
      e.preventDefault(); drop.classList.remove('hover');
      if (e.dataTransfer.files.length !== 1) return errorIn(form, new Error('Choose one file at a time.'));
      input.files = e.dataTransfer.files;
      input.onchange();
    };
  }
  form.onsubmit = async e => {
    e.preventDefault();
    const button = $('button', form);
    button.disabled = true;
    try {
      const data = new FormData(form);
      const m = await request('modules/' + (repo ? 'repository' : 'upload'), repo ? Object.fromEntries(data) : data);
      modal.close();
      $('#filter').value = '';
      collapsed.delete(repo ? 'git' : 'upload');
      await refresh(m.id);
      notify(m.name + ' is indexed.');
    } catch (err) { errorIn(form, err); } finally { button.disabled = false; }
  };
}
function clearChat() {
  if (busy) return;
  previousId = null;
  chat.replaceChildren();
  $('.welcome').hidden = false;
  if (!viewer) { $('#question').value = ''; $('#send').disabled = true; }
  $('#chat-body').scrollTop = 0;
}
function feedbackBar(answer) {
  const row = el('div', 'feedback');
  const post = async (vote, notes) => {
    answer.feedback = await request('feedback/' + answer.id, {vote, notes});
    draw();
  };
  function edit(vote) {
    const body = show('Review answer');
    const note = el('textarea');
    note.rows = 4;
    note.maxLength = 1500;
    note.placeholder = 'Add a correction or explain your rating…';
    note.setAttribute('aria-label', 'Correction notes');
    note.value = answer.feedback?.notes || '';
    const choices = el('div', 'choice-row');
    const chooseVote = value => {
      vote = value;
      Array.from(choices.children).forEach((b,i) => b.setAttribute('aria-pressed', String(vote === (i ? -1 : 1))));
    };
    choices.append(action('Helpful', () => chooseVote(1), 'secondary', 'upvote'),
      action('Needs work', () => chooseVote(-1), 'secondary', 'downvote'));
    chooseVote(vote);
    body.append(choices, note, el('p', 'meta', 'Notes are visible to admins. Masked notes may inform your future model prompts for this file.'),
      action('Save feedback', async () => {
        if (!vote) return errorIn(body, new Error('Select a rating.'));
        try { await post(vote, note.value); modal.close(); notify('Feedback saved.'); }
        catch (e) { errorIn(body, e); }
      }, 'primary wide'));
  }
  function draw() {
    row.replaceChildren(el('span', '', answer.feedback ? 'Feedback saved' : 'Was this helpful?'));
    for (const vote of [1,-1]) {
      const btn = action(vote === 1 ? 'Helpful' : 'Needs work', async () => {
        try { await post(vote, answer.feedback?.notes || ''); }
        catch (e) { notify(e.message); }
      }, 'icon-button', vote === 1 ? 'upvote' : 'downvote');
      btn.setAttribute('aria-pressed', String(answer.feedback?.vote === vote));
      row.append(btn);
    }
    row.append(action(answer.feedback?.notes ? 'Edit note' : 'Add note',
      () => edit(answer.feedback?.vote), 'quiet', 'note'));
  }
  draw();
  return row;
}
function showAnswer(answer) {
  previousId = answer.id;
  const box = el('article', 'reply');
  const top = el('div', 'answer-top');
  top.append(icon('spark'), el('strong', '', answer.provider === 'offline' ? 'Local analysis' : 'AI analysis'));
  const meter = el('progress');
  meter.max = 100;
  meter.value = answer.confidence;
  meter.setAttribute('aria-label', 'Confidence');
  const confidence = el('div', 'confidence');
  const explain = '65% retrieval similarity (' + answer.similarity + '%) + 35% ' +
    (answer.provider === 'offline' ? 'structural coverage' : 'model self-evaluation') +
    ' (' + answer.self_evaluation + '%). This is an estimate, not a probability.';
  confidence.append(meter, el('span', '', answer.confidence + '% confidence'));
  confidence.title = explain;
  const score = el('details', 'score');
  const summary = el('summary');
  summary.append(confidence);
  score.append(summary, el('p', 'meta', explain));
  const flow = el('ol');
  answer.flow.forEach(step => flow.append(el('li', '', step)));
  box.append(top, score, el('h3', '', 'Code purpose'), el('p', '', answer.purpose),
    el('h3', '', 'Control flow & logic'), flow, el('h3', '', 'Dependencies & downstream impact'),
    el('p', '', answer.dependencies), el('h3', '', 'Source references'));
  const refs = el('div', 'refs');
  for (const ref of answer.sources) {
    const label = (ref.module_id === selected.id ? '' : ref.name + ' ') + 'L' + ref.start + '–' + ref.end;
    const link = action(label, () => choose(ref.module_id, ref), 'reference');
    link.title = [ref.name, ref.label, ref.relation, ref.commit?.slice(0,8)].filter(Boolean).join(' · ');
    refs.append(link);
  }
  box.append(refs, feedbackBar(answer));
  chat.append(box);
}
function bubble(question) {
  $('.welcome').hidden = true;
  const msg = el('div', 'question', question);
  chat.append(msg);
  return msg;
}
async function ask(text) {
  const question = text.trim();
  if (!question || busy || !selected) return;
  busy = true;
  $('#question').value = '';
  $('#send').disabled = true;
  const msg = bubble(question);
  const status = el('p', 'waiting', 'Preparing analysis…');
  chat.append(status);
  msg.scrollIntoView({block:'start'});
  try {
    const res = await request('chat?stream=true', {module_id:selected.id, question, previous_id:previousId}, true);
    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = '', doneAnswer = false;
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      buffer += value;
      const parts = buffer.split('\n');
      buffer = parts.pop();
      for (const part of parts.filter(Boolean)) {
        const event = JSON.parse(part);
        if (event.type === 'error') throw new Error(event.data);
        if (event.type === 'status') status.textContent = event.data;
        if (event.type === 'answer') {
          status.remove();
          showAnswer(event.data);
          doneAnswer = true;
          msg.scrollIntoView({block:'start'});
        }
      }
    }
    if (!doneAnswer) throw new Error('Incomplete response. Please retry.');
  } catch (e) {
    status.className = 'error';
    status.textContent = e.message;
    status.append(action('Retry', () => { status.remove(); msg.remove(); ask(question); }, 'quiet'));
  } finally {
    busy = false;
    $('#send').disabled = !$('#question').value.trim();
  }
}
async function historyList() {
  if (!selected || busy) return;
  const body = show('Question history');
  try {
    const list = await request('history/' + selected.id);
    body.append(el('p', 'subtle', selected.name));
    if (!list.length) body.append(el('p', 'empty', 'No questions for this module yet.'));
    for (const answer of list) {
      const b = action(answer.question, () => {
        clearChat(); bubble(answer.question); showAnswer(answer); modal.close();
      }, 'history-row');
      b.prepend(el('small', '', new Date(answer.created * 1000).toLocaleString()));
      body.append(b);
    }
  } catch (e) { errorIn(body, e); }
}
async function reviewLog() {
  const body = show('Activity & feedback');
  try {
    const {events, ratings} = await request('admin');
    body.append(el('h3', '', 'Recent feedback'));
    if (!ratings.length) body.append(el('p', 'empty', 'No feedback yet.'));
    for (const item of ratings) {
      const row = el('div', 'log-row');
      row.append(el('strong', '', (item.vote > 0 ? 'Helpful' : 'Needs work') + ' · ' + item.actor),
        el('small', '', item.file), el('p', '', item.question), el('p', 'subtle', item.notes));
      body.append(row);
    }
    body.append(el('h3', '', 'Audit log'));
    for (const e of events) {
      const row = el('div', 'log-row');
      row.append(el('small', '', new Date(e.created * 1000).toLocaleString() + ' · ' + e.actor),
        el('p', '', e.event + ' ' + e.detail));
      body.append(row);
    }
  } catch (e) { errorIn(body, e); }
}
async function logout() {
  try { await request('logout', {}); location.replace('/login'); }
  catch (e) { notify(e.message); }
}
function workspace() {
  const profile = $('#profile'), menu = $('#profile-menu');
  function toggleMenu(open) { menu.hidden = !open; profile.setAttribute('aria-expanded', String(open)); }
  profile.onclick = () => toggleMenu(menu.hidden);
  document.addEventListener('click', e => { if (!profile.contains(e.target)) toggleMenu(false); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { toggleMenu(false); if (small.matches) sidebar(false); }
  });
  $('#logout').onclick = logout;
  $('#modal-close').onclick = () => modal.close();
  $('#sidebar-toggle').onclick = () => sidebar(small.matches ? !desk.classList.contains('drawer') : desk.classList.contains('no-files'));
  $('#close-files').onclick = $('#backdrop').onclick = () => sidebar(false);
  small.onchange = () => sidebar(!small.matches);
  $('#filter-toggle').onclick = () => {
    const box = $('#filter-box'); box.hidden = !box.hidden;
    if (box.hidden) { $('#filter').value = ''; drawTree(); } else $('#filter').focus();
  };
  $('#filter').oninput = drawTree;
  $('#snapshot').onclick = details;
  $('#source').onclick = e => {
    const row = e.target.closest('.line');
    if (row && !getSelection().toString()) {
      $$('.marked').forEach(item => item.classList.remove('marked'));
      row.classList.add('marked'); $('#cursor').textContent = 'Ln ' + row.id.slice(1);
    }
  };
  $('#copy').onclick = async () => {
    try { await navigator.clipboard.writeText(selected.code); notify('Source copied.'); }
    catch { notify('Allow clipboard access to copy this file.'); }
  };
  $('#expand').onclick = () => {
    const expanded = desk.classList.toggle('expanded');
    $('#expand').replaceChildren(icon(expanded ? 'shrink' : 'expand'));
    $('#expand').title = expanded ? 'Restore panels' : 'Expand code';
    $('#expand').setAttribute('aria-label', $('#expand').title);
  };
  $$('.tabs button').forEach(btn => btn.onclick = () => mobilePane(btn.dataset.pane));
  if (!viewer) {
    $('#upload').onclick = () => importDialog(false);
    if ($('#repo')) { $('#repo').onclick = () => importDialog(true); $('#admin-log').onclick = reviewLog; }
    $('#history').onclick = historyList;
    $('#new-chat').onclick = clearChat;
    $$('.suggestions button').forEach(b => b.onclick = () => ask(b.dataset.ask));
    const field = $('#question');
    field.oninput = () => { $('#send').disabled = busy || !field.value.trim(); };
    field.onkeydown = e => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(field.value); }
    };
    $('#composer').onsubmit = e => { e.preventDefault(); ask(field.value); };
  } else $('#switch-role').onclick = logout;
  refresh().catch(e => notify(e.message));
}
if (desk) workspace(); else signIn();
