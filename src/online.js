/* ============================================================
   PTG ONLINE — لایهٔ اتصال بازی به سرور (PQ1)
   ────────────────────────────────────────────────────────────
   • هر کلیک را سرور تأیید می‌کند (کلاینت خطِ بعدی را نمی‌داند)
   • امتیاز سمت سرور حساب می‌شود
   • اگر شبکه قطع شود، بازی همچنان ادامه دارد ولی رکورد ثبت نمی‌شود
     و به کاربر گفته می‌شود (بدون ادعای بردِ قلابی)
   ============================================================ */
(() => {
  "use strict";

  const API = (location.protocol === "http:" || location.protocol === "https:") ? location.origin : "";

  const ON = {
    playerToken: sessionStorage.getItem("ptg.player") || "",
    playerName: sessionStorage.getItem("ptg.name") || "",
    studentId: sessionStorage.getItem("ptg.sid") || "",
    username: sessionStorage.getItem("ptg.un") || "",
    major: sessionStorage.getItem("ptg.major") || "",
    playerId: null,
    roundToken: "",
    roundId: null,
    fixed: 0,
    total: 0,
    mistakes: 0,
    seq: [],          // جای کلیک‌های درستِ تأییدشده (برای audit)
    startedAt: 0,
    online: !!API,
    lastError: "",
  };
  window.PTG_ON = ON;

  async function api(path, body, method = "POST") {
    if (!API) throw new Error("offline");
    const r = await fetch(API + path, {
      method,
      headers: { "Content-Type": "application/json",
        ...(ON.playerToken ? { Authorization: `Bearer ${ON.playerToken}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      cache: "no-store",
    });
    if (r.status === 401 && ON.playerToken && path !== "/api/login") {
      clearPlayer();
      location.replace("/");
    }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(data.error || "HTTP " + r.status), { status: r.status, data });
    return data;
  }

  /* ---------------- فرم ورود / ثبت‌نام (دو تب) ---------------- */
  const MAJORS = [
    "مهندسی کامپیوتر", "مهندسی نرم‌افزار", "مهندسی فناوری اطلاعات (IT)",
    "علوم کامپیوتر", "مهندسی برق", "مهندسی پزشکی", "ریاضیات و کاربردها",
    "آمار", "مهندسی مکانیک", "مهندسی عمران", "سایر رشته‌ها",
  ];

  const inputCss = "width:100%;padding:.72em .9em;border-radius:0;border:1px solid rgba(70,160,255,.34);background:rgba(2,9,26,.92);color:var(--txt);font-family:var(--f-body,inherit);font-size:15px;text-align:center;outline:none;transition:border-color .2s, box-shadow .2s;box-shadow:inset 0 0 0 1px rgba(34,211,255,.06)";
  const labelCss = "font-size:.8em;color:var(--muted);text-align:right;display:block;margin-top:8px";

  function loginSheet() {
    let el = document.getElementById("ov-login");
    if (el) return el;
    el = document.createElement("div");
    el.id = "ov-login";
    el.innerHTML = `
      <main class="access-card">
        <div class="access-art"><div class="login-brand" dir="ltr">PLAY THE GAME!</div>
          <img src="/assets/lobby.webp" alt="" width="900" height="900"></div>
        <div class="access-form">
        <div style="display:flex;gap:8px;margin:14px 0 6px">
          <button class="btn small" id="tab-login" style="flex:1">ورود</button>
          <button class="btn small ghost" id="tab-signup" style="flex:1">ثبت‌نام</button>
        </div>

        <!-- ورود -->
        <form id="pane-login" style="display:grid">
          <label for="in-user" style="${labelCss}">نام کاربری</label>
          <input id="in-user" autocomplete="username" placeholder="نام کاربری" style="${inputCss}" dir="ltr">
          <label for="in-pass" style="${labelCss}">رمز عبور</label>
          <input id="in-pass" type="password" autocomplete="current-password" placeholder="••••••••" style="${inputCss}" dir="ltr">
          <button class="btn" type="submit" style="width:100%;margin-top:14px">ورود</button>
        </form>

        <!-- ثبت‌نام -->
        <form id="pane-signup" style="display:none;grid-template-columns:1fr 1fr;gap:0 10px">
          <div><label style="${labelCss}">نام</label><input id="su-first" autocomplete="given-name" placeholder="نگار" style="${inputCss}"></div>
          <div><label style="${labelCss}">نام خانوادگی</label><input id="su-last" autocomplete="family-name" placeholder="احمدی" style="${inputCss}"></div>
          <div style="grid-column:1/-1"><label style="${labelCss}">نام کاربری (برای ورود بعدی)</label>
            <input id="su-user" autocomplete="username" placeholder="negar.a" dir="ltr" style="${inputCss}">
            <div style="font-size:.72em;color:var(--muted);text-align:right;margin-top:4px">۳ تا ۲۰ کاراکتر: حروف انگلیسی، عدد، نقطه، زیرخط</div></div>
          <div><label style="${labelCss}">شماره دانشجویی</label><input id="su-sid" inputmode="numeric" placeholder="۴۰۰۱۲۳۴۵" dir="ltr" style="${inputCss}"></div>
          <div><label style="${labelCss}">شماره تلفن</label><input id="su-phone" inputmode="tel" autocomplete="tel" placeholder="۰۹۱۲۳۴۵۶۷۸۹" dir="ltr" style="${inputCss}"></div>
          <div style="grid-column:1/-1"><label style="${labelCss}">رشتهٔ تحصیلی</label>
            <select id="su-major" style="${inputCss};appearance:none;text-align-last:center">
              <option value="">— انتخاب رشته —</option>
              ${MAJORS.map(m => `<option value="${m}">${m}</option>`).join("")}
            </select></div>
          <div style="grid-column:1/-1"><label style="${labelCss}">رمز عبور</label>
            <input id="su-pass" type="password" autocomplete="new-password" placeholder="حداقل ۸ کاراکتر" dir="ltr" style="${inputCss}">
            <div style="height:6px;border-radius:6px;background:rgba(34,211,255,.12);margin-top:6px;overflow:hidden">
              <div id="pw-bar" style="height:100%;width:0;background:linear-gradient(90deg,#ff3d7f,#b04cff,#30f0ff);transition:width .25s"></div>
            </div></div>
          <button class="btn" type="submit" style="grid-column:1/-1;width:100%;margin-top:14px">ساخت حساب</button>
        </form>

        <div id="lg-err" style="color:#ff7a9a;font-size:.85em;min-height:1.4em;margin-top:10px;text-align:center"></div>
        <p style="font-size:.75em;color:var(--muted);margin:2px 0 0;text-align:center;line-height:1.8">
          بازیکن و برگزارکننده از همین‌جا وارد می‌شوند.
        </p>
        </div>
      </main>`;
    document.body.appendChild(el);

    // Escape فرم را نمی‌بندد
    el.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); } }, true);

    const tabLogin = el.querySelector("#tab-login");
    const tabSignup = el.querySelector("#tab-signup");
    const paneLogin = el.querySelector("#pane-login");
    const paneSignup = el.querySelector("#pane-signup");
    const errBox = el.querySelector("#lg-err");

    const showTab = (which) => {
      const isLogin = which === "login";
      paneLogin.style.display = isLogin ? "grid" : "none";
      paneSignup.style.display = isLogin ? "none" : "grid";
      tabLogin.classList.toggle("ghost", !isLogin);
      tabSignup.classList.toggle("ghost", isLogin);
      errBox.textContent = "";
    };
    tabLogin.onclick = () => showTab("login");
    tabSignup.onclick = () => showTab("signup");
    const lastUser = localStorage.getItem("ptg.lastUsername");
    if (lastUser) { el.querySelector("#in-user").value = lastUser; }

    // قدرت رمز
    const pw = el.querySelector("#su-pass");
    const bar = el.querySelector("#pw-bar");
    if (pw) pw.addEventListener("input", () => {
      const v = pw.value;
      let sc = 0;
      if (v.length >= 8) sc += 40;
      if (/[A-Za-z]/.test(v) && /\d/.test(v)) sc += 30;
      if (/[^A-Za-z0-9]/.test(v)) sc += 15;
      if (v.length >= 12) sc += 15;
      bar.style.width = Math.min(100, sc) + "%";
    });

    return el;
  }

  function fieldError(msg) { const e = document.getElementById("lg-err"); if (e) e.textContent = msg; }

  function collectSignup() {
    const g = (id) => (document.getElementById(id)?.value || "").trim();
    return {
      first_name: g("su-first"), last_name: g("su-last"), username: g("su-user"),
      student_id: g("su-sid"), phone: g("su-phone"), major: g("su-major"), password: g("su-pass"),
    };
  }

  function validateSignup(d) {
    if (d.first_name.length < 2) return "نام را کامل بنویس";
    if (d.last_name.length < 2) return "نام خانوادگی را کامل بنویس";
    if (!/^[A-Za-z0-9._]{3,20}$/.test(d.username)) return "نام کاربری: ۳ تا ۲۰ کاراکتر انگلیسی/عدد/نقطه/زیرخط";
    if (!/^[0-9۰-۹]{6,12}$/.test(d.student_id)) return "شماره دانشجویی ۶ تا ۱۲ رقم است";
    if (!/^(0?9[0-9۰-۹]{9})$/.test(d.phone.replace(/[\s-]/g, ""))) return "شماره تلفن باید با ۰۹ شروع شود و ۱۱ رقم باشد";
    if (!d.major) return "رشتهٔ تحصیلی را انتخاب کن";
    if (d.password.length < 8) return "رمز عبور حداقل ۸ کاراکتر باشد";
    if (/^\d+$/.test(d.password)) return "رمز عبور فقط عدد نباشد";
    return null;
  }

  function askLogin() {
    return new Promise((resolve) => {
      const el = loginSheet();
      const done = (d) => { el.remove(); resolve(d); };

      const fail = (e) => { fieldError(e.message || "ثبت نشد"); };

      el.querySelector("#pane-login").onsubmit = async (ev) => {
        ev.preventDefault();
        const username = el.querySelector("#in-user").value.trim();
        const password = el.querySelector("#in-pass").value;
        if (!username || !password) return fieldError("نام کاربری و رمز را بنویس");
        const btn = ev.target.querySelector('button[type="submit"]');
        btn.disabled = true; btn.textContent = "…";
        try {
          const d = await api("/api/login", { username, password });
          if (!el.isConnected) return;
          if (d.role === "admin") {
            clearPlayer();
            sessionStorage.setItem("ptg.admin", d.token);
            location.replace("/admin");
            return;
          }
          saveSession(d); done(d);
        } catch (e) { btn.disabled = false; btn.textContent = "ورود"; fail(e); }
      };

      el.querySelector("#pane-signup").onsubmit = async (ev) => {
        ev.preventDefault();
        const d = collectSignup();
        const err = validateSignup(d);
        if (err) return fieldError(err);
        const btn = ev.target.querySelector('button[type="submit"]');
        btn.disabled = true; btn.textContent = "در حال ساخت…";
        try {
          const res = await api("/api/register", d);
          if (!el.isConnected) return;
          saveSession(res); done(res);
        } catch (e) { btn.disabled = false; btn.textContent = "ساخت حساب"; fail(e); }
      };
    });
  }

  function clearPlayer() {
    ON.playerToken = "";
    ["player", "name", "sid", "un", "major"].forEach(k => sessionStorage.removeItem("ptg." + k));
  }

  function saveSession(d) {
    ON.playerToken = d.player_token;
    ON.playerName = d.name;
    ON.playerId = d.player_id;
    ON.username = d.username || "";
    ON.studentId = d.student_id || "";
    ON.major = d.major || "";

    sessionStorage.setItem("ptg.player", d.player_token);
    sessionStorage.setItem("ptg.name", d.name);
    sessionStorage.setItem("ptg.sid", ON.studentId);
    sessionStorage.setItem("ptg.un", ON.username);
    sessionStorage.setItem("ptg.major", ON.major);
    localStorage.setItem("ptg.lastUsername", ON.username);   // فقط برای پرکردن فیلد ورود
  }

  async function ensurePlayer() {
    if (!API) throw new Error("بازی فقط آنلاین است");
    if (ON.playerToken && ON.playerName) return { ok: true, name: ON.playerName };
    const d = await askLogin();
    if (!d) throw new Error("بدون حساب کاربری");
    return d;
  }

  /* ---------------- شروع دور ---------------- */
  async function beginRound() {
    if (!API) throw new Error("بازی فقط روی سرور در دسترس است");
    await ensurePlayer();          // تا ورود/ثبت‌نام کامل نشود، دوری شروع نمی‌شود
    // ⛔ هیچ تنظیمی از کلاینت نمی‌رود؛ سرور تصمیم می‌گیرد کدام بازی/زبان/سطح
    const d = await api("/api/begin-round", { player_token: ON.playerToken });
    ON.roundToken = d.round_token;
    ON.roundId = d.round_id;
    ON.total = d.line_count;
    ON.fixed = 0;
    ON.mistakes = 0;
    ON.seq = [];
    ON.startedAt = Date.now();
    return d;   // { lines (shuffled), output, seconds, shields, line_count, ... }
  }

  /* ---------------- هر کلیک ---------------- */
  async function click(index) {
    if (!API || !ON.roundToken) return null;
    try {
      const d = await api("/api/click", { round_token: ON.roundToken, index });
      if (d.correct) {
        ON.fixed = d.fixed;
        ON.seq.push(index);
      } else {
        ON.mistakes = d.mistakes || ON.mistakes + 1;
        ON.fixed = 0;                       // خطا = از نو (طبق قواعد بازی)
      }
      return d;                             // { correct, fixed, total, done, mistakes }
    } catch (e) {
      ON.lastError = String(e.message || e);
      return { correct: null, error: ON.lastError };
    }
  }

  /* ---------------- پایان دور ---------------- */
  async function finish({ secondsLeft, clientScore, choice, forfeit }) {
    if (!API || !ON.roundToken) return null;
    try {
      const d = await api("/api/finish-round", {
        round_token: ON.roundToken,
        choice, forfeit,
        seq: ON.seq.length === ON.total ? ON.seq : [],   // فقط اگر کامل بود
        seconds_left: Math.max(0, Math.round(secondsLeft)),
        client_score: clientScore,
        duration_ms: Date.now() - ON.startedAt,
      });
      return d;   // { ok, win, score, correct_lines, total_lines }
    } catch (e) {
      ON.lastError = String(e.message || e);
      return { ok: false, error: ON.lastError };
    }
  }

  async function leaderboard() {
    if (!API) return null;
    try { return await api("/api/scores", null, "GET"); } catch { return null; }
  }

  /* ---------------- جدول: همیشه از سرور ---------------- */
  function sectionPage(title, id) {
    const setup = document.getElementById("scr-setup");
    setup.querySelector(".member-page")?.remove();
    setup.querySelector(".lobby-main").hidden = true;
    const page = document.createElement("main");
    page.className = "member-page";
    page.id = id;
    page.innerHTML = `<header><h1></h1><button id="btn-back-home">بازگشت به مسابقه</button></header>`;
    page.querySelector("h1").textContent = title;
    page.querySelector("button").onclick = home;
    setup.append(page);
    setup.scrollTop = 0;
    return page;
  }

  function home() {
    document.querySelector(".member-page")?.remove();
    document.querySelector(".lobby-main").hidden = false;
    fetchActive().then(paintActiveCard);
  }

  async function refreshBoard() {
    const page = sectionPage("جدول افتخار", "rankings");
    const card = document.createElement("section");
    card.className = "member-card";
    page.append(card);
    card.textContent = "در حال دریافت نتایج…";
    const rows = await leaderboard();
    if (!rows?.length) {
      card.textContent = rows ? "هنوز نتیجه‌ای برای این مرحله ثبت نشده است." : "دریافت نتایج ممکن نشد.";
      return;
    }
    card.innerHTML = `<div class="rank-row rank-head"><span>رتبه</span><span>بازیکن</span><span>خط‌ها</span><span>امتیاز</span></div>`;
    rows.forEach((row, i) => {
      const line = document.createElement("div");
      line.className = "rank-row";
      const rank = ["🥇", "🥈", "🥉"][i] || (i + 1).toLocaleString("fa-IR");
      for (const value of [rank, row.name, row.lines, row.score.toLocaleString("fa-IR")]) {
        const cell = document.createElement("span");
        cell.textContent = value;
        line.append(cell);
      }
      card.append(line);
    });
  }

  /* ---------------- وضعیت مسابقه ---------------- */
  let _activeCache = null;

  async function fetchActive() {
    try {
      _activeCache = await api("/api/active", null, "GET");
      if (_activeCache && _activeCache.now) {
        _serverSkew = _activeCache.now - Math.floor(Date.now() / 1000);
      }
      return _activeCache;
    } catch { return null; }
  }

  function paintActiveCard() {
    const a = _activeCache;
    if (!a) {
      document.getElementById("act-open").textContent = "ارتباط با سرور برقرار نشد";
      return;
    }
    const set = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = v; };
    set("act-stage", a.title || ("مرحلهٔ " + a.stage));
    set("act-mode", a.mode_name || "—");
    set("act-lang", ({ js: "JavaScript", py: "Python", cpp: "C++", java: "Java" })[a.lang] || a.lang || "—");
    set("act-level", ({ 1: "آسان", 2: "متوسط", 3: "سخت" })[a.level] || a.level || "—");

    set("act-time", a.time != null ? Number(a.time).toLocaleString("fa-IR") + " ثانیه" : "—");

    const btn = document.getElementById("btn-play-now");
    const openEl = document.getElementById("act-open");
    const cd = document.getElementById("act-countdown");

    document.getElementById("act-played").hidden = true;
    if (a.state === "soon" && a.starts_in > 0) {
      if (openEl) { openEl.textContent = "به‌زودی"; openEl.style.color = "#7841bc"; }
      if (btn) { btn.disabled = true; btn.textContent = "منتظر شروع باش ⏳"; }
      if (cd) { cd.hidden = false; startCountdown(cd, a.now + a.starts_in); }
    } else if (a.open) {
      if (openEl) { openEl.textContent = "فعال"; openEl.style.color = "#08785b"; }
      if (btn) { btn.disabled = false; btn.textContent = "شروع مسابقه"; }
      if (cd) cd.hidden = true;
    } else {
      if (openEl) { openEl.textContent = "پایان یافته"; openEl.style.color = "#9c3650"; }
      if (btn) { btn.disabled = true; btn.textContent = "این مرحله بسته است"; }
      if (cd) cd.hidden = true;
    }
    syncStageState();
  }

  /* آیا این بازیکن مرحلهٔ فعلی را بازی کرده؟ (هر مرحله یک‌بار) */
  async function syncStageState() {
    if (!ON.playerToken) return;
    try {
      const d = await api("/api/my-stage", null, "GET");
      const btn = document.getElementById("btn-play-now");
      const chip = document.getElementById("act-played");
      if (d && d.ok && d.played) {
        if (btn) { btn.disabled = true; btn.textContent = "نتیجهٔ این مرحله ثبت شد ✓"; }
        document.getElementById("act-open").textContent = "بازی شده";
        if (chip) {
          chip.hidden = false;
          chip.textContent = "امتیاز تو: " + d.score + (d.win ? " · برنده 🏆" : "");
        }
      } else if (d && d.ok && btn && _activeCache && _activeCache.open) {
        btn.disabled = false;
        btn.textContent = "شروع مسابقه";
        if (chip) chip.hidden = true;
      }
    } catch { /* آفلاین — کاری نکن */ }
  }
  window.PTGSyncStageState = syncStageState;

  /* شمارش معکوس مرحله — همه‌چیز از time سرور، نه ساعت مرورگر */
  let _cdTimer = 0;
  function startCountdown(el, targetUnix) {
    clearInterval(_cdTimer);
    const paint = () => {
      const left = Math.max(0, targetUnix - Math.floor(Date.now() / 1000) - (_serverSkew || 0));
      if (left <= 0) { clearInterval(_cdTimer); el.textContent = "الان باز می‌شود…"; return; }
      const d = Math.floor(left / 86400), h = Math.floor((left % 86400) / 3600);
      const m = Math.floor((left % 3600) / 60), sec = left % 60;
      const fa = (n) => String(n).replace(/\d/g, (x) => "۰۱۲۳۴۵۶۷۸۹"[x]);
      el.textContent = (d ? `${fa(d)} روز و ` : "") +
        `${fa(h).padStart(2, "۰")}:${fa(m).padStart(2, "۰")}:${fa(sec).padStart(2, "۰")} تا شروع`;
    };
    paint();
    _cdTimer = setInterval(paint, 1000);
  }
  let _serverSkew = 0;

  function buildLobby() {
    const setup = document.getElementById("scr-setup");
    if (!setup || document.getElementById("today-card")) return;
    const board = document.getElementById("btn-board-top");
    board.className = "lobby-action";
    board.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v6a6 6 0 0 1-12 0zM6 5H2v2q0 5 6 6m10-8h4v2q0 5-6 6m-4 2v5m-4 1h8"/></svg><span class="board-wide">جدول افتخار</span><span class="board-short">رتبه‌ها</span>`;
    const nav = document.createElement("nav");
    nav.className = "lobby-nav";
    nav.innerHTML = `<button id="btn-profile" class="lobby-action" type="button">
      <span class="profile-avatar" aria-hidden="true"><svg viewBox="0 0 24 24"><circle cx="12" cy="7.5" r="4.5"/><path d="M3.5 21a8.5 7.5 0 0 1 17 0"/></svg></span>پروفایل</button>`;
    board.onclick = refreshBoard;
    const brand = document.createElement("button");
    brand.onclick = home;
    brand.className = "lobby-brand";
    brand.dir = "ltr";
    brand.textContent = "PLAY THE GAME!";
    nav.append(brand, board);
    nav.querySelector("#btn-profile").onclick = () => window.PTGOpenProfile();
    const main = document.createElement("main");
    main.className = "lobby-main";
    main.innerHTML = `
      <h1 class="lobby-title">آمادهٔ <span>رقابتی؟</span></h1>
      <section id="today-card" aria-labelledby="act-mode">
        <img class="lobby-art" src="/assets/lobby.webp" alt="" width="900" height="900">
        <div class="lobby-details">
        <div class="lobby-state"><span id="act-stage"></span><span id="act-open" role="status">در حال دریافت مرحله…</span></div>
        <h2 id="act-mode"></h2>
        <div class="lobby-facts">
          <span><svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="9"/><path d="M12 8v5l3 2M10 1h4"/></svg><b id="act-time"></b></span>
          <span><svg viewBox="0 0 24 24"><path stroke-width="4" d="M5 19v-4m7 4V9m7 10V4"/></svg><b id="act-level"></b></span>
          <span dir="ltr"><svg viewBox="0 0 24 24"><path d="M6 7l-5 5 5 5M18 7l5 5-5 5M14 4l-4 16"/></svg><b id="act-lang"></b></span>
        </div>
        <div id="act-countdown" hidden></div><div id="act-played" hidden></div>
        <button id="btn-play-now" disabled>شروع مسابقه</button>
        </div>
      </section>`;
    // Keep the engine's setup controls mounted, but out of the lobby.
    for (const child of setup.children) child.style.display = "none";
    setup.append(nav, main);
    main.querySelector("#btn-play-now").onclick = startTodayRound;
  }

  async function startTodayRound() {
    if (!_activeCache) await fetchActive();
    if (!_activeCache) return toast("سرور در دسترس نیست", 2600);
    if (!_activeCache.open) {
      return toast(_activeCache.state === "soon"
        ? "این مرحله هنوز باز نشده — شمارش معکوس را ببین"
        : "این مرحله بسته است", 2600);
    }
    if (typeof window.newRound === "function") window.newRound(false);
  }
  window.PTGStartToday = startTodayRound;

  /* ---------------- اتصال به موتور بازی (بدون دست‌زدن به منطق UI) ---------------- */
  /* بازی پایه توابع را با نام سراسری می‌شناسد: newRound / pick / win / endRound */
  function bindEngine() {
    if (typeof window.newRound !== "function") return false;
    const engineEnd = window.endRound;
    // Local hints assume a different line ordering than the server.
    window.scheduleHint = () => {};

    // ⛔ بازیکن نباید ریاضی/درست‌بودن را از داده‌ی محلی حدس بزند؛ پس شروعِ دور هم از سرور می‌آید
    window.newRound = async function (keepSameVolunteer) {
      try {
        const round = await PTG_API.beginRound();
        if (!round) { toast("سرور در دسترس نیست؛ بازی بدون ثبت‌نام اجرا نمی‌شود", 2600); return; }

        // داده‌ی خودمان را روی موتور بنشان
        // Online algorithm topics use the server's code-order puzzles.
        S.mode = ["predict", "flash"].includes(round.mode) ? round.mode : "sort";
        S.options = round.choices || [];
        ON.flashPreview = round.preview;
        S.lang = round.lang || "js";
        S.level = round.level || 2;
        S.item = { title: round.title, output: round.output, code: round.lines.join("\n") };
        // خط‌ها به ترتیب نمایش؛ S.perm[pos]=pos یعنی تخته همان ترتیب سرور را نشان می‌دهد
        S.lines = round.lines.slice();
        S.perm = round.lines.map((_, i) => i);
        S.order = {};
        S.fixed = 0; S.combo = 0; S.score = 0; S.guesses = 0;
        S.timeLeft = round.seconds; S.timeMax = round.seconds;
        S.shields = round.shields; S.bonus = round.bonus;
        S.roundKey++;
        S.roundStartedAt = Date.now();
        // 🎯 رندر واقعی تخته — بدون این، صفحه خالی می‌ماند
        try { renderBoard(); updateHud(); } catch (e) { console.error("render failed", e); }

        // آماده‌سازی UI مطابق همان حالت
        stopFlash();
        $("ready-lang").textContent = LANGS[S.lang].name;
        $("ready-level").textContent = LEVELS[S.level].name;
        $("ready-count").textContent = round.line_count;
        $("ready-mode").textContent = _activeCache.mode_name;
        const outBlock = $("ready-output-block");
        outBlock.style.display = (S.mode === "predict" || S.mode === "graph") ? "none" : "";
        $("ready-output").textContent = round.output || "(بدون خروجی)";
        $("ready-mode-hint").textContent = S.mode === "predict" ? "خروجی درست را از بین چهار گزینه انتخاب کن." : "خط‌های کد را به ترتیب انتخاب کن.";
        applyModeLayout();
        show("scr-game");
        ov("ov-ready", true); ov("ov-win", false); ov("ov-lose", false);
        $("lose-code").style.display = "none"; ov("ov-output", false);
        S.running = false; S.paused = false;
        requestAnimationFrame(fitBoard);
      } catch (e) {
        if (e?.message === "بدون حساب کاربری") return;
        if (e && e.data && e.data.already_played) {
          toast("این مرحله را قبلاً بازی کرده‌ای — نتیجه‌ات ثبت شده است", 3400);
          syncStageState();
          show("scr-setup");
          return;
        }
        toast("مسابقه شروع نشد: " + (e.message || e), 3200);
        show("scr-setup");
      }
    };

    // ⛔ کلاینت نباید «خطِ بعدی درست» را بداند؛ پس با هر کلیک از سرور می‌پرسیم
    const flash = window.startFlash;
    window.startFlash = function () {
      const shuffled = S.lines;
      S.lines = ON.flashPreview;
      flash();
      S.lines = shuffled;
    };
    window.pick = async function (pos) {
      if (ON.checking || S.flashPhase === "show" || !S.running || S.paused) return;
      if (!API || !ON.roundToken) { toast("دور آنلاین نیست — از «شروع» دوباره وارد شو", 2400); return; }
      const index = S.perm[pos];
      ON.checking = true;
      const res = await PTG_API.click(index);
      ON.checking = false;
      if (!res) return;
      if (res.error) { toast("ارتباط با سرور قطع شد — نتیجه ثبت نمی‌شود", 2200); return; }
      if (res.correct) {
        S.fixed = res.fixed;
        S.order[index] = res.fixed;
        S.combo = (S.combo || 0) + 1;
        S.timeLeft = Math.min(S.timeMax, S.timeLeft + (S.bonus || 2));
        S.score += 100 + (S.combo - 1) * 20;
        beep(720 + S.fixed * 28, 0.07, "sine", 0.13);
        renderBoard(); updateHud();
        if (S.fixed === S.lines.length) return win();
      } else {
        beep(180, 0.28, "sawtooth", 0.2);
        if (S.shields > 0) {
          S.shields--; S.combo = 0; S.score = Math.floor(S.score / 2);
          toast("یک شیلد سوخت — خط‌ها دوباره به‌هم ریختند!", 2200);
          S.timeLeft = S.timeMax; S.perm = scramble(S.lines.length); renderBoard(); updateHud();
        } else {
          S.combo = 0; endRound("mistake");
        }
      }
    };

    window.answerPredict = async function (choice) {
      if (!S.running || S.paused || S.predictLocked || !S.options[choice]) return;
      S.predictLocked = true;
      await window.win(choice);
    };
    window.endRound = function (reason) {
      engineEnd(reason);
      finish({ secondsLeft: 0, clientScore: S.score, forfeit: true }).then(syncStageState);
    };
    window.win = async function (choice) {
      stopTimers();
      const res = await PTG_API.finish({ secondsLeft: S.timeLeft, clientScore: S.score, choice });
      if (!res || !res.ok) {
        toast(res?.error || "ارتباط با سرور قطع شد", 2600);
        show("scr-setup");
        return;
      }
      syncStageState();
      if (S.mode === "predict") {
        if (!res.win) {
          engineEnd("mistake");
          $("lose-title").textContent = "پاسخ نادرست";
          $("lose-sub").textContent = "نتیجهٔ این مرحله ثبت شد.";
          return;
        }
        S.item.output = S.options[choice];
      }
      // نمایش نتیجه‌ی معتبرِ سرور
      stopTimers(); stopFlash();
      const title = document.getElementById("win-title");
      const sub = document.getElementById("win-sub");
      if (res.win && window.PTGCelebrate) window.PTGCelebrate();
      if (title) title.textContent = res.win ? "🎉 مرتب شد!" : "پایان دور";
      if (sub) sub.textContent =
        `${ON.playerName}${ON.studentId ? " · " + ON.studentId : ""} — امتیاز سرور: ${res.score} · خط‌های درست: ${res.correct_lines}/${res.total_lines}`;
      // کدِ کامل + خروجی — همان چیزی که سالن انتظار داشت
      const wrap = document.getElementById("win-code-wrap");
      const pre = document.getElementById("win-code");
      const lbl = document.getElementById("acc-output-label");
      const out = document.getElementById("win-output");
      if (wrap && pre) {
        wrap.style.display = "";
        pre.innerHTML = "";
        // ترتیب حل‌شده = همان ترتیبی که داوطلب کلیک کرد (سرور تأییدش کرده)
        const seq = Array.isArray(ON.seq) ? ON.seq : [];
        const solved = seq.length
          ? seq.map((i) => S.lines[i]).filter((x) => x !== undefined)
          : (S.lines || []);
        solved.forEach((l, i) => {
          const esc = String(l).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
          pre.innerHTML += `<span class="n">${i + 1}</span><span class="t">${esc}</span>\n`;
        });
      }
      if (lbl) lbl.style.display = "";
      if (out) out.textContent = (S.item && S.item.output) || "";
      ov("ov-win", true);
    };

    return true;
  }

  // نگهبان: دکمهٔ شروع و کلید Space بدون ثبت‌نام کاری نمی‌کنند
  function animateScreens() {
    const style = document.createElement("style");
    style.textContent = `
      @keyframes screenIn { from { opacity:0; transform: translateY(12px) scale(.995); } to { opacity:1; transform:none; } }
      .screen.on { animation: screenIn .38s cubic-bezier(.2,.8,.2,1) both; }
    `;
    document.head.appendChild(style);
  }

  function guardStart() {
    document.addEventListener("click", (e) => {
      const b = e.target.closest && e.target.closest("#btn-start, #btn-go");
      if (!b) return;
      // «شروع» وسط دورِ فعال → دست نزن (فقط overlay را می‌بندد و تایمر را روشن می‌کند)
      if (b.id === "btn-go" && ON.roundToken) return;
      e.preventDefault(); e.stopPropagation();
      if (!ON.online) return toast("بازی فقط آنلاین و با ثبت‌نام ممکن است", 2600);
      // مسیر واحد: newRound خودش ورود/ثبت‌نام را می‌پرسد و دور تازه می‌سازد
      if (typeof window.newRound === "function") window.newRound(false);
    }, true);
    document.addEventListener("keydown", (e) => {
      if (e.key !== " " && e.code !== "Space") return;
      const tag = (e.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea") return;
      if (!ON.playerToken) { e.preventDefault(); e.stopPropagation(); }
    }, true);
  }

  async function boot2() {
    if (sessionStorage.getItem("ptg.admin")) return location.replace("/admin");
    if (ON.playerToken) {
      try {
        const me = await api("/api/me", null, "GET");
        ON.playerName = me.name;
      } catch { clearPlayer(); }
    }
    if (!ON.playerToken) await askLogin();
    animateScreens();
    guardStart();
    buildLobby();
    for (const result of ["win", "lose"]) {
      const back = document.getElementById(result === "win" ? "btn-next-vol" : "btn-lose-next");
      back.textContent = "بازگشت به مسابقه";
      back.onclick = () => { ov("ov-" + result, false); show("scr-setup"); };
      const rankings = document.getElementById(result === "win" ? "btn-to-board" : "btn-lose-board");
      rankings.textContent = "جدول افتخار";
      rankings.onclick = () => {
        ov("ov-" + result, false); show("scr-board");
      };
    }
    document.getElementById("btn-lose-same").style.display = "none";
    const engineShow = window.show;
    window.show = (id) => {
      if (id === "scr-board") {
        engineShow("scr-setup");
        return refreshBoard();
      }
      engineShow(id);
      if (id === "scr-setup") home();
    };
    document.body.classList.remove("auth-pending");
    window.PTGRefreshProfile();
    fetchActive().then(paintActiveCard);
    // تازه‌سازی خودکار: وقتی مرحله زمان‌بندی‌شده باز شد، بدون رفرش دیده شود
    setInterval(() => {
      if (document.hidden) return;
      fetchActive().then((a) => { if (a) paintActiveCard(); });
    }, 20000);

  }
  if (!bindEngine()) {
    document.addEventListener("DOMContentLoaded", () => { bindEngine(); boot2(); });
  } else {
    boot2();
  }

  window.PTG_API = { api, sectionPage, clearPlayer, ensurePlayer, beginRound, click, finish, leaderboard, ON };
})();

/* ============================================================
   پروفایل کاربر (v9) — حساب داریم، دیگر اسم نمی‌پرسیم
   ============================================================ */
(function () {
  "use strict";

  const API = (location.protocol === "http:" || location.protocol === "https:") ? location.origin : "";
  const ON = window.PTG_ON || {};

  /* ---------- دکمهٔ «پروفایل» در هدر ---------- */
  function me() { return { name: ON.playerName || "", username: ON.username || "", major: ON.major || "" }; }

  function renderAvatar(el, player) {
    if (player.avatar?.startsWith("data:image/")) {
      const img = new Image();
      img.alt = "";
      img.src = player.avatar;
      el.replaceChildren(img);
    } else {
      el.textContent = player.avatar || (player.first_name || player.name || "؟").trim().slice(0, 2);
    }
  }

  function paintProfileButton(player) {
    const btn = document.getElementById("btn-profile");
    if (!btn) return;
    renderAvatar(btn.querySelector(".profile-avatar"), player);
    btn.title = player.name ? `پروفایل ${player.name}` : "پروفایل من";
    btn.setAttribute("aria-label", btn.title);
  }

  async function fetchProfile() {
    try {
      return await window.PTG_API.api("/api/profile", null, "GET");
    } catch { return { ok: false }; }
  }

  async function refreshProfile() {
    if (!ON.playerToken) return;
    paintProfileButton(me());
    const player = await fetchProfile();
    if (player.ok) paintProfileButton(player);
  }

  /* ---------- صفحهٔ پروفایل ---------- */
  const BADGE_ICONS = { gold: "🥇", silver: "🥈", bronze: "🥉" };

  function badgeOf(row) {
    if (!row || !row.plays) return { key: "none", label: "هنوز بازی نکرده", icon: "◌" };
    if (row.wins >= 3) return { key: "gold", label: `${row.wins} برد — استاد این موضوع`, icon: "🥇" };
    if (row.wins >= 1) return { key: "bronze", label: `${row.wins} برد`, icon: "🥉" };
    return { key: "none", label: `${row.plays} بازی بدون برد`, icon: "◌" };
  }

  function esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function shell(html) {
    const el = window.PTG_API.sectionPage("پروفایل من", "ov-profile");
    el.insertAdjacentHTML("beforeend", `<section class="member-card pf-sheet">${html}</section>`);
    return el;
  }

  async function openProfile() {
    if (!ON.playerToken) {
      if (typeof window.PTG_API?.ensurePlayer === "function") {
        try { await window.PTG_API.ensurePlayer(); } catch { return; }
      }
      if (!ON.playerToken) return;
    }
    const el = shell(`
      <div class="pf-head">
        <div class="pf-av" id="pf-av">…</div>
        <div class="pf-id">
          <b id="pf-name">…</b>
          <span id="pf-un">…</span>
        </div>

      </div>
      <div class="pf-stats" id="pf-stats"></div>
      <details class="pf-edit" id="pf-edit">
        <summary>ویرایش پروفایل</summary>
        <form id="pf-form" style="display:grid;gap:8px;margin-top:10px">
          <div class="pf-2col">
            <label>نام<input id="pf-first"></label>
            <label>نام خانوادگی<input id="pf-last"></label>
          </div>
          <label>شماره تلفن<input id="pf-phone" inputmode="tel" dir="ltr"></label>
          <label>رشتهٔ تحصیلی
            <select id="pf-major">
              <option value="">— انتخاب —</option>
            </select>
          </label>
          <label>دربارهٔ من <small style="color:var(--muted);font-weight:400">(اختیاری — حداکثر ۱۶۰ نویسه)</small>
            <textarea id="pf-bio" rows="2" maxlength="160" placeholder="مثلاً: دانشجوی ترم ۴، عاشق الگوریتم و مسابقه"></textarea>
          </label>
          <label>آواتار<div class="pf-avrow" id="pf-avrow"></div></label>
          <div class="row" style="margin:6px 0 0"><button class="btn" type="submit" id="pf-save">ذخیرهٔ پروفایل</button></div>
          <div class="pf-msg" id="pf-msg"></div>
        </form>
      </details>
      <details class="pf-edit">
        <summary>نشان‌های من</summary>
        <div class="pf-badges" id="pf-badges"><span class="pf-muted">در حال بارگذاری…</span></div>
      </details>
      <details class="pf-edit">
        <summary>تغییر رمز عبور</summary>
        <form id="pf-pw" style="display:grid;gap:8px;margin-top:10px">
          <label>رمز فعلی<input id="pf-cur" type="password" autocomplete="current-password" dir="ltr"></label>
          <label>رمز جدید<input id="pf-new" type="password" autocomplete="new-password" dir="ltr"></label>
          <div class="row" style="margin:6px 0 0"><button class="btn" type="submit" id="pf-pw-save">تغییر رمز</button></div>
          <div class="pf-msg" id="pf-pw-msg"></div>
        </form>
      </details>
      <div class="row" style="margin-top:12px"><button class="btn ghost" id="pf-logout">خروج از حساب</button></div>
    `);

    el.querySelector("#pf-logout").onclick = () => {
      window.PTG_API.clearPlayer();
      location.reload();
    };
    const d = await fetchProfile();
    if (!d || !d.ok) {
      el.querySelector("#pf-name").textContent = me().name || "—";
      el.querySelector("#pf-stats").textContent = "پروفایل در دسترس نیست. اتصال را بررسی کن یا دوباره وارد شو.";
      el.querySelectorAll(".pf-edit").forEach(section => section.hidden = true);
      return;
    }

    const initial = (d.first_name || d.name || "؟").trim().slice(0, 2);
    const av = el.querySelector("#pf-av");
    renderAvatar(av, d);
    el.querySelector("#pf-name").textContent = d.name || "—";
    el.querySelector("#pf-un").textContent = "@" + (d.username || "—");

    el.querySelector("#pf-stats").innerHTML = `
      <div class="pf-stat"><b>${d.plays}</b><span>بازی</span></div>
      <div class="pf-stat"><b>${d.wins}</b><span>برد</span></div>
      <div class="pf-stat"><b>${d.best}</b><span>بهترین امتیاز</span></div>
      <div class="pf-stat"><b>${d.better_than}</b><span>نفر پایین‌تر از تو</span></div>`;

    // نشان‌ها: هر ۱۳ موضوع — آن‌هایی که بازی نکرده، قفل
    let MODE_NAMES = window.MODE_NAMES || {};
    try {
      const t = await window.PTG_API.api("/api/topics", null, "GET");
      if (t && t.ok && t.topics) { MODE_NAMES = t.topics; window.MODE_NAMES = t.topics; }
    } catch { /* نام‌ها اختیاری‌اند */ }
    const badges = d.badges || {};
    const allModes = Object.keys(MODE_NAMES);
    const rows = (allModes.length ? allModes : Object.keys(badges))
      .map((mode) => [mode, badges[mode] || { plays: 0, wins: 0, best_score: 0 }])
      .sort((a, b) => (b[1].wins - a[1].wins) || (b[1].best_score - a[1].best_score));
    const box = el.querySelector("#pf-badges");
    box.innerHTML = rows.map(([mode, row]) => {
      const bg = badgeOf(row);
      const nm = MODE_NAMES[mode] || mode;
      return `<div class="pf-badge ${bg.key}${row.plays ? "" : " locked"}" title="${esc(bg.label)}">
        <span class="pf-b-ico">${row.plays ? bg.icon : "🔒"}</span>
        <span class="pf-b-nm">${esc(nm)}</span>
        <span class="pf-b-sc">${row.plays ? row.best_score : "—"}</span>
      </div>`;
    }).join("");

    // فرم ویرایش
    el.querySelector("#pf-first").value = d.first_name || "";
    el.querySelector("#pf-last").value = d.last_name || "";
    el.querySelector("#pf-phone").value = d.phone || "";
    const bioEl = el.querySelector("#pf-bio");
    if (bioEl) bioEl.value = d.bio || "";
    const sel = el.querySelector("#pf-major");
    const majors = window.PTG_MAJORS || [
      "مهندسی کامپیوتر", "مهندسی نرم‌افزار", "مهندسی فناوری اطلاعات (IT)",
      "علوم کامپیوتر", "مهندسی برق", "مهندسی پزشکی", "ریاضیات و کاربردها",
      "آمار", "مهندسی مکانیک", "مهندسی عمران", "سایر رشته‌ها",
    ];
    sel.innerHTML = `<option value="">— انتخاب —</option>` + majors.map(m => `<option value="${m}">${m}</option>`).join("");
    sel.value = d.major || "";

    // آواتار: چند ایموجی + حروف اول
    const AVS = ["👨‍💻", "👩‍💻", "🧑‍💻", "🦉", "🐺", "🚀", "⚡", "🏆"];
    const avrow = el.querySelector("#pf-avrow");
    avrow.innerHTML = `<button type="button" class="pf-av-opt" data-av="">${esc(initial)}</button>` +
      AVS.map(a => `<button type="button" class="pf-av-opt" data-av="${a}">${a}</button>`).join("");
    let chosen = d.avatar || "";
    avrow.querySelectorAll(".pf-av-opt").forEach(btn => {
      if (btn.dataset.av === chosen) btn.classList.add("on");
      btn.onclick = () => {
        avrow.querySelectorAll(".pf-av-opt").forEach(x => x.classList.remove("on"));
        btn.classList.add("on");
        chosen = btn.dataset.av;
      };
    });

    el.querySelector("#pf-form").onsubmit = async (ev) => {
      ev.preventDefault();
      const msg = el.querySelector("#pf-msg");
      const btn = el.querySelector("#pf-save");
      btn.disabled = true; msg.textContent = "…";
      try {
        const res = await fetch(`${API}/api/profile`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            player_token: ON.playerToken,
            first_name: el.querySelector("#pf-first").value.trim(),
            last_name: el.querySelector("#pf-last").value.trim(),
            phone: el.querySelector("#pf-phone").value.trim(),
            major: el.querySelector("#pf-major").value,
            bio: el.querySelector("#pf-bio") ? el.querySelector("#pf-bio").value : "",
            avatar: chosen,
          }),
        }).then(r => r.json());
        if (!res.ok) throw new Error(res.error || "ذخیره نشد");
        msg.textContent = "✓ پروفایل ذخیره شد";
        ON.playerName = res.name; ON.major = res.major;
        sessionStorage.setItem("ptg.name", res.name);
        sessionStorage.setItem("ptg.major", res.major);
        el.querySelector("#pf-name").textContent = res.name;
        renderAvatar(av, res);
        paintProfileButton(res);
      } catch (e) {
        msg.textContent = "✕ " + (e.message || "ذخیره نشد");
      } finally { btn.disabled = false; }
    };

    el.querySelector("#pf-pw").onsubmit = async (ev) => {
      ev.preventDefault();
      const msg = el.querySelector("#pf-pw-msg");
      const btn = el.querySelector("#pf-pw-save");
      btn.disabled = true; msg.textContent = "…";
      try {
        const res = await fetch(`${API}/api/password`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            player_token: ON.playerToken,
            current: el.querySelector("#pf-cur").value,
            new: el.querySelector("#pf-new").value,
          }),
        }).then(r => r.json());
        if (!res.ok) throw new Error(res.error || "تغییر نکرد");
        msg.textContent = "✓ رمز عبور عوض شد";
        el.querySelector("#pf-cur").value = ""; el.querySelector("#pf-new").value = "";
      } catch (e) {
        msg.textContent = "✕ " + (e.message || "تغییر نکرد");
      } finally { btn.disabled = false; }
    };


  }

  window.PTGOpenProfile = openProfile;

  window.PTGRefreshProfile = refreshProfile;

})();
