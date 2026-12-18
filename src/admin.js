/* ============================================================
   پنل مدیریت PLAY THE GAME — منطق کامل
   ============================================================ */
'use strict';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString('fa-IR');
const num = (n, suffix = '') => `<span style="font-family:var(--f-body);font-variant-numeric:tabular-nums">${fmt(n)}${suffix}</span>`;
const pad = (n) => String(n).padStart(2, '0');

let TOKEN = sessionStorage.getItem('ptg.admin') || '';
let OVERVIEW = null;
let SCHED = 'manual';

/* ---------- API ---------- */
async function api(path, body, method) {
  const h = { 'Content-Type': 'application/json' };
  if (TOKEN) h.Authorization = 'Bearer ' + TOKEN;
  let res;
  try {
    res = await fetch(path, {
      method: method || (body === undefined ? 'GET' : 'POST'),
      headers: h, body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store',
    });
  } catch { throw new Error('اتصال به سرور قطع است'); }
  const ctype = res.headers.get('Content-Type') || '';
  if (ctype.includes('csv') || ctype.includes('sqlite')) return res.blob();
  let d = {};
  try { d = await res.json(); } catch {}
  if (!res.ok) {
    if (res.status === 403 && TOKEN && !path.includes('/login')) logout();
    throw Object.assign(new Error(d.error || 'خطای ' + res.status), { status: res.status });
  }
  return d;
}

/* ---------- توست ---------- */
function toast(msg, kind = '') {
  let box = $('#toasts');
  if (!box) { box = document.createElement('div'); box.id = 'toasts'; document.body.appendChild(box); }
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity .3s'; setTimeout(() => el.remove(), 320); }, 3200);
}

/* ---------- ورود/خروج ---------- */
function logout() {
  TOKEN = '';
  sessionStorage.removeItem('ptg.admin');
  location.replace('/');
}
function showTab(tab) {
  $$('.tab').forEach((t) => t.classList.toggle('on', t.id === 'tab-' + tab));
  $$('.tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  if (tab === 'dash') loadDash();
  if (tab === 'stage') loadStage();
  if (tab === 'players') loadPlayers();
  if (tab === 'results') loadResults();
  if (tab === 'settings') loadSettings();
}

/* ============================================================
   داشبورد
   ============================================================ */
async function loadDash() {
  let d;
  try { d = await api('/api/admin/overview'); } catch (e) { toast(e.message, 'err'); return; }
  OVERVIEW = d;
  const s = d.stats;
  $('#stats').innerHTML = `
    <div class="stat"><b>${fmt(s.players)}</b><span>بازیکن ثبت‌نام‌شده</span></div>
    <div class="stat"><b>${fmt(s.attempts)}</b><span>شرکت در مسابقه</span></div>
    <div class="stat"><b>${fmt(s.flags)}</b><span>پرچم ضدتقلب</span></div>
    <div class="stat"><b>${fmt((d.top || []).length)}</b><span>رکورد در جدول</span></div>`;

  const st = d.stage;
  const names = { open: 'باز', closed: 'بسته', soon: 'به‌زودی' };
  $('#state-pill').textContent = names[st.state] || st.state;
  $('#state-pill').className = 'pill' + (st.state === 'open' ? '' : st.state === 'soon' ? ' soon' : ' off');
  const levelName = { 1: 'آسان', 2: 'متوسط', 3: 'سخت' }[st.level] || st.level;
  $('#current-info').innerHTML = `
    <div style="font-family:var(--f-title);font-size:1.3rem;color:var(--txt);margin-bottom:8px">${esc(st.title || 'مرحلهٔ ' + st.stage)}</div>
    <div style="display:flex;gap:16px;flex-wrap:wrap;font-size:.82rem">
      <span>بازی: <b style="color:var(--txt)">${esc((OVERVIEW.modes || {})[st.mode] || st.mode)}</b></span>
      <span>سطح: <b style="color:var(--txt)">${esc(levelName)}</b></span>
      <span>زمان: <b style="color:var(--txt)">${num(st.time, ' ثانیه')}</b></span>
      <span>شیلد: <b style="color:var(--txt)">${num(st.shields)}</b></span>
      <span>جایزه: <b style="color:var(--txt)">${num(st.bonus, ' ثانیه')}</b></span>
    </div>`;
  $('#audit').innerHTML = (d.audit || []).slice(0, 14).map((a) => {
    const dt = new Date(a.at * 1000);
    return `<div class="audit-item"><span class="t">${pad(dt.getHours())}:${pad(dt.getMinutes())}</span>
      <span class="a">${esc(a.action)}</span><span class="d">${esc(a.detail || '')}</span></div>`;
  }).join('') || '<div class="hint">هنوز فعالیتی نیست</div>';

  // جدول برترین‌ها
  if (d.top?.length) {
    const card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = `<div class="card-head"><h2>برترین‌های همهٔ مراحل</h2></div>
      <div class="table-wrap"><table><thead><tr><th>#</th><th>نام</th><th>بازی</th><th>خط‌ها</th><th>امتیاز</th></tr></thead><tbody>
      ${d.top.map((r, i) => `<tr><td class="num">${fmt(i + 1)}</td><td>${esc(r.name)}</td>
        <td>${esc((OVERVIEW.modes || {})[r.mode] || r.mode)}</td><td class="num" data-label="خطوط">${esc(r.lines)}</td>
        <td class="num" data-label="امتیاز" style="color:var(--cyan)">${fmt(r.score)}</td></tr>`).join('')}
      </tbody></table></div>`;
    const old = $('#dash-top');
    if (old) old.remove();
    card.id = 'dash-top';
    $('#tab-dash').appendChild(card);
  }
}

/* ============================================================
   مرحله
   ============================================================ */
async function loadStage() {
  const d = await api('/api/admin/active').catch((e) => { toast(e.message, 'err'); return null; });
  if (!d) return;
  const s = d.stage;
  if (!$('#f-mode').options.length) {
    const modes = OVERVIEW?.modes || (await api('/api/admin/overview')).modes || {};
    $('#f-mode').innerHTML = Object.entries(modes).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('');
  }
  $('#f-title').value = s.title || '';
  $('#f-stage').value = s.stage;
  $('#f-mode').value = s.mode;
  $('#f-lang').value = s.lang;
  $('#f-level').value = s.level;
  $('#f-time').value = s.time;
  $('#f-shields').value = s.shields;
  $('#f-bonus').value = s.bonus;
  SCHED = s.auto ? 'auto' : 'manual';
  $$('#sched-seg button').forEach((b) => b.classList.toggle('on', b.dataset.mode === SCHED));
  $('#sched-auto').hidden = SCHED !== 'auto';
  if (s.start_at) {
    const d2 = new Date(s.start_at * 1000);
    const local = new Date(d2.getTime() - d2.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    $('#f-start').value = local;
    $('#f-window').value = Math.max(1, Math.round(((s.end_at || 0) - s.start_at) / 60) || 60);
  }
  const note = $('#stage-note');
  if (s.state === 'soon' && s.starts_in) {
    const m = Math.floor(s.starts_in / 60), sec = s.starts_in % 60;
    note.innerHTML = `⏳ مرحله به‌صورت خودکار در <b>${fmt(m)} دقیقه و ${fmt(sec)} ثانیه</b> باز می‌شود.`;
  } else if (s.state === 'open') {
    note.innerHTML = '✅ مرحله باز است — بازیکن‌ها می‌توانند بازی کنند.';
  } else {
    note.innerHTML = '🔒 مرحله بسته است.';
  }
}

async function saveStage() {
  const body = {
    title: $('#f-title').value.trim(),
    stage: +$('#f-stage').value || 1,
    mode: $('#f-mode').value,
    lang: $('#f-lang').value,
    level: +$('#f-level').value,
    time: +$('#f-time').value,
    shields: +$('#f-shields').value,
    bonus: +$('#f-bonus').value,
    auto: SCHED === 'auto' ? 1 : 0,
  };
  if (SCHED === 'auto') {
    const v = $('#f-start').value;
    if (!v) return toast('تاریخ و ساعت شروع را وارد کن', 'err');
    body.start_at = Math.floor(new Date(v).getTime() / 1000);
    body.window_min = +$('#f-window').value || 60;
  }
  try {
    await api('/api/admin/active', body);
    toast('ذخیره شد', 'ok');
    loadStage();
    loadDash();
  } catch (e) { toast(e.message, 'err'); }
}

async function stageAction(act) {
  try {
    await api('/api/admin/' + act, {});
    toast(act === 'open' ? 'مرحله باز شد' : 'مرحله بسته شد', 'ok');
    loadStage();
    loadDash();
  } catch (e) { toast(e.message, 'err'); }
}

/* ============================================================
   بازیکن‌ها
   ============================================================ */
async function loadPlayers() {
  const q = $('#pl-search').value.trim();
  const d = await api('/api/admin/players' + (q ? '?search=' + encodeURIComponent(q) : ''))
    .catch((e) => { toast(e.message, 'err'); return null; });
  if (!d) return;
  const tb = $('#pl-table tbody');
  if (!d.players.length) { tb.innerHTML = `<tr><td colspan="8" class="hint" style="text-align:center;padding:20px">—</td></tr>`; return; }
  tb.innerHTML = d.players.map((p, i) => `
    <tr>
      <td class="num" data-label="#">${fmt(i + 1)}</td>
      <td data-label="نام"><b>${esc(p.name)}</b>${p.blocked ? ' <span class="badge flag">مسدود</span>' : ''}</td>
      <td data-label="کاربری" style="direction:ltr;text-align:right;font-family:var(--f-code);font-size:.8rem">${esc(p.username) || '—'}</td>
      <td class="num" data-label="شماره دانشجویی">${esc(p.student_id) || '—'}</td>
      <td data-label="رشته">${esc(p.major) || '—'}</td>
      <td class="num" data-label="بازی‌ها">${fmt(p.plays)}</td>
      <td class="num" data-label="بهترین" style="color:var(--cyan)">${fmt(p.best)}</td>
      <td class="ops">
        ${p.blocked
          ? `<button class="btn ghost sm" data-pact="unblock" data-pid="${p.id}">آزاد</button>`
          : `<button class="btn ghost sm" data-pact="block" data-pid="${p.id}">مسدود</button>`}
        ${p.student_id ? `<button class="btn ghost sm" data-pact="release_sid" data-pid="${p.id}" title="اگر شماره اشتباه ثبت شده">آزادسازی شماره</button>` : ''}
        <button class="btn danger sm" data-pact="delete" data-pid="${p.id}">حذف</button>
      </td>
    </tr>`).join('');
}

/* ============================================================
   نتایج
   ============================================================ */
async function loadResults() {
  const d = await api('/api/admin/results').catch((e) => { toast(e.message, 'err'); return null; });
  if (!d) return;
  const tb = $('#res-table tbody');
  if (!d.rows.length) { tb.innerHTML = `<tr><td colspan="8" class="hint" style="text-align:center;padding:20px">هنوز نتیجه‌ای ثبت نشده</td></tr>`; return; }
  tb.innerHTML = d.rows.slice(0, 200).map((r, i) => `
    <tr>
      <td class="num" data-label="#">${fmt(i + 1)}</td>
      <td data-label="نام"><b>${esc(r.name)}</b></td>
      <td data-label="کاربری" style="direction:ltr;text-align:right;font-family:var(--f-code);font-size:.8rem">${esc(r.username) || '—'}</td>
      <td data-label="رشته">${esc(r.major) || '—'}</td>
      <td class="num" data-label="خطوط">${esc(r.lines)}</td>
      <td class="num" style="color:var(--cyan)">${fmt(r.score)}</td>
      <td class="num" data-label="زمان باقی‌مانده">${num(r.time_left, ' ثانیه')}</td>
      <td data-label="برچسب">${r.flag ? `<span class="badge flag" title="${esc(r.flag)}">⚠ تقلب</span>` : '<span class="badge ok">سالم</span>'}</td>
    </tr>`).join('');
}

/* ============================================================
   تنظیمات
   ============================================================ */
async function loadSettings() {
  const d = await api('/api/admin/settings').catch(() => null);
  if (!d) return;
  const s = d.settings || {};
  $('#s-title').value = s.site_title || 'PLAY THE GAME';
  $('#s-sub').value = s.site_subtitle || '';
  $('#s-reg').checked = s.registration_open !== '0';
  let majors = [];
  try { majors = JSON.parse(s.majors || '[]'); } catch {}
  $('#s-majors').value = majors.join('\n');
}

async function saveSettings() {
  const body = {
    site_title: $('#s-title').value,
    site_subtitle: $('#s-sub').value,
    registration_open: $('#s-reg').checked ? '1' : '0',
    majors: $('#s-majors').value.split('\n').map((x) => x.trim()).filter(Boolean),
  };
  try { await api('/api/admin/settings', body); toast('تنظیمات ذخیره شد', 'ok'); }
  catch (e) { toast(e.message, 'err'); }
}

async function changePw(e) {
  e.preventDefault();
  const oldp = $('#pw-old').value, n1 = $('#pw-new').value, n2 = $('#pw-new2').value;
  if (n1 !== n2) return toast('دو رمز جدید یکسان نیستند', 'err');
  try {
    await api('/api/admin/password', { old_password: oldp, new_password: n1 });
    toast('رمز عوض شد — دوباره وارد شو', 'ok');
    setTimeout(logout, 1200);
  } catch (err) { toast(err.message, 'err'); }
}

/* ============================================================
   اتصال رویدادها
   ============================================================ */
function bind() {
  $('#logout').onclick = logout;
  $$('.tabs button').forEach((b) => { b.onclick = () => showTab(b.dataset.tab); });
  $$('#sched-seg button').forEach((b) => {
    b.onclick = () => {
      SCHED = b.dataset.mode;
      $$('#sched-seg button').forEach((x) => x.classList.toggle('on', x === b));
      $('#sched-auto').hidden = SCHED !== 'auto';
    };
  });
  $('#btn-save').onclick = saveStage;
  $('#btn-open').onclick = () => stageAction('open');
  $('#btn-close').onclick = () => { if (confirm('مرحله بسته شود؟')) stageAction('close'); };
  $('#btn-save-settings').onclick = saveSettings;
  $('#pw-form').onsubmit = changePw;
  $('#btn-csv').onclick = async () => {
    try {
      const blob = await api('/api/admin/export.csv');
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'ptg-results.csv';
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) { toast(e.message, 'err'); }
  };
  $('#btn-backup').onclick = async () => {
    try {
      const blob = await api('/api/admin/backup.sqlite3');
      const a = document.createElement('a');
      const d = new Date();
      const stamp = d.getFullYear() + String(d.getMonth() + 1).padStart(2, '0') + String(d.getDate()).padStart(2, '0');
      a.href = URL.createObjectURL(blob);
      a.download = `ptg-backup-${stamp}.sqlite3`;
      a.click();
      URL.revokeObjectURL(a.href);
      toast('بکاپ دانلود شد', 'ok');
    } catch (e) { toast(e.message, 'err'); }
  };
  let timer = 0;
  $('#pl-search').oninput = () => { clearTimeout(timer); timer = setTimeout(loadPlayers, 300); };
  document.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-pact]');
    if (!b) return;
    const pid = +b.dataset.pid, act = b.dataset.pact;
    if (act === 'delete' && !confirm('این بازیکن و همهٔ نتایجش حذف شود؟')) return;
    if (act === 'release_sid' && !confirm('شمارهٔ دانشجویی آزاد شود تا بتواند دوباره ثبت‌نام کند؟')) return;
    try { await api('/api/admin/player', { player_id: pid, action: act }); toast('انجام شد', 'ok'); loadPlayers(); }
    catch (err) { toast(err.message, 'err'); }
  });
}

document.addEventListener('DOMContentLoaded', async () => {
  bind();
  if (!TOKEN) return logout();
  try {
    OVERVIEW = await api('/api/admin/overview');
    $('#panel').hidden = false;
    showTab('stage');
  } catch (err) { toast(err.message, 'err'); }
});
