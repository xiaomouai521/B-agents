/* 星芽英语 H5 · 无依赖单页应用
   设计取舍：不引入框架与构建链，保证「一个 uvicorn 命令就能跑」；
   所有屏幕共享同一份状态对象，便于后续平移到 React Native 客户端。 */

const API = "/api/v1";
const LS_KEY = "starsproud.v1";

const $ = (sel, root = document) => root.querySelector(sel);
const app = $("#app");

const store = {
  token: null,
  parentToken: null,
  role: null,
  child: null,
  familyCode: "",
  me: null,
  lesson: null,
  parentKid: null,
  aiStory: null,
};

function loadStore() {
  try {
    Object.assign(store, JSON.parse(localStorage.getItem(LS_KEY) || "{}"));
  } catch (_) {}
}
function saveStore() {
  const { token, parentToken, role, child, familyCode, authViaQuery, parentKid } = store;
  try {
    localStorage.setItem(LS_KEY, JSON.stringify({ token, parentToken, role, child, familyCode, authViaQuery, parentKid }));
  } catch (_) {
    /* 无痕模式 / 沙箱 iframe 可能禁用 localStorage，不影响本次会话 */
  }
}

function esc(str = "") {
  return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, { method = "GET", body, token, retry = true } = {}) {
  const useToken = token ?? (store.role === "parent" ? store.parentToken : store.token);
  const headers = { "Content-Type": "application/json" };
  if (useToken) {
    headers.Authorization = `Bearer ${useToken}`;
    // 有些预览代理会过滤 Authorization，自定义头一般能过
    headers["X-StarSprout-Token"] = useToken;
  }
  // 兜底模式：URL 参数一定透传（首次遇到 401 才会自动切换）
  const url = API + path + (useToken && store.authViaQuery ? `${path.includes("?") ? "&" : "?"}t=${encodeURIComponent(useToken)}` : "");
  let res;
  try {
    res = await fetch(url, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (_) {
    // 网络层失败（断网/代理断开）：交给调用方决定是否进入离线队列
    const err = new Error("现在没有网络，先记在本机");
    err.offline = true;
    throw err;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && useToken && retry) {
      // 代理把令牌头剥掉了：切到 URL 参数模式重试一次
      store.authViaQuery = true;
      return api(path, { method, body, token: useToken, retry: false });
    }
    if (res.status === 401) {
      store.token = null;
      store.role = null;
      saveStore();
    }
    // detail 可能是字符串，也可能是配额这类结构化对象（402）
    const detail = data.detail;
    const message =
      typeof detail === "string" ? detail : detail && detail.message ? detail.message : "网络开小差了，再试一次";
    const err = new Error(message);
    err.status = res.status;
    err.payload = typeof detail === "object" ? detail : null;
    throw err;
  }
  return data;
}

/* ------------------------------------------------------------------ 语音 */
let voices = [];
if ("speechSynthesis" in window) {
  const load = () => (voices = window.speechSynthesis.getVoices());
  load();
  window.speechSynthesis.onvoiceschanged = load;
}

function speak(text, accent = "en-US") {
  if (!("speechSynthesis" in window) || !text) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = accent;
  u.rate = 0.86;
  u.pitch = 1.08;
  const match = voices.find((v) => v.lang === accent) || voices.find((v) => v.lang.startsWith(accent.slice(0, 2)));
  if (match) u.voice = match;
  window.speechSynthesis.speak(u);
}

function listenOnce(accent = "en-US") {
  return new Promise((resolve) => {
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) return resolve({ unsupported: true });
    const rec = new Rec();
    rec.lang = accent;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    let done = false;
    const finish = (value) => {
      if (done) return;
      done = true;
      resolve(value);
    };
    rec.onresult = (e) => finish({ text: e.results[0][0].transcript });
    rec.onerror = () => finish({ error: true });
    rec.onend = () => finish({ empty: true });
    try {
      rec.start();
    } catch (_) {
      finish({ error: true });
    }
    setTimeout(() => finish({ empty: true }), 8000);
  });
}

/* ------------------------------------------------------------------ 小组件 */
function tabbar(active) {
  const tabs = [
    ["today", "☀️", "今日"],
    ["garden", "🌳", "花园"],
    ["chat", "💬", "导师"],
    ["parent", "🏠", "家长"],
  ];
  return `<nav class="tabbar">${tabs
    .map(
      ([id, icon, label]) =>
        `<button class="tab ${active === id ? "active" : ""}" data-tab="${id}"><span class="i">${icon}</span>${label}</button>`
    )
    .join("")}</nav>`;
}

function ring(percent, big, small) {
  return `<div class="ring" style="--p:${Math.min(100, Math.round(percent))}"><span>${big}<small>${small}</small></span></div>`;
}

function toast(msg) {
  const el = document.createElement("div");
  el.textContent = msg;
  el.style.cssText =
    "position:fixed;left:50%;bottom:120px;transform:translateX(-50%);background:#22302a;color:#fff;padding:12px 18px;border-radius:14px;font-size:13px;z-index:120;max-width:80%;text-align:center;box-shadow:0 10px 30px rgba(0,0,0,.2)";
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 2600);
}

function celebrate() {
  const colors = ["#3e9b5f", "#f5b93e", "#ef7a5c", "#5aa9e6", "#9186d8"];
  const layer = document.createElement("div");
  layer.className = "celebrate";
  for (let i = 0; i < 26; i++) {
    const bit = document.createElement("i");
    bit.style.left = `${Math.random() * 100}%`;
    bit.style.top = `${-10 + Math.random() * 20}%`;
    bit.style.background = colors[i % colors.length];
    bit.style.animationDelay = `${Math.random() * 0.3}s`;
    layer.appendChild(bit);
  }
  document.body.appendChild(layer);
  setTimeout(() => layer.remove(), 1600);
}

/* ------------------------------------------------------------------ 引导 */
function renderOnboard(mode = "new") {
  app.innerHTML = `
    <div class="onboard">
      <div class="brand">StarSprout · 星芽英语</div>
      <h1 class="brand-title">每天 1 分钟，<br/>让英语长成一棵树。</h1>
      <p class="brand-sub">为 3-12 岁设计：AI 导师陪说、间隔复习记牢、成长花园看得见。<br/>不排名、不催命，只和昨天的自己比。</p>

      ${
        mode === "new"
          ? `<div class="card">
              <div class="field"><label>孩子的小名</label><input class="input" id="childName" maxlength="12" placeholder="例如：Lily / 豆豆" /></div>
              <div class="field"><label>年龄（决定内容与节奏）</label>
                <div class="age-grid" id="ageGrid">${[3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
                  .map((a) => `<button data-age="${a}" class="${a === 6 ? "on" : ""}">${a}</button>`)
                  .join("")}</div>
              </div>
              <div class="field"><label>家长 PIN（4 位，用于家长区与找回）</label><input class="input" id="pin" inputmode="numeric" maxlength="6" placeholder="例如 1234" /></div>
              <label class="consent" for="consent">
                <input type="checkbox" id="consent" />
                <span>我是孩子的监护人，已阅读并同意 <a href="#/privacy" class="link">《隐私说明》</a>：只保存小名、年龄与学习记录。</span>
              </label>
              <button class="btn block" id="createBtn">开始第一节课</button>
              <p class="tiny muted" style="margin:12px 0 0">不收集真实姓名、学校、照片；家长可随时导出或删除全部数据。</p>
            </div>
            <div class="divider">已有家庭</div>
            <button class="btn ghost block" id="toLogin">用家庭码登录</button>`
          : `<div class="card">
              <div class="field"><label>家庭码</label><input class="input" id="code" placeholder="6 位家庭码" style="text-transform:uppercase" /></div>
              <div class="field"><label>家长 PIN</label><input class="input" id="pin" inputmode="numeric" maxlength="6" placeholder="4 位 PIN" /></div>
              <button class="btn block" id="loginBtn">进入</button>
            </div>
            <div class="divider">第一次使用</div>
            <button class="btn ghost block" id="toNew">创建一个家庭</button>`
      }
    </div>`;

  if (mode === "new") {
    let age = 6;
    $("#ageGrid").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-age]");
      if (!b) return;
      age = Number(b.dataset.age);
      $("#ageGrid").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    });
    $("#toLogin").onclick = () => renderOnboard("login");
    $("#createBtn").onclick = async () => {
      const name = $("#childName").value.trim();
      const pin = $("#pin").value.trim();
      if (!name) return toast("先给孩子起个小名吧");
      if (pin.length < 4) return toast("PIN 至少 4 位");
      if (!$("#consent").checked) return toast("请先勾选监护人同意");
      try {
        const fam = await api("/auth/family", { method: "POST", body: { pin } });
        store.familyCode = fam.family_code;
        store.parentToken = fam.token;
        const created = await api("/children", {
          method: "POST",
          body: { name, age, daily_goal: age <= 5 ? 8 : age <= 8 ? 12 : 18, consent: true },
          token: fam.token,
        });
        const picked = await api(`/children/${created.child.id}/select`, { method: "POST", token: fam.token });
        store.token = picked.token;
        store.role = "child";
        store.child = picked.child;
        saveStore();
        celebrate();
        location.hash = "#/today";
      } catch (err) {
        const hint = err.status === 401 ? "（登录令牌没能送到服务器，请刷新页面再试）" : "";
        toast(err.message + hint);
      }
    };
  } else {
    $("#toNew").onclick = () => renderOnboard("new");
    $("#loginBtn").onclick = async () => {
      const code = $("#code").value.trim().toUpperCase();
      const pin = $("#pin").value.trim();
      try {
        const fam = await api("/auth/login", { method: "POST", body: { code, pin } });
        store.familyCode = fam.code;
        store.parentToken = fam.token;
        const kids = fam.children || [];
        if (!kids.length) {
          store.role = "parent";
          saveStore();
          location.hash = "#/parent";
          return;
        }
        const enter = async (childId) => {
          const picked = await api(`/children/${childId}/select`, { method: "POST", token: fam.token });
          store.token = picked.token;
          store.role = "child";
          store.child = picked.child;
          saveStore();
          location.hash = "#/today";
        };
        if (kids.length > 1) {
          // 兄弟姐妹共用一台平板：必须由孩子自己选，而不是默认第一个
          app.innerHTML = `<div class="onboard">
            <div class="brand">StarSprout · 星芽英语</div>
            <h1 class="brand-title">今天是谁在学？</h1>
            <div class="card">
              ${kids
                .map(
                  (k) => `<button class="btn ghost block" data-pick="${esc(k.id)}" style="margin-bottom:10px">
                    ${esc(k.name)} · ${k.age} 岁</button>`
                )
                .join("")}
            </div>
            <button class="btn ghost block" id="toParentArea">家长区</button>
          </div>`;
          app.querySelectorAll("[data-pick]").forEach((b) => {
            b.onclick = () => enter(b.dataset.pick).catch((err) => toast(err.message));
          });
          $("#toParentArea").onclick = () => {
            store.role = "parent";
            saveStore();
            location.hash = "#/parent";
          };
          return;
        }
        const picked = await api(`/children/${kids[0].id}/select`, { method: "POST", token: fam.token });
        store.token = picked.token;
        store.role = "child";
        store.child = picked.child;
        saveStore();
        location.hash = "#/today";
      } catch (err) {
        toast(err.message);
      }
    };
  }
}

/* ------------------------------------------------------------------ 今日 */
async function renderToday() {
  if (!store.token) return renderOnboard();
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在准备今天的课…</p></div></div>`;
  let me;
  try {
    me = await api("/me");
    store.me = me;
  } catch (err) {
    if (!store.token) return renderOnboard();
    app.innerHTML = `<div class="page"><div class="card"><p>${esc(err.message)}</p><button class="btn block" onclick="location.reload()">重试</button></div></div>`;
    return;
  }
  const card = await api("/tutor/daily-card").catch(() => null);
  const readers = await api("/reader").catch(() => null);
  const nextReader = readers?.readers?.find((r) => !r.done) || readers?.readers?.[0] || null;
  const h = new Date().getHours();
  const greet = h < 11 ? "早上好" : h < 18 ? "下午好" : "晚上好";
  const p = me.progress;
  const habit = me.habit;
  const goalPct = Math.min(100, (habit.today_minutes / habit.goal_minutes) * 100);

  app.innerHTML = `
    <div class="page">
      <div class="topbar">
        <div class="hello">${greet}，${esc(me.child.name)} 的妈妈/爸爸<b>今天也一起长大 🌱</b></div>
        <div class="avatar">${me.child.avatar === "sprout" ? "🌱" : "⭐"}</div>
      </div>

      <section class="hero">
        <div class="streak-chip">🔥 连续 ${habit.streak} 天 · 最长 ${habit.best} 天</div>
        <h1>${habit.goal_done ? "今天的小目标，完成啦" : "今天只需要 1 分钟"}</h1>
        <p>${esc(habit.message)}</p>
        <div class="hero-actions">
          <button class="btn" id="startLesson">开始今天的课 →</button>
          ${me.review_due > 0 ? `<button class="btn ghost" id="startReview">复习 ${me.review_due}</button>` : ""}
        </div>
      </section>

      <div class="card" style="margin-top:14px">
        <div class="goal-ring">
          ${ring(goalPct, Math.round(habit.today_minutes), `/ ${habit.goal_minutes} 分`)}
          <div style="flex:1">
            <div class="between"><b style="font-size:15px">今日目标</b><span class="pill ${habit.goal_done ? "leaf" : "sun"}">${habit.goal_done ? "已达标" : "进行中"}</span></div>
            <p class="tiny muted" style="margin:6px 0 0">地板值 ${habit.goal_minutes} 分钟，做完一节就算达标；多学的部分是礼物，不是任务。</p>
            <div class="row" style="margin-top:10px;flex-wrap:wrap;gap:8px">
              <span class="pill">答对 ${me.today.correct}/${me.today.answered}</span>
              <span class="pill sky">开口 ${me.today.speaking}</span>
              <span class="pill sun">⚡ ${p.xp} XP</span>
              ${me.quota?.chat ? `<span class="pill sky">导师还剩 ${me.quota.chat.left} 轮</span>` : ""}
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <h3 class="card-title">今天的小任务 <small>完成 2 个就很好</small></h3>
        ${me.quests.daily
          .map(
            (q) => `<div class="quest ${q.done ? "done" : ""}">
              <div class="quest-emoji">${q.emoji}</div>
              <div class="quest-body">
                <b>${esc(q.title)}</b>
                <span>${q.progress}/${q.target} · ${esc(q.title_en)}</span>
                <div class="quest-progress"><i style="width:${(q.progress / q.target) * 100}%"></i></div>
              </div>
              <div class="${q.done ? "check" : "muted tiny"}">${q.done ? "✓" : "→"}</div>
            </div>`
          )
          .join("")}
      </div>

      ${nextReader ? `<div class="card">
        <h3 class="card-title">读一读 <small>${readers.done}/${readers.readers.length} 篇</small></h3>
        <div class="row" style="align-items:center;gap:12px">
          <div class="quest-emoji" style="background:var(--cream-2)">📖</div>
          <div style="flex:1">
            <b style="font-size:15px">${esc(nextReader.title)}</b>
            <div class="tiny muted">${esc(nextReader.title_zh)} · ${nextReader.word_count} 词 · 约 ${nextReader.minutes} 分钟</div>
          </div>
          <button class="btn soft small" id="openReader">${nextReader.done ? "重读" : "开始"}</button>
        </div>
        <p class="tiny muted" style="margin:10px 0 0">读完要回答一个问题——理解比读完更重要。</p>
      </div>` : ""}

      <div class="card">
        <h3 class="card-title">睡前故事 <small>用学过的词讲新故事</small></h3>
        <div class="row" style="align-items:center;gap:12px">
          <div class="quest-emoji" style="background:#f1ecff">🌙</div>
          <div style="flex:1">
            <b style="font-size:15px">让小芽讲一个</b>
            <div class="tiny muted">冒险 / 小动物 / 太空 / 睡前 · 读给耳朵听</div>
          </div>
          <button class="btn soft small" id="openStory">听故事</button>
        </div>
        <p class="tiny muted" style="margin:10px 0 0">故事里的词都在你学过的范围里——听懂比查词重要。</p>
      </div>

      ${card ? `<div class="card">
        <h3 class="card-title">给家长的一句话 <small>10 秒就能用</small></h3>
        <div class="row" style="align-items:flex-start">
          <div class="quest-emoji" style="background:var(--sky-soft)">${card.emoji}</div>
          <div style="flex:1">
            <div style="font-family:var(--en);font-size:19px;font-weight:800">${esc(card.text)}</div>
            <div class="tiny muted" style="margin-top:2px">${esc(card.zh)}</div>
            <button class="btn soft small" style="margin-top:10px" id="playCard">🔊 听一遍</button>
          </div>
        </div>
        <p class="tiny muted" style="margin:12px 0 0">${esc(card.parent_prompt)}</p>
      </div>` : ""}

      <div class="card" style="display:flex;align-items:center;gap:14px">
        <div style="font-size:38px">${p.garden.emoji}</div>
        <div style="flex:1">
          <b style="font-size:14px">${esc(p.garden.label)} · ${p.garden.points} 点成长值</b>
          <div class="progress-line" style="margin-top:8px"><i style="width:${Math.round(p.garden.progress * 100)}%"></i></div>
          <p class="tiny muted" style="margin:6px 0 0">再学一点就能进入下一阶段。花园不会枯萎——断一天也不会失去什么。</p>
        </div>
      </div>
    </div>
    ${tabbar("today")}`;

  $("#startLesson").onclick = () => startLesson("lesson");
  if ($("#startReview")) $("#startReview").onclick = () => startLesson("review");
  if ($("#openReader")) $("#openReader").onclick = () => (location.hash = "#/reader");
  if ($("#openStory")) $("#openStory").onclick = () => (location.hash = "#/story");
  if ($("#playCard")) $("#playCard").onclick = () => speak(card.text, me.child.level.accent);
  bindTabs();
}

/* ------------------------------------------------------------------ 上课 */
async function startLesson(kind) {
  store.lesson = null;          // 避免上一次的会话状态串到今天
  store.answering = false;
  app.innerHTML = `<div class="lesson-wrap"><div class="card" style="margin-top:40px;text-align:center"><div style="font-size:44px">🌱</div><p class="muted">正在为你组课…</p></div></div>`;
  try {
    const session = await api("/lesson/start", { method: "POST", body: { kind } });
    if (session.review_fallback) toast("今天没有到期的复习，先上一节新课");
    store.lesson = {
      ...session,
      idx: 0,
      results: [],
      startedAt: Date.now(),
      itemStart: Date.now(),
    };
    // 用 replaceState 而不是改 hash：避免再触发一次路由把音频播两遍
    if (location.hash !== "#/lesson") history.replaceState(null, "", "#/lesson");
    renderStep();
  } catch (err) {
    toast(err.message);
    location.hash = "#/today";
  }
}

function lessonTotal(lesson) {
  return lesson.steps?.length ? lesson.steps.length : lesson.items.length;
}

function modeFor(item, age) {
  if (item.type === "phonics") return "speak";
  if (item.type === "sentence" || item.type === "dialogue") return age <= 5 ? "choice" : age <= 8 ? "speak" : "type";
  return "choice";
}

/** 统一「步骤」视图：复习课用服务端的 steps，常规课把 item 包成同样的形状。 */
function currentStep(lesson) {
  if (lesson.steps?.length) return lesson.steps[lesson.idx] || null;
  const item = lesson.items[lesson.idx];
  if (!item) return null;
  const age = store.me?.child.age ?? 6;
  const mode = modeFor(item, age);
  return {
    step_id: null,
    item_id: item.id,
    stage: "practice",
    stage_title: null,
    instruction:
      mode === "speak" ? "听一听，然后大声跟读" : mode === "type" ? "听一听，把它拼出来" : "听一听，选出你听到的",
    mode,
    emoji: item.emoji,
    text: item.text,
    answer: item.answer,
    zh: item.zh,
    options: item.options || [],
  };
}

function progressDots(lesson) {
  const total = lessonTotal(lesson);
  return Array.from({ length: total })
    .map((_, i) => `<i class="${i < lesson.idx ? "ok" : i === lesson.idx ? "on" : ""}"></i>`)
    .join("");
}

function renderStep() {
  const lesson = store.lesson;
  const step = currentStep(lesson);
  if (!step) return finishLesson();

  const total = lessonTotal(lesson);
  const accent = store.me?.child.level.accent || "en-US";
  const isReview = lesson.kind === "review";
  const showsAnswer = step.mode !== "choice" && step.stage !== "recall" && step.stage !== "produce";

  app.innerHTML = `
    <div class="lesson-wrap">
      <div class="lesson-head">
        <button class="icon-btn" id="quitLesson" aria-label="退出本节">←</button>
        <div class="dots">${progressDots(lesson)}</div>
        <span class="pill">${isReview ? "复习" : "新课"} ${lesson.idx + 1}/${total}</span>
      </div>

      ${step.stage_title ? `<div class="stage-chip"><b>${esc(step.stage_title)}</b><span>${esc(step.stage_why || "")}</span></div>` : ""}

      <div class="qcard">
        <div class="q-emoji">${step.emoji || "⭐"}</div>
        ${
          showsAnswer
            ? `<div class="q-en">${esc(step.text && step.text.includes("→") ? step.text : step.answer || step.text)}</div>`
            : step.stage === "recall"
            ? `<div class="q-en" style="font-size:21px">${esc(step.prompt || "想一想，它用英语怎么说？")}</div>`
            : step.stage === "produce"
            ? `<div class="q-en" style="font-size:21px">${esc(step.prompt || "用这个词说一句话")}</div>
               <button class="btn ghost small" id="peekScaffold" style="margin-top:12px">看一个例句</button>
               <p class="tiny muted" id="scaffoldText" hidden>${esc(step.scaffold || "")}</p>`
            : `<div style="height:4px"></div>`
        }
        ${step.instruction ? `<p class="q-hint" style="margin-top:10px">${esc(step.instruction)}</p>` : ""}
        <button class="speak-btn" id="playItem" aria-label="播放读音">🔊</button>
      </div>

      ${
        step.mode === "choice"
          ? `<div class="options" id="options">
              ${shuffle([...(step.options || [])])
                .map((opt, i) => {
                  const label = opt.includes("→") ? opt.split("→").pop().trim() : opt;
                  return `<button class="option" data-opt="${esc(opt)}"><span class="key">${i + 1}</span>${esc(label)}</button>`;
                })
                .join("")}
            </div>`
          : step.mode === "type"
          ? `<div class="typing">
              <input class="input" id="typed" placeholder="${step.stage === "recall" ? "把它写出来…" : "Type the sentence…"}" autocomplete="off" autocapitalize="off" />
              <button class="btn block" id="submitType">提交</button>
            </div>`
          : `<div style="text-align:center;margin-top:16px">
              <button class="speak-btn mic" id="micBtn" aria-label="录音跟读" style="margin:0 auto;width:84px;height:84px;font-size:32px">🎤</button>
              <p class="tiny muted" style="margin:10px 0 0" id="micHint">${store.pronounce?.phoneme_level ? "点一下，读出来（音素级评测）" : "点一下，读出来"}</p>
              <button class="btn ghost small" style="margin-top:12px" id="typeInstead">改用键盘输入</button>
            </div>`
      }

      <div class="feedback-bar" id="feedbackBar" role="status" aria-live="polite"></div>
    </div>`;

  // 播放的永远是「目标英语」，不是选项：选项是打乱过的
  const target = step.text && step.text.includes("→") ? step.text.split("→")[0].trim() : step.text || step.answer;
  const say = target || step.answer;
  $("#playItem").onclick = () => speak(say, accent);
  setTimeout(() => speak(say, accent), 240);
  $("#quitLesson").onclick = () => {
    if (!confirm("先休息一下？这一节会重新开始，今天已经答对的题都算数。")) return;
    store.lesson = null;
    location.hash = "#/today";
  };
  if ($("#peekScaffold")) {
    $("#peekScaffold").onclick = () => {
      $("#scaffoldText").hidden = false;
      $("#peekScaffold").disabled = true;
    };
  }

  if (step.mode === "choice") {
    $("#options").addEventListener("click", (e) => {
      const btn = e.target.closest(".option");
      if (!btn) return;
      $("#options").querySelectorAll(".option").forEach((b) => (b.disabled = true));
      answerStep(step, btn.dataset.opt, "choice");
    });
  } else if (step.mode === "type") {
    $("#submitType").onclick = () => {
      const val = $("#typed").value.trim();
      if (!val) return toast("先写下你的答案");
      $("#submitType").disabled = true;
      answerStep(step, val, "type");
    };
    $("#typed").addEventListener("keydown", (e) => e.key === "Enter" && $("#submitType").click());
    setTimeout(() => $("#typed")?.focus(), 200);
  } else {
    $("#micBtn").onclick = () => captureSpeech(step, accent);
    $("#typeInstead").onclick = () => renderSpeakFallback(step);
  }
}

/** 语音作答：音素级可用则录音转 WAV 上传，否则用浏览器识别/键盘兜底。 */
async function captureSpeech(step, accent) {
  const hint = $("#micHint");
  if (store.pronounce?.phoneme_level) {
    try {
      hint.textContent = "正在录音…请读出来（约 3 秒）";
      const { wav, seconds } = await recordWav(3000);
      if (seconds < 0.4) throw new Error("太短了");
      hint.textContent = "正在评测…";
      const base64 = toBase64(wav);
      const res = await api("/tutor/pronounce-audio", {
        method: "POST",
        body: { target: step.answer || step.text, audio_base64: base64, mime: "audio/wav" },
      });
      hint.textContent = `我听到：${res.transcript || "（未识别）"}`;
      return answerStep(step, res.transcript || "", "speak", { pronounce: res });
    } catch (err) {
      if (err && err.status === 503) {
        store.pronounce = { phoneme_level: false };
      }
      hint.textContent = "录音评测不可用，改用语音识别";
    }
  }

  hint.textContent = "正在听…请读出这句话";
  const res = await listenOnce(accent);
  if (res.unsupported) return renderSpeakFallback(step);
  if (res.error || res.empty) {
    hint.textContent = "没有听到声音，可以用键盘输入";
    return renderSpeakFallback(step);
  }
  hint.textContent = `我听到：${res.text}`;
  answerStep(step, res.text, "speak");
}

function renderSpeakFallback(step) {
  const bar = $("#feedbackBar");
  bar.innerHTML = `<div class="typing" style="margin-top:0">
      <input class="input" id="spoken" placeholder="把你读的内容打出来" />
      <button class="btn block" id="submitSpeak">检查发音</button>
    </div>`;
  $("#spoken").focus();
  $("#submitSpeak").onclick = () => {
    const v = $("#spoken").value.trim();
    if (!v) return toast("先写下你读的内容");
    $("#submitSpeak").disabled = true;
    answerStep(step, v, "speak");
  };
}

async function answerStep(step, response, mode, extras = {}) {
  if (store.answering) return;
  store.answering = true;
  const lesson = store.lesson;
  const latency = Date.now() - lesson.itemStart;
  const clientEventId = uid();
  const body = {
    item_id: step.item_id,
    response,
    mode,
    latency_ms: latency,
    client_event_id: clientEventId,
  };
  if (step.step_id) body.step_id = step.step_id;

  try {
    const fb = await api(`/lesson/${lesson.session_id}/answer`, { method: "POST", body });
    if (extras.pronounce) fb.pronounce = extras.pronounce;
    lesson.results.push(fb);
    renderFeedback(step, fb, response);
  } catch (err) {
    if (err.offline) {
      // 离线：先落本地队列，联网后带幂等键重放
      queueAdd({
        type: "answer",
        session_id: lesson.session_id,
        body,
        client_event_id: clientEventId,
      });
      renderQueued(step);
      return;
    }
    store.answering = false;
    toast(err.message);
  }
}

function renderFeedback(step, fb, response) {
  const bar = $("#feedbackBar");
  const isLast = store.lesson.idx + 1 >= lessonTotal(store.lesson);
  const phonemeTips = (fb.pronounce?.tips || fb.tips || []).slice(0, 2);
  const weakPhonemes = (fb.pronounce?.phonemes || [])
    .filter((p) => p.score < 70)
    .slice(0, 3)
    .map((p) => `${p.phoneme} ${p.score}`)
    .join(" · ");

  if (step.mode === "choice" && $("#options")) {
    $("#options").querySelectorAll(".option").forEach((b) => {
      if (b.dataset.opt === fb.expected) b.classList.add("ok");
      if (b.dataset.opt === response && !fb.correct) b.classList.add("bad");
    });
  }
  if (fb.correct) celebrate();

  bar.innerHTML = `
    <div class="feedback ${fb.correct ? "good" : "try"}">
      <h4>${fb.correct ? "对了！" : "接近了，我们一起看"} <span style="font-weight:600;font-size:13px;color:var(--muted)">+${fb.xp} XP</span></h4>
      ${fb.correct ? "" : `<p>正确说法：<span class="word">${esc(fb.expected)}</span> · ${esc(fb.zh || "")}</p>`}
      ${fb.score !== undefined ? `<p>发音 ${fb.score} 分 · ${esc(fb.message || "")}</p>` : ""}
      ${weakPhonemes ? `<p>需要加强的音：${esc(weakPhonemes)}</p>` : ""}
      ${phonemeTips.length ? `<p style="margin-top:6px">${esc(phonemeTips[0])}</p>` : ""}
      ${fb.example ? `<p style="margin-top:6px">例句：<span class="word">${esc(fb.example)}</span></p>` : ""}
      ${fb.stage === "produce" && !fb.correct ? `<p class="tiny muted">说错句子没关系，先照着例句说一遍。</p>` : ""}
      <p style="margin-top:6px;color:var(--muted)">${esc(fb.growth_tip || "")}</p>
      ${fb.new_badges?.length ? `<p style="margin-top:8px">🏅 解锁徽章：${fb.new_badges.map((b) => esc(b.emoji + " " + b.name_zh)).join("、")}</p>` : ""}
    </div>
    <div class="row" style="margin-top:10px;gap:10px">
      <button class="btn ghost small" id="replay">🔊 再听一遍</button>
      <button class="btn small" style="flex:1" id="nextItem">${isLast ? "完成本节" : "下一个"}</button>
    </div>`;

  bar.querySelector("#replay").onclick = () => speak(fb.expected, store.me?.child.level.accent);
  bar.querySelector("#nextItem").onclick = goNext;
  if (fb.correct && step.mode !== "speak") speak(fb.expected, store.me?.child.level.accent);
}

function renderQueued(step) {
  const bar = $("#feedbackBar");
  const isLast = store.lesson.idx + 1 >= lessonTotal(store.lesson);
  bar.innerHTML = `
    <div class="feedback try">
      <h4>已保存在本地</h4>
      <p>现在没有网络。这一题会在联网后自动同步，并计入今天的学习记录。</p>
    </div>
    <div class="row" style="margin-top:10px;gap:10px">
      <button class="btn ghost small" id="replay2">🔊 再听一遍</button>
      <button class="btn small" style="flex:1" id="nextOffline">${isLast ? "完成本节" : "继续"}</button>
    </div>`;
  bar.querySelector("#replay2").onclick = () => speak(step.answer || step.text, store.me?.child.level.accent);
  bar.querySelector("#nextOffline").onclick = goNext;
  updateOnline();
}

function goNext() {
  store.answering = false;
  store.lesson.idx += 1;
  store.lesson.itemStart = Date.now();
  if (store.lesson.idx >= lessonTotal(store.lesson)) finishLesson();
  else renderStep();
}

async function finishLesson() {
  const lesson = store.lesson;
  if (!lesson) return (location.hash = "#/today");
  const minutes = Math.max(1, Math.round(((Date.now() - lesson.startedAt) / 60000) * 10) / 10);
  const answered = lesson.results.length;
  const correct = lesson.results.filter((r) => r.correct).length;

  app.innerHTML = `<div class="lesson-wrap"><div class="card" style="margin-top:60px;text-align:center"><div style="font-size:44px">🌟</div><p class="muted">正在生成本节小结…</p></div></div>`;
  let done;
  try {
    done = await api(`/lesson/${lesson.session_id}/complete`, { method: "POST", body: { minutes } });
  } catch (err) {
    if (err.offline) {
      queueAdd({ type: "complete", session_id: lesson.session_id, minutes, client_event_id: uid() });
      return renderOfflineSummary(answered, correct);
    }
    toast(err.message);
    location.hash = "#/today";
    return;
  }

  store.lesson = null;
  store.answering = false;
  celebrate();
  speak("Great job! You learned something new today.", store.me?.child.level.accent);
  app.innerHTML = `
    <div class="page">
      <div class="summary-hero">
        <div class="big">${done.goal_done ? "🎉" : "🌱"}</div>
        <h2>${done.goal_done ? "今天的目标达成了" : "这一节完成了"}</h2>
        <p>${esc(done.streak_message)}</p>
      </div>

      <div class="card">
        <div class="grid-3">
          <div class="metric"><b>${done.correct}/${done.answered}</b><small>答对</small></div>
          <div class="metric"><b>+${done.xp_earned}</b><small>XP</small></div>
          <div class="metric"><b>${done.streak}🔥</b><small>连续天</small></div>
        </div>
        <div class="row" style="margin-top:14px;gap:12px">
          <div style="font-size:34px">${done.garden.emoji}</div>
          <div style="flex:1">
            <b style="font-size:14px">花园成长到「${esc(done.garden.label)}」</b>
            <div class="progress-line" style="margin-top:8px"><i style="width:${Math.round(done.garden.progress * 100)}%"></i></div>
          </div>
        </div>
      </div>

      <div class="card">
        <h3 class="card-title">今天我发现… <small>30 秒复盘</small></h3>
        <p style="font-size:15px;line-height:1.7;margin:0 0 6px">${esc(done.reflect_prompt.q)}</p>
        <p class="tiny muted" style="margin:0">${esc(done.reflect_prompt.en)}</p>
      </div>

      ${done.new_badges?.length ? `<div class="card"><h3 class="card-title">新徽章</h3><div class="badges">${done.new_badges
        .map((b) => `<div class="badge earned"><div class="e">${b.emoji}</div><small>${esc(b.name_zh)}</small></div>`)
        .join("")}</div></div>` : ""}

      <div class="row" style="margin-top:16px;gap:10px">
        <button class="btn ghost" style="flex:1" id="backToday">回今日</button>
        <button class="btn" style="flex:1.4" id="another">再来一节</button>
      </div>
    </div>
    ${tabbar("today")}`;
  $("#backToday").onclick = () => (location.hash = "#/today");
  $("#another").onclick = () => startLesson("lesson");
  bindTabs();
}

function renderOfflineSummary(answered, correct) {
  store.lesson = null;
  store.answering = false;
  app.innerHTML = `
    <div class="page">
      <div class="summary-hero">
        <div class="big">📴</div>
        <h2>这一节存在本地了</h2>
        <p>联网后会自动补算 XP 与连续天数。</p>
      </div>
      <div class="card">
        <div class="grid-3">
          <div class="metric"><b>${answered}</b><small>完成题数</small></div>
          <div class="metric"><b>${correct}</b><small>答对</small></div>
          <div class="metric"><b>1</b><small>节</small></div>
        </div>
        <p class="tiny muted" style="margin:12px 0 0">我们不假装知道结果：等同步完成后，今日页会显示真实数据。</p>
      </div>
      <button class="btn block" style="margin-top:16px" id="backToday2">回今日</button>
    </div>
    ${tabbar("today")}`;
  $("#backToday2").onclick = () => (location.hash = "#/today");
  bindTabs();
}

/* ------------------------------------------------------------------ 离线队列 */
const QUEUE_KEY = "starsproud.queue.v1";

/* 离线读物缓存：读过的内容留在本机，地铁里也能重读（不含账号与评分） */
const CACHE_KEY = "starssprout.reader-cache";
function cacheGet(key) {
  try {
    return JSON.parse(localStorage.getItem(CACHE_KEY) || "{}")[key] || null;
  } catch (_) {
    return null;
  }
}
function cachePut(key, value) {
  try {
    const all = JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
    all[key] = value;
    localStorage.setItem(CACHE_KEY, JSON.stringify(all));
  } catch (_) {
    /* 无痕模式：缓存失败不影响在线使用 */
  }
}

function qRead() {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]");
  } catch (_) {
    return [];
  }
}
function qWrite(list) {
  localStorage.setItem(QUEUE_KEY, JSON.stringify(list.slice(-200)));
}
function uid() {
  try {
    if (window.crypto?.randomUUID) return window.crypto.randomUUID();
  } catch (_) {}
  return `evt-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
function queueAdd(evt) {
  const q = qRead();
  q.push({ ...evt, ts: Date.now() });
  qWrite(q);
  updateOnline();
}
async function flushQueue() {
  if (!navigator.onLine) return;
  const q = qRead();
  if (!q.length) return;
  const rest = [];
  for (const evt of q) {
    try {
      const path = evt.type === "complete" ? `/lesson/${evt.session_id}/complete` : `/lesson/${evt.session_id}/answer`;
      await api(path, { method: "POST", body: evt.body || { minutes: evt.minutes } });
    } catch (err) {
      const permanent = [400, 404, 409, 413, 415, 422].includes(err.status);
      if (err.offline || !permanent) {
        // 网络错误 / 5xx / 429：保留重试，但最多试 5 轮，避免永久卡住
        evt.attempts = (evt.attempts || 0) + 1;
        if (err.offline || evt.attempts < 5) rest.push(evt);
        continue;
      }
      // 4xx（重复、已结束、已失效）：丢弃，避免死循环重放
    }
  }
  qWrite(rest);
  updateOnline();
  if (!rest.length) toast("离线记录已同步");
}
function pendingCount() {
  return qRead().length;
}

/* ------------------------------------------------------------------ 录音与编码（音素级评测用 WAV） */
async function recordWav(maxMs = 3000) {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("no mic");
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const ctx = new Ctx({ sampleRate: 16000 });
  const source = ctx.createMediaStreamSource(stream);
  const proc = ctx.createScriptProcessor(4096, 1, 1);
  const chunks = [];
  proc.onaudioprocess = (e) => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  source.connect(proc);
  proc.connect(ctx.destination);
  await new Promise((r) => setTimeout(r, maxMs));
  proc.disconnect();
  source.disconnect();
  stream.getTracks().forEach((t) => t.stop());
  const rate = ctx.sampleRate;
  await ctx.close();

  const length = chunks.reduce((n, c) => n + c.length, 0);
  const samples = new Float32Array(length);
  let offset = 0;
  for (const c of chunks) {
    samples.set(c, offset);
    offset += c.length;
  }
  return { wav: encodeWav(samples, rate), seconds: length / rate };
}

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (offset, text) => {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Uint8Array(buffer);
}

function toBase64(bytes) {
  let binary = "";
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  }
  return btoa(binary);
}

async function checkPronounceStatus() {
  try {
    store.pronounce = await api("/tutor/pronounce/status");
  } catch (_) {
    store.pronounce = { phoneme_level: false };
  }
}

/* ------------------------------------------------------------------ 解码读物 */
async function renderReaderList() {
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在打开读物…</p></div></div>`;
  let data;
  let offline = false;
  try {
    data = await api("/reader");
    cachePut("list", data);
  } catch (err) {
    data = cacheGet("list");
    if (!data) {
      toast(err.message);
      location.hash = "#/today";
      return;
    }
    offline = true;
  }
  if (!data.readers.length) {
    app.innerHTML = `<div class="page"><div class="card"><p>这个级别还没有读物，先去上课吧。</p>
      <button class="btn block" id="backToday">回今日</button></div></div>${tabbar("today")}`;
    $("#backToday").onclick = () => (location.hash = "#/today");
    return bindTabs();
  }

  app.innerHTML = `
    <div class="page">
      <div class="topbar">
        <div class="hello">读一读<b>已读 ${data.done}/${data.readers.length} 篇 · CEFR ${esc(data.cefr)}</b></div>
        <div class="avatar">📖</div>
      </div>
      ${offline ? '<p class="tiny muted" style="margin:-6px 0 10px">离线中：显示上次打开的读物，答题会在联网后同步。</p>' : ""}
      <div class="readers">
        ${data.readers
          .map(
            (r) => `<button class="reader-row" data-unit="${esc(r.unit_id)}">
              <span class="reader-emoji">${r.done ? (r.correct ? "✅" : "🔁") : "📖"}</span>
              <span class="reader-meta"><b>${esc(r.title)}</b><small>${esc(r.title_zh)} · ${r.word_count} 词 · 约 ${r.minutes} 分钟</small></span>
              <span class="pill ${r.done && r.correct ? "leaf" : ""}">${r.done ? (r.correct ? "读懂了" : "再读一遍") : "开始"}</span>
            </button>`
          )
          .join("")}
      </div>
      ${tabbar("today")}
    </div>`;
  app.querySelectorAll(".reader-row").forEach((btn) => {
    btn.onclick = () => (location.hash = `#/reader/${btn.dataset.unit}`);
  });
  bindTabs();
}

async function renderReader(unitId) {
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在翻开这一页…</p></div></div>`;
  let r;
  let offline = false;
  try {
    r = await api(`/reader/${encodeURIComponent(unitId)}`);
    cachePut(unitId, r);
  } catch (err) {
    r = cacheGet(unitId);
    if (!r) {
      toast(err.message);
      location.hash = "#/reader";
      return;
    }
    offline = true;
  }
  const accent = store.me?.child.level.accent || "en-US";

  app.innerHTML = `
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" id="backReader" aria-label="返回读物列表">←</button>
        <div class="hello">${esc(r.title)}<b>${esc(r.title_zh)} · ${r.word_count} 词</b></div>
        <button class="icon-btn" id="playAll" aria-label="朗读全文">🔊</button>
      </div>

      ${offline ? '<p class="tiny muted" style="margin:0 0 8px">离线阅读模式：可以朗读和点词，答题需要联网。</p>' : ""}
      <article class="card passage">${esc(r.text)}</article>

      <div class="card">
        <h3 class="card-title">生词 <small>点一下听读音</small></h3>
        <div class="gloss">
          ${r.glossary
            .map((g) => `<button class="gloss-chip" data-word="${esc(g.word)}"><b>${esc(g.word)}</b><span>${esc(g.zh)}</span></button>`)
            .join("")}
        </div>
      </div>

      ${
        r.question
          ? `<div class="card">
              <h3 class="card-title">理解题</h3>
              <p class="q-readable">${esc(r.question.prompt)}</p>
              <p class="tiny muted" style="margin:-4px 0 10px">${esc(r.question.prompt_zh || "")}</p>
              <div class="options" id="readerOptions">
                ${r.question.options
                  .map((o, i) => `<button class="option" data-opt="${esc(o)}"><span class="key">${i + 1}</span>${esc(o)}</button>`)
                  .join("")}
              </div>
              <div id="readerFeedback"></div>
            </div>`
          : ""
      }
      ${tabbar("today")}
    </div>`;

  $("#backReader").onclick = () => (location.hash = "#/reader");
  $("#playAll").onclick = () => speak(r.text, accent);
  app.querySelectorAll(".gloss-chip").forEach((btn) => {
    btn.onclick = () => speak(btn.dataset.word, accent);
  });

  const options = $("#readerOptions");
  if (options && offline) {
    options.querySelectorAll(".option").forEach((b) => (b.disabled = true));
    $("#readerFeedback").innerHTML = '<p class="tiny muted">联网后就能作答，答案和解析会保留。</p>';
  }
  if (options && !offline) {
    options.addEventListener("click", async (e) => {
      const btn = e.target.closest(".option");
      if (!btn || btn.disabled) return;
      options.querySelectorAll(".option").forEach((b) => (b.disabled = true));
      try {
        const fb = await api(`/reader/${encodeURIComponent(unitId)}/answer`, {
          method: "POST",
          body: { response: btn.dataset.opt },
        });
        options.querySelectorAll(".option").forEach((b) => {
          if (b.dataset.opt === fb.answer) b.classList.add("ok");
          if (b.dataset.opt === btn.dataset.opt && !fb.correct) b.classList.add("bad");
        });
        if (fb.correct) celebrate();
        $("#readerFeedback").innerHTML = `
          <div class="feedback ${fb.correct ? "good" : "try"}" style="margin-top:12px">
            <h4>${fb.correct ? "读懂了！" : "再读一遍这段"} ${fb.xp ? `<span style="font-size:13px;color:var(--muted)">+${fb.xp} XP</span>` : ""}</h4>
            <p>${esc(fb.explain_zh || "")}</p>
            ${fb.already_done ? '<p class="tiny muted">今天已经完成过这篇，不重复计分。</p>' : ""}
          </div>
          <div class="row" style="margin-top:10px;gap:10px">
            <button class="btn ghost small" id="reread">🔊 再听一遍</button>
            <button class="btn small" style="flex:1" id="backList">回读物列表</button>
          </div>`;
        $("#reread").onclick = () => speak(r.text, accent);
        $("#backList").onclick = () => (location.hash = "#/reader");
      } catch (err) {
        toast(err.message);
        options.querySelectorAll(".option").forEach((b) => (b.disabled = false));
      }
    });
  }
  bindTabs();
}

/* ------------------------------------------------------------------ 隐私说明 */
async function renderPrivacy() {
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在加载隐私说明…</p></div></div>`;
  const p = await api("/privacy").catch(() => null);
  if (!p) {
    app.innerHTML = `<div class="page"><div class="card"><p>隐私说明暂时加载失败。</p>
      <button class="btn block" id="back">返回</button></div></div>`;
    return ($("#back").onclick = () => (location.hash = store.token ? "#/today" : "#/today"));
  }
  app.innerHTML = `
    <div class="page">
      <div class="topbar"><div class="hello">隐私说明<b>版本 ${esc(p.version)} · 给孩子和家长看的大白话</b></div><div class="avatar">🔒</div></div>
      <div class="card"><p class="q-readable" style="font-size:15px">${esc(p.summary)}</p></div>
      <div class="card">
        <h3 class="card-title">我们会保存</h3>
        <ul class="plain">${p.collect.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>
      <div class="card">
        <h3 class="card-title">我们绝不收集</h3>
        <ul class="plain">${p.never_collect.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>
      <div class="card">
        <h3 class="card-title">你能做什么</h3>
        <ul class="plain">${p.guardian_rights.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        <p class="tiny muted" style="margin:10px 0 0">${esc(p.retention)}</p>
        <p class="tiny muted" style="margin:6px 0 0">${esc(p.children_rights)}</p>
      </div>
      <button class="btn block" id="back">返回</button>
    </div>`;
  $("#back").onclick = () => (location.hash = store.token ? "#/today" : "#/today");
}

/* ------------------------------------------------------------------ 花园 */
async function renderGarden() {
  if (!store.token) return renderOnboard();
  const me = await api("/me").catch(() => null);
  if (!me) return renderOnboard();
  const p = me.progress;
  const letter = { seed: "🌰", sprout: "🌱", leaves: "🌿", bud: "🌷", bloom: "🌻", tree: "🌳", forest: "🌲" }[p.garden.stage];

  app.innerHTML = `
    <div class="page">
      <div class="topbar"><div class="hello">成长花园<b>不看排名，只看自己</b></div><div class="avatar">${letter}</div></div>

      <div class="garden-hero">
        <div class="garden-scene">
          ${Array.from({ length: 10 })
            .map((_, i) => `<span style="opacity:${i < Math.max(1, Math.round(p.garden.progress * 10)) ? 1 : 0.18}">${i % 3 === 0 ? letter : i % 3 === 1 ? "🌿" : "🌱"}</span>`)
            .join("")}
          <div class="soil"></div>
        </div>
        <b style="font-size:16px">${esc(p.garden.label)}</b>
        <p class="tiny muted" style="margin:4px 0 10px">${p.garden.points} 成长值 ${p.garden.next_at ? `· 距离下一阶段还有 ${p.garden.next_at - p.garden.points}` : "· 已长成小小森林"}</p>
        <div class="progress-line"><i style="width:${Math.round(p.garden.progress * 100)}%"></i></div>
      </div>

      <div class="card">
        <div class="between">
          <h3 class="card-title" style="margin:0">等级 · ${esc(p.level.name_zh)}</h3>
          <span class="pill sun">⚡ ${p.xp} XP</span>
        </div>
        <div class="progress-line" style="margin:12px 0 8px"><i style="width:${Math.round(p.level.progress * 100)}%"></i></div>
        <p class="tiny muted" style="margin:0">${p.level.next_at ? `再获得 ${p.level.next_at - p.xp} XP 升到「${p.level.next_name}」` : "已达到最高阶段，接下来是把它用出来"}</p>
      </div>

      <div class="card">
        <h3 class="card-title">能力雷达 <small>CEFR ${esc(me.child.level.cefr)}</small></h3>
        ${Object.entries(p.mastery.skills)
          .map(([k, v]) => {
            const label = { listening: "听力", speaking: "口语", vocabulary: "词汇", phonics: "拼读", reading: "阅读", grammar: "语法" }[k] || k;
            return `<div class="skill-row"><span>${label}</span><div class="bar"><i style="width:${Math.round(v.percent * 100)}%"></i></div><b>${v.mastered}/${v.total}</b></div>`;
          })
          .join("")}
        <p class="tiny muted" style="margin:8px 0 0">「掌握」= 能在间隔复习里稳定回忆，而不是一次答对。</p>
      </div>

      <div class="card">
        <h3 class="card-title">徽章墙 <small>${me.badges.filter((b) => b.earned).length}/${me.badges.length}</small></h3>
        <div class="badges">
          ${me.badges
            .map((b) => `<div class="badge ${b.earned ? "earned" : ""}" title="${esc(b.desc)}"><div class="e">${b.emoji}</div><small>${esc(b.name_zh)}</small></div>`)
            .join("")}
        </div>
      </div>

      <div class="card">
        <h3 class="card-title">本周任务</h3>
        ${me.quests.weekly
          .map(
            (q) => `<div class="quest ${q.done ? "done" : ""}"><div class="quest-emoji">${q.emoji}</div>
              <div class="quest-body"><b>${esc(q.title)}</b><span>${q.progress}/${q.target}</span>
              <div class="quest-progress"><i style="width:${(q.progress / q.target) * 100}%"></i></div></div>
              <div class="${q.done ? "check" : "muted tiny"}">${q.done ? "✓" : "→"}</div></div>`
          )
          .join("")}
      </div>

      <div class="card">
        <h3 class="card-title">我的习惯计划 <small>如果…那么…</small></h3>
        ${
          me.habit.intention
            ? `<p style="font-size:14px;line-height:1.7;margin:0 0 8px">每天 <b>${esc(me.habit.intention.time)}</b>，${esc(me.habit.intention.cue)}，我就打开星芽学 1 分钟。</p>
               <button class="btn ghost small" id="editIntention">调整计划</button>`
            : `<p class="tiny muted" style="margin:0 0 10px">给自己一个具体的「触发点」，比「我要坚持」有用 3 倍。</p>
               <button class="btn soft small" id="editIntention">设一个 1 分钟计划</button>`
        }
      </div>
    </div>
    ${tabbar("garden")}`;

  $("#editIntention").onclick = () => openIntentionSheet(me.habit.intention);
  bindTabs();
}

function showSheet(layer) {
  layer.hidden = false;
  layer.style.display = "grid";
}

function hideSheet(layer) {
  layer.hidden = true;
  layer.style.display = "none";
}

/** 兜底自检：弹层若因旧缓存 CSS 没被 hidden 隐藏，会变成透明全屏遮罩吞掉所有点击。 */
function guardOverlay() {
  const sheet = document.getElementById("sheet");
  if (!sheet || !sheet.hidden) return;
  if (getComputedStyle(sheet).display !== "none") sheet.style.display = "none";
}

function openIntentionSheet(current) {
  const layer = $("#sheet");
  showSheet(layer);
  layer.innerHTML = `
    <div class="sheet-mask"></div>
    <div class="sheet">
      <h3>我的 1 分钟计划</h3>
      <p>习惯不是靠意志力，是靠「固定的触发点」。写得越具体，越容易自动发生。</p>
      <div class="field"><label>什么时候</label><input class="input" type="time" id="iTime" value="${current?.time || "19:30"}" /></div>
      <div class="field"><label>在什么之后（触发点）</label><input class="input" id="iCue" value="${esc(current?.cue || "晚饭后")}" placeholder="例如：晚饭后 / 洗完澡" /></div>
      <div class="row" style="margin-top:6px;gap:10px">
        <button class="btn ghost" style="flex:1" id="cancelI">先不设</button>
        <button class="btn" style="flex:1.4" id="saveI">保存计划</button>
      </div>
      <p class="tiny muted" style="margin-top:14px">允许中断：每周有 1 次「自动补签」，断了也不会清零。连续性重要，但不该用焦虑换。</p>
    </div>`;
  layer.querySelector(".sheet-mask").onclick = () => hideSheet(layer);
  $("#cancelI").onclick = () => hideSheet(layer);
  $("#saveI").onclick = async () => {
    try {
      await api("/habits/intention", {
        method: "POST",
        body: { cue: $("#iCue").value.trim() || "晚饭后", time_of_day: $("#iTime").value, days: [0, 1, 2, 3, 4, 5, 6] },
      });
      hideSheet(layer);
      toast("计划已保存，今晚就开始");
      renderGarden();
    } catch (err) {
      toast(err.message);
    }
  };
}

/* ------------------------------------------------------------------ 导师 */
async function renderChat() {
  if (!store.token) return renderOnboard();
  const me = store.me || (await api("/me"));
  store.me = me;
  const accent = me.child.level.accent;
  app.innerHTML = `
    <div class="chat-page">
      <div class="topbar">
        <div class="hello">Sprout 导师<b>今天想聊什么？${me.quota?.chat ? ` · 还剩 ${me.quota.chat.left} 轮` : ""}</b></div>
        <div class="avatar" style="background:var(--sky-soft)">🌱</div>
      </div>
      <div class="chat-scroll" id="chatScroll">
        <div class="bubble tutor">
          <div class="en">Hi ${esc(me.child.name)}! I'm Sprout. We can talk about anything you like — in English, one small step at a time. What made you smile today?</div>
          <div class="zh">我是小芽。今天有什么让你开心的事吗？用中文说也可以，我教你怎么用英语说。</div>
          <button class="speak-inline" data-say="Hi! I'm Sprout. What made you smile today?">🔊 听一遍</button>
        </div>
      </div>
      <div class="chips" id="chips">
        ${["Tell me a story", "Let's play a game", "What does apple mean?", "I'm 6 years old", "I like dinosaurs"]
          .map((c) => `<button class="chip" data-chip="${esc(c)}">${esc(c)}</button>`)
          .join("")}
      </div>
      <div class="composer">
        <input class="input" id="msg" placeholder="说点什么…" autocomplete="off" />
        <button class="btn" id="send">发送</button>
      </div>
      ${tabbar("chat")}
    </div>`;

  const scroll = $("#chatScroll");
  const addBubble = (html) => {
    scroll.insertAdjacentHTML("beforeend", html);
    scroll.scrollTop = scroll.scrollHeight;
  };

  const send = async (text) => {
    if (!text.trim()) return;
    addBubble(`<div class="bubble child">${esc(text)}</div>`);
    $("#msg").value = "";
    addBubble(`<div class="bubble tutor" id="thinking"><div class="en muted">Sprout is thinking…</div></div>`);
    try {
      const res = await api("/tutor/chat", { method: "POST", body: { message: text } });
      $("#thinking")?.remove();
      addBubble(`<div class="bubble tutor">
          <div class="en">${esc(res.reply)}</div>
          <div class="zh">${esc(res.reply_zh)}</div>
          <button class="speak-inline" data-say="${esc(res.reply)}">🔊 听一遍</button>
        </div>`);
      speak(res.reply, accent);
    } catch (err) {
      $("#thinking")?.remove();
      if (err.status === 402) {
        // 配额用尽不是「错误」，而是一次清楚的升级说明：先保住学习闭环
        const up = err.payload?.upgrade;
        addBubble(`<div class="bubble tutor quota-bubble">
            <div class="en">${esc(err.message)}</div>
            <div class="zh">${esc(err.payload?.hint || "课程和复习不受影响，随时可以继续。")}</div>
            ${up ? `<button class="btn soft small" style="margin-top:10px" data-go-plans>升级 ${esc(up.name)} · ¥${(up.price_year / 100).toFixed(0)}/年，每天 ${up.limit} 轮</button>` : ""}
          </div>`);
        return;
      }
      addBubble(`<div class="bubble tutor"><div class="en">${esc(err.message)}</div></div>`);
    }
  };

  $("#send").onclick = () => send($("#msg").value);
  $("#msg").addEventListener("keydown", (e) => e.key === "Enter" && send($("#msg").value));
  $("#chips").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-chip]");
    if (chip) send(chip.dataset.chip);
  });
  scroll.addEventListener("click", (e) => {
    const b = e.target.closest("[data-say]");
    if (b) speak(b.dataset.say, accent);
    if (e.target.closest("[data-go-plans]")) location.hash = "#/plans";
  });
  bindTabs();
}

/* ------------------------------------------------------------------ 故事 */
const STORY_THEMES = [
  { id: "adventure", label: "冒险", emoji: "🗺️" },
  { id: "animals", label: "小动物", emoji: "🦊" },
  { id: "space", label: "太空", emoji: "🚀" },
  { id: "bedtime", label: "睡前", emoji: "🌙" },
];

function storyRow(st) {
  const status = st.done ? (st.correct ? "读懂了" : "再读一遍") : "开始";
  return `<button class="reader-row" data-story="${esc(st.id)}">
      <span class="reader-emoji">${st.emoji || "📖"}</span>
      <span class="reader-meta"><b>${esc(st.title)}</b>
        <small>${esc(st.title_zh)} · ${st.word_count} 词 · 约 ${st.minutes} 分钟</small></span>
      <span class="pill ${st.done && st.correct ? "leaf" : ""}">${st.done ? (st.correct ? "✅ " : "🔁 ") : ""}${status}</span>
    </button>`;
}

function storyReaderHtml(st, { backHash = "#/story", ai = false } = {}) {
  return `
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" id="backStory" aria-label="返回故事书架">←</button>
        <div class="hello">${esc(st.title)}<b>${esc(st.title_zh)} · ${st.paragraphs.join(" ").split(" ").length} 词</b></div>
        <button class="icon-btn" id="playStory" aria-label="朗读全文">🔊</button>
      </div>
      ${ai ? '<p class="tiny muted" style="margin:-6px 0 10px">这个故事是小芽刚写给你的，只属于今天。</p>' : ""}
      <article class="card story-text">
        ${st.paragraphs.map((p) => `<p>${esc(p)}</p>`).join("")}
      </article>

      ${st.glossary && st.glossary.length
        ? `<div class="card"><h3 class="card-title">生词 <small>点一下听读音</small></h3>
            <div class="gloss">${st.glossary
              .map((g) => `<button class="gloss-chip" data-word="${esc(g.word)}"><b>${esc(g.word)}</b><span>${esc(g.zh)}</span></button>`)
              .join("")}</div></div>`
        : ""}

      ${ai
        ? `<div class="card"><h3 class="card-title">聊一聊</h3>
            <div class="stack">${(st.questions || []).map((q) => `<div class="tiny">· ${esc(q.prompt)}<br/><span class="muted">${esc(q.prompt_zh || "")}</span></div>`).join("")}</div>
            ${st.talk ? `<p class="tiny muted" style="margin:10px 0 0">${esc(st.talk)}</p>` : ""}
          </div>`
        : `<div class="card">
            <h3 class="card-title">理解题 <small>读完再回答</small></h3>
            <p class="q-readable">${esc(st.questions[0].prompt)}</p>
            <p class="tiny muted" style="margin:-4px 0 10px">${esc(st.questions[0].prompt_zh || "")}</p>
            <div class="options" id="storyOptions">
              ${st.questions[0].options
                .map((o, i) => `<button class="option" data-opt="${esc(o)}"><span class="key">${i + 1}</span>${esc(o)}</button>`)
                .join("")}
            </div>
            <div id="storyFeedback"></div>
            ${st.talk ? `<p class="tiny muted" style="margin:12px 0 0">和爸爸妈妈聊聊：${esc(st.talk)}</p>` : ""}
          </div>`}
      ${tabbar("today")}
    </div>`;
}

function bindStoryReader(st, { backHash = "#/story", ai = false } = {}) {
  const accent = store.me?.child.level.accent || "en-US";
  $("#backStory").onclick = () => (location.hash = backHash);
  $("#playStory").onclick = () => speak(st.text || st.paragraphs.join(" "), accent);
  app.querySelectorAll(".gloss-chip").forEach((b) => {
    b.onclick = () => speak(b.dataset.word, accent);
  });
  const options = $("#storyOptions");
  if (options && !ai) {
    options.addEventListener("click", async (e) => {
      const btn = e.target.closest(".option");
      if (!btn || btn.disabled) return;
      options.querySelectorAll(".option").forEach((b) => (b.disabled = true));
      try {
        const fb = await api(`/stories/${encodeURIComponent(st.id)}/answer`, {
          method: "POST",
          body: { response: btn.dataset.opt },
        });
        options.querySelectorAll(".option").forEach((b) => {
          if (b.dataset.opt === fb.answer) b.classList.add("ok");
          if (b.dataset.opt === btn.dataset.opt && !fb.correct) b.classList.add("bad");
        });
        if (fb.correct) celebrate();
        $("#storyFeedback").innerHTML = `
          <div class="feedback ${fb.correct ? "good" : "try"}" style="margin-top:12px">
            <h4>${fb.correct ? "听懂了！" : "再听一遍这一段"} ${fb.xp ? `<span style="font-size:13px;color:var(--muted)">+${fb.xp} XP</span>` : ""}</h4>
            <p>${esc(fb.explain_zh || "")}</p>
            ${fb.already_done ? '<p class="tiny muted">今天已经读过这篇，不重复计分。</p>' : ""}
          </div>
          <div class="row" style="margin-top:10px;gap:10px">
            <button class="btn ghost small" id="storyAgain">🔊 再听一遍</button>
            <button class="btn small" style="flex:1" id="storyBackList">回书架</button>
          </div>`;
        $("#storyAgain").onclick = () => speak(st.text || st.paragraphs.join(" "), accent);
        $("#storyBackList").onclick = () => (location.hash = "#/story");
      } catch (err) {
        toast(err.message);
        options.querySelectorAll(".option").forEach((b) => (b.disabled = false));
      }
    });
  }
  bindTabs();
}

async function renderStoryDetail(storyId) {
  if (!store.token) return renderOnboard();
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在翻开故事…</p></div></div>`;
  let st;
  try {
    st = await api(`/stories/${encodeURIComponent(storyId)}`);
  } catch (err) {
    toast(err.message);
    location.hash = "#/story";
    return;
  }
  app.innerHTML = storyReaderHtml(st);
  bindStoryReader(st);
}

function renderAiStory(st) {
  app.innerHTML = storyReaderHtml(st, { backHash: "#/story", ai: true });
  bindStoryReader(st, { ai: true });
}

async function renderStory(filter = "") {
  if (!store.token) return renderOnboard();
  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在打开故事书架…</p></div></div>`;
  let data;
  try {
    data = await api("/stories");
  } catch (err) {
    toast(err.message);
    location.hash = "#/today";
    return;
  }
  const list = filter ? data.stories.filter((s) => s.theme === filter) : data.stories;
  const themes = data.themes || STORY_THEMES;
  const readTheme = filter || themes[0].id;

  app.innerHTML = `
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" id="backStoryShelf" aria-label="回今日">←</button>
        <div class="hello">睡前故事<b>已读 ${data.done}/${data.total} 篇 · 免费不限次</b></div>
        <div class="avatar">🌙</div>
      </div>

      <div class="card">
        <h3 class="card-title">让小芽讲一个新故事 <small>AI 生成</small></h3>
        <div class="chips" id="aiThemes" style="margin-bottom:10px">
          ${themes.map((t) => `<button class="chip ${t.id === readTheme ? "active" : ""}" data-ai-theme="${t.id}">${esc(t.label)}</button>`).join("")}
        </div>
        <button class="btn block" id="makeStory">开始讲一个新故事</button>
        <p class="tiny muted" style="margin:10px 0 0">生成的故事会用你学过的词；没有网络或额度用完时，书架里的故事随时都能读。</p>
      </div>

      <div class="chips" id="shelfThemes" style="margin-bottom:10px">
        <button class="chip ${filter ? "" : "active"}" data-theme="">全部</button>
        ${themes.map((t) => `<button class="chip ${filter === t.id ? "active" : ""}" data-theme="${t.id}">${esc(t.label)}</button>`).join("")}
      </div>

      <div class="readers">
        ${list.length ? list.map(storyRow).join("") : '<div class="card"><p class="muted">这个主题还没有故事，换一个试试。</p></div>'}
      </div>
      ${tabbar("today")}
    </div>`;

  $("#backStoryShelf").onclick = () => (location.hash = "#/today");
  $("#shelfThemes").addEventListener("click", (e) => {
    const b = e.target.closest("[data-theme]");
    if (b) renderStory(b.dataset.theme);
  });
  app.querySelectorAll("[data-story]").forEach((b) => {
    b.onclick = () => (location.hash = `#/story/${b.dataset.story}`);
  });

  let aiTheme = readTheme;
  $("#aiThemes").addEventListener("click", (e) => {
    const b = e.target.closest("[data-ai-theme]");
    if (!b) return;
    aiTheme = b.dataset.aiTheme;
    $("#aiThemes").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c === b));
  });

  $("#makeStory").onclick = async () => {
    const btn = $("#makeStory");
    btn.disabled = true;
    btn.textContent = "小芽正在想开头…";
    try {
      const res = await api("/tutor/story", { method: "POST", body: { theme: aiTheme } });
      if (res.source === "library" && res.story_id) {
        // 从书架挑的：直接进详情页，读完还能判题
        location.hash = `#/story/${res.story_id}`;
        return;
      }
      store.aiStory = {
        id: res.id,
        title: res.title || "A New Story",
        title_zh: res.title_zh || "",
        paragraphs: res.paragraphs || [res.text],
        text: res.text,
        glossary: res.glossary || [],
        questions: (res.questions || []).map((q) => ({ prompt: q.prompt, prompt_zh: q.prompt_zh })),
        talk: res.talk || "",
      };
      location.hash = "#/story/ai";
    } catch (err) {
      btn.disabled = false;
      btn.textContent = "开始讲一个新故事";
      if (err.status === 402) {
        const up = err.payload?.upgrade;
        $("#makeStory").insertAdjacentHTML("afterend", `<div class="warn" style="margin-top:10px">
            ${esc(err.message)} 书架里的 ${data.total} 篇故事仍然免费。
            ${up ? `<br/><a href="#/plans" class="link">升级 ${esc(up.name)} 每天 ${up.limit} 个新故事 →</a>` : ""}
          </div>`);
        return;
      }
      toast(err.message);
    }

  };
  bindTabs();
}

/* ------------------------------------------------------------------ 订阅页 */
function yuan(cents) {
  const v = cents / 100;
  return Number.isInteger(v) ? String(v) : v.toFixed(1);
}

async function renderPlans() {
  const token = store.parentToken;
  if (!token) {
    app.innerHTML = `
      <div class="page">
        <div class="topbar"><button class="icon-btn" id="backPlans">←</button><div class="hello">订阅<b>先通过家长验证</b></div><div class="avatar">🏠</div></div>
        <div class="card">
          <p class="muted" style="margin:0 0 12px">套餐与支付属于家长操作，需要先用 PIN 进入家长区。</p>
          <button class="btn block" id="toParent">去家长验证</button>
        </div>
      </div>`;
    $("#backPlans").onclick = () => history.back();
    $("#toParent").onclick = () => (location.hash = "#/parent");
    return;
  }

  app.innerHTML = `<div class="page"><div class="card"><p class="muted">正在读取套餐…</p></div></div>`;
  const [bill, catalog] = await Promise.all([
    api("/billing/me", { token }).catch(() => null),
    api("/billing/plans").catch(() => null),
  ]);
  if (!bill || !catalog) {
    app.innerHTML = `<div class="page"><div class="card"><p>套餐信息暂时读不到，请稍后再试。</p>
      <button class="btn block" id="retryPlans">重试</button></div></div>`;
    $("#retryPlans").onclick = () => renderPlans();
    return;
  }

  const cycle = store.billingCycle === "month" ? "month" : "year";
  const current = bill.plan;
  const quotas = Object.fromEntries(bill.quotas.map((q) => [q.kind, q]));

  app.innerHTML = `
    <div class="page">
      <div class="topbar"><button class="icon-btn" id="backPlans">←</button>
        <div class="hello">订阅<b>${esc(bill.plan_name)} · ${bill.days_left ? `还剩 ${bill.days_left} 天` : "免费使用中"}</b></div>
        <div class="avatar">🌱</div>
      </div>

      <div class="card">
        <h3 class="card-title">今天还能用多少 <small>按家庭计算</small></h3>
        ${bill.quotas
          .filter((q) => q.kind !== "children")
          .map(
            (q) => `<div class="skill-row"><span>${esc(q.label)}</span>
              <div class="bar"><i style="width:${Math.min(100, (q.used / Math.max(1, q.limit)) * 100)}%"></i></div>
              <b>${q.used}/${q.limit}</b></div>`
          )
          .join("")}
        <p class="tiny muted" style="margin:10px 0 0">课程、复习、花园与读物都不限次——免费版也能完整学下去。</p>
      </div>

      <div class="cycle-toggle" id="cycleToggle">
        ${catalog.cycles
          .map((c) => `<button class="chip ${cycle === c.id ? "active" : ""}" data-cycle="${c.id}">${esc(c.name)}${c.id === "year" ? " · 更划算" : ""}</button>`)
          .join("")}
      </div>

      ${catalog.plans
        .filter((pl) => pl.id !== "free")
        .map((pl) => {
          const price = pl.price[cycle];
          const isCurrent = current === pl.id;
          const save = cycle === "year" ? Math.round((1 - pl.price.year / (pl.price.month * 12)) * 100) : 0;
          return `<div class="card plan-card ${pl.recommended ? "recommended" : ""}">
            <div class="between">
              <div><b style="font-size:17px">${esc(pl.name)}</b>
                <span class="tiny muted">${esc(pl.name_zh)}</span></div>
              ${pl.recommended ? '<span class="pill leaf">最受欢迎</span>' : ""}
            </div>
            <p class="tiny muted" style="margin:6px 0 12px">${esc(pl.tagline)}</p>
            <div class="plan-price"><b>¥${yuan(price)}</b><span>/${cycle === "year" ? "年" : "月"}${save > 0 ? ` · 省 ${save}%` : ""}</span></div>
            <div class="stack" style="margin:12px 0 14px">
              ${pl.features.map((f) => `<div class="tiny">· ${esc(f)}</div>`).join("")}
            </div>
            <button class="btn block ${isCurrent ? "ghost" : ""}" data-buy="${pl.id}" ${isCurrent ? "disabled" : ""}>
              ${isCurrent ? "当前套餐" : `选择 ${esc(pl.name)}`}
            </button>
          </div>`;
        })
        .join("")}

      <div class="note">
        <b>沙箱支付</b><br/>
        ${esc(catalog.note)} 真实环境会替换成微信/支付宝/App Store 的支付回调；这里下单只为验证权益与配额是否生效。
      </div>

      ${bill.receipts.length
        ? `<div class="card"><h3 class="card-title">订单记录</h3>
            <div class="stack">${bill.receipts
              .map(
                (r) => `<div class="between tiny"><span>${esc(r.plan_name)} · ${r.cycle === "year" ? "年付" : "月付"} · ${esc(r.status)}</span>
                  <span class="muted">¥${yuan(r.amount_cents)} · ${esc(r.started_at.slice(0, 10))}</span></div>`
              )
              .join("")}</div></div>`
        : ""}

      ${current !== "free"
        ? `<button class="btn ghost block" id="cancelPlan" style="margin-top:12px">退订（回到免费版）</button>`
        : ""}

      <div class="row" style="margin-top:16px;gap:10px">
        <button class="btn ghost small" style="flex:1" id="plansPrivacy">隐私说明</button>
        <button class="btn ghost small" style="flex:1" id="plansParent">家长区</button>
      </div>
      <p class="tiny muted" style="text-align:center;margin:18px 0 0">所有价格含税 · 随时可退 · 不自动续费（演示）</p>
    </div>`;

  $("#backPlans").onclick = () => (location.hash = store.parentToken && store.role === "parent" ? "#/parent" : "#/today");
  $("#cycleToggle").addEventListener("click", (e) => {
    const b = e.target.closest("[data-cycle]");
    if (!b) return;
    store.billingCycle = b.dataset.cycle;
    renderPlans();
  });
  app.querySelectorAll("[data-buy]").forEach((btn) => {
    btn.onclick = async () => {
      const plan = btn.dataset.buy;
      const price = catalog.plans.find((p) => p.id === plan).price[cycle];
      const ok = confirm(`沙箱支付 ¥${yuan(price)}（${cycle === "year" ? "年付" : "月付"}），不会真实扣款。继续？`);
      if (!ok) return;
      btn.disabled = true;
      try {
        const receipt = await api("/billing/checkout", { method: "POST", token, body: { plan, cycle } });
        celebrate();
        toast(`已开通 ${receipt.plan_name}，${receipt.sandbox ? "沙箱环境不扣款" : "支付成功"}`);
        store.me = null;
        renderPlans();
      } catch (err) {
        btn.disabled = false;
        toast(err.message);
      }
    };
  });
  if ($("#cancelPlan")) {
    $("#cancelPlan").onclick = async () => {
      if (!confirm("退订后立即回到免费版，配额会随之收紧。确定吗？")) return;
      try {
        await api("/billing/cancel", { method: "POST", token });
        store.me = null;
        toast("已回到免费版");
        renderPlans();
      } catch (err) {
        toast(err.message);
      }
    };
  }
  $("#plansPrivacy").onclick = () => (location.hash = "#/privacy");
  $("#plansParent").onclick = () => (location.hash = "#/parent");
}

/* ------------------------------------------------------------------ 添加孩子 */
function openAddChild() {
  const layer = $("#sheet");
  showSheet(layer);
  layer.innerHTML = `<div class="sheet-mask"></div><div class="sheet">
    <h3>添加孩子</h3>
    <p class="tiny muted" style="margin:0 0 12px">每个孩子有独立的进度、难度与报告，互不干扰。</p>
    <div class="field"><label>小名</label><input class="input" id="newKidName" maxlength="24" placeholder="例如 Leo" /></div>
    <div class="field"><label>年龄（3-12 岁）</label><input class="input" id="newKidAge" inputmode="numeric" value="7" maxlength="2" /></div>
    <label class="consent"><input type="checkbox" id="newKidConsent" />
      <span>我是监护人，同意为孩子创建学习档案（<a href="#/privacy" class="link">隐私说明</a>）</span></label>
    <div id="addKidMsg"></div>
    <button class="btn block" id="createKid" style="margin-top:12px">创建</button>
  </div>`;
  layer.querySelector(".sheet-mask").onclick = () => hideSheet(layer);
  $("#createKid").onclick = async () => {
    const name = $("#newKidName").value.trim();
    const age = Number($("#newKidAge").value);
    if (!name) return toast("先写个小名");
    if (!(age >= 3 && age <= 12)) return toast("年龄需要在 3-12 岁之间");
    if (!$("#newKidConsent").checked) return toast("请先勾选监护人同意");
    try {
      const created = await api("/children", {
        method: "POST",
        token: store.parentToken,
        body: { name, age, daily_goal: 10, consent: true },
      });
      store.parentKid = created.child.id;
      hideSheet(layer);
      toast(`${name} 的档案建好了`);
      renderParent();
    } catch (err) {
      if (err.status === 402) {
        const up = err.payload?.upgrade;
        $("#addKidMsg").innerHTML = `<div class="warn" style="margin-top:10px">${esc(err.message)}
          ${up ? `<br/><a href="#/plans" class="link">升级 ${esc(up.name)} 可建 ${up.limit} 个档案 →</a>` : ""}</div>`;
        return;
      }
      toast(err.message);
    }
  };
}

/* ------------------------------------------------------------------ 家长 */
let parentUnlocked = false; // 每次打开 App 需重新验证一次家长 PIN（儿童产品的基本门禁）

async function renderParent() {
  if (!store.parentToken || !parentUnlocked) {
    app.innerHTML = `
      <div class="page parent">
        <div class="topbar"><div class="hello">家长区<b>需要 PIN 验证</b></div><div class="avatar">🏠</div></div>
        <div class="card">
          <h3 class="card-title">进入家长区</h3>
          <p class="tiny muted" style="margin:0 0 12px">家长区可以看到学习报告、薄弱词和本周建议。孩子无法进入（需要 PIN）。</p>
          <div class="field"><label>家庭码</label><input class="input" id="pCode" value="${esc(store.familyCode || "")}" placeholder="6 位家庭码" style="text-transform:uppercase" /></div>
          <div class="field"><label>PIN</label><input class="input" id="pPin" inputmode="numeric" maxlength="6" placeholder="4 位 PIN" /></div>
          <button class="btn block" id="pLogin">进入</button>
          <p class="tiny muted" style="margin-top:12px">忘记家庭码？在家长手机上用创建时的 PIN 无法找回，需要重新建立家庭（数据保留在本机后端）。</p>
        </div>
      </div>${tabbar("parent")}`;
    bindTabs();
    $("#pLogin").onclick = async () => {
      try {
        const fam = await api("/auth/login", {
          method: "POST",
          body: { code: $("#pCode").value.trim().toUpperCase(), pin: $("#pPin").value.trim() },
        });
        store.parentToken = fam.token;
        store.familyCode = fam.code;
        store.role = "parent";
        parentUnlocked = true;
        saveStore();
        renderParent();
      } catch (err) {
        toast(err.message);
      }
    };
    return;
  }

  app.innerHTML = `<div class="page parent"><div class="card"><p class="muted">正在汇总本周学习…</p></div></div>`;
  let ov;
  try {
    ov = await api("/parent/overview", { token: store.parentToken });
  } catch (err) {
    store.parentToken = null;
    saveStore();
    return renderParent();
  }
  const kids = ov.children || [];
  const kid = kids.find((k) => k.child.id === store.parentKid) || kids[0];
  if (!kid) {
    app.innerHTML = `<div class="page parent"><div class="card"><p>还没有孩子档案。</p></div></div>${tabbar("parent")}`;
    return bindTabs();
  }
  store.parentKid = kid.child.id;
  const report = await api(`/parent/report/${kid.child.id}`, { token: store.parentToken }).catch(() => null);
  const bill = await api("/billing/me", { token: store.parentToken }).catch(() => null);
  const m = kid.mastery;

  app.innerHTML = `
    <div class="page parent">
      <div class="topbar"><div class="hello">家长区<b>${esc(kid.child.name)} · ${kid.child.age} 岁 · CEFR ${esc(kid.child.level.cefr)}</b></div><div class="avatar">🏠</div></div>

      <div class="chips" id="kidSwitch" style="margin-bottom:12px">
        ${kids
          .map(
            (k) => `<button class="chip ${k.child.id === kid.child.id ? "active" : ""}" data-kid="${esc(k.child.id)}">${esc(k.child.name)}</button>`
          )
          .join("")}
        <button class="chip" id="addKid">＋ 添加孩子</button>
      </div>

      <button class="btn soft small" id="startAsKid" style="margin-bottom:12px">用 ${esc(kid.child.name)} 的身份开始学习 →</button>

      <div class="card">
        <h3 class="card-title">今天 <small>地板值 ${kid.habit.goal_minutes} 分钟</small></h3>
        <div class="grid-3">
          <div class="metric"><b>${kid.today.minutes}</b><small>分钟</small></div>
          <div class="metric"><b>${Math.round(kid.today.accuracy * 100)}%</b><small>正确率</small></div>
          <div class="metric"><b>${kid.habit.streak}</b><small>连续天</small></div>
        </div>
        <p class="tiny muted" style="margin:12px 0 0">${esc(kid.habit.message)}</p>
      </div>

      <div class="card">
        <h3 class="card-title">本周概览 <small>${kid.week.days} 天有学习</small></h3>
        <div class="grid-3">
          <div class="metric"><b>${Math.round(kid.week.minutes * 10) / 10}</b><small>分钟</small></div>
          <div class="metric"><b>${kid.week.speaking}</b><small>开口次数</small></div>
          <div class="metric"><b>${kid.review_due}</b><small>待复习</small></div>
        </div>
        <div class="progress-line" style="margin-top:14px"><i style="width:${Math.round(m.percent * 100)}%"></i></div>
        <p class="tiny muted" style="margin:8px 0 0">已稳定掌握 ${m.mastered}/${m.total} 个表达（${Math.round(m.percent * 100)}% 本级内容）。</p>
      </div>

      <div class="card">
        <h3 class="card-title">能力分布</h3>
        ${Object.entries(m.skills)
          .map(([k, v]) => {
            const label = { listening: "听力", speaking: "口语", vocabulary: "词汇", phonics: "拼读", reading: "阅读", grammar: "语法" }[k] || k;
            return `<div class="skill-row"><span>${label}</span><div class="bar"><i style="width:${Math.round(v.percent * 100)}%"></i></div><b>${Math.round(v.percent * 100)}%</b></div>`;
          })
          .join("")}
      </div>

      ${
        kid.weak_items.length
          ? `<div class="card"><h3 class="card-title">还不稳的表达 <small>别考他，指认就好</small></h3>
              <div class="stack">${kid.weak_items
                .map((w) => `<div class="between"><span style="font-family:var(--en);font-weight:700">${esc(w.text.split("→").pop().trim())}</span><span class="tiny muted">${esc(w.zh)}</span></div>`)
                .join("")}</div></div>`
          : ""
      }

      ${report ? `<div class="card">
        <h3 class="card-title">本周学习报告 <small>${esc(report.week)}</small></h3>
        <div class="stack" style="margin-bottom:10px">${report.highlights.map((x) => `<div class="tiny">· ${esc(x)}</div>`).join("")}</div>
        <div class="warn">${esc(report.watch[0])}</div>
        <p style="font-size:13px;line-height:1.7;margin:12px 0 0"><b>本周在家可以这样玩：</b>${esc(report.home_activity)}</p>
      </div>` : ""}

      ${report?.speaking ? `<div class="card">
        <h3 class="card-title">口语趋势 <small>最近 14 天</small></h3>
        ${report.speaking.samples
          ? `<div class="grid-3">
              <div class="metric"><b>${report.speaking.samples}</b><small>次开口</small></div>
              <div class="metric"><b>${report.speaking.avg_score}</b><small>平均分</small></div>
              <div class="metric"><b>${report.speaking.weak_phonemes[0] ? esc(report.speaking.weak_phonemes[0].phoneme) : "—"}</b><small>最弱音</small></div>
            </div>
            <div class="spark">
              ${report.speaking.trend.map((t) => `<i style="height:${Math.max(8, Math.min(100, t.avg))}%" title="${esc(t.day)} · ${t.avg}"></i>`).join("")}
            </div>
            <p class="tiny muted" style="margin:8px 0 0">${esc(report.speaking.hint || "")}</p>`
          : `<p class="tiny muted" style="margin:0">还没有音素级评测数据。孩子每次开口跟读都会记一分，不保存录音。</p>`}
      </div>` : ""}

      ${bill ? `<div class="card">
        <h3 class="card-title">订阅 <small>${esc(bill.plan_name)}${bill.days_left ? ` · 还剩 ${bill.days_left} 天` : ""}</small></h3>
        <div class="stack" style="margin-bottom:10px">
          ${bill.quotas
            .map((q) => `<div class="between tiny"><span>${esc(q.label)}${q.period === "day" ? "（今天）" : ""}</span>
              <span class="muted">${q.used}/${q.limit}</span></div>`)
            .join("")}
        </div>
        <p class="tiny muted" style="margin:0 0 10px">课程、复习、花园与读物不限次；配额只针对有服务器成本的 AI 功能。</p>
        <button class="btn soft small" id="openPlans">${bill.plan === "free" ? "看看 Plus / Family" : "管理订阅"}</button>
      </div>` : ""}

      <div class="card">
        <h3 class="card-title">兑换码 <small>渠道赠送 / 客服补偿</small></h3>
        <p class="tiny muted" style="margin:0 0 10px">输入老师或活动发的兑换码，订阅天数会直接叠加到当前到期时间。</p>
        <div class="row" style="gap:10px">
          <input class="input" id="redeemCode" placeholder="SS-XXXX-XXXX" style="flex:1;text-transform:uppercase" autocomplete="off" />
          <button class="btn small" id="redeemBtn">兑换</button>
        </div>
        <div id="redeemMsg"></div>
      </div>

      <div class="card">
        <h3 class="card-title">数据与隐私 <small>随时可导出/删除</small></h3>
        <p class="tiny muted" style="margin:0 0 10px">只保存小名、年龄与学习记录；发音只存分数，不存录音。</p>
        <div class="row" style="gap:10px">
          <button class="btn ghost small" style="flex:1" id="exportData">导出数据</button>
          <button class="btn ghost small" style="flex:1;color:#b1482c" id="deleteChild">删除档案</button>
        </div>
        <p class="tiny muted" style="margin:10px 0 0"><a href="#/privacy" class="link">查看完整隐私说明</a></p>
      </div>

      <div class="card">
        <h3 class="card-title">设置</h3>
        <div class="field"><label>每日目标（分钟）</label>
          <div class="row" style="gap:8px">
            ${[5, 10, 15, 20].map((v) => `<button class="btn ${kid.habit.goal_minutes === v ? "" : "ghost"} small" data-goal="${v}" style="flex:1">${v}</button>`).join("")}
          </div>
        </div>
        <p class="tiny muted" style="margin:10px 0 0">建议 3-5 岁 5-8 分钟，6-8 岁 10-15 分钟，9-12 岁 15-20 分钟。短而稳定优于长而偶发。</p>
        <div class="divider" style="margin:16px 0 12px">孩子长大了</div>
        <div class="row" style="gap:6px;flex-wrap:wrap">
          ${[3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
            .map((a) => `<button class="chip ${kid.child.age === a ? "active" : ""}" data-age="${a}">${a}</button>`)
            .join("")}
        </div>
        <p class="tiny muted" style="margin:10px 0 0">改年龄会把内容切到对应级别（3-5 小芽 / 6-8 探索者 / 9-12 远行者），XP、连续天数与已掌握内容都保留。</p>
      </div>

      <div class="note">
        <b>隐私与安全</b><br/>
        我们只保存小名、年龄与学习记录，不收集真实姓名、学校、位置或照片。AI 对话不用于训练模型，家长可随时清除本机数据。产品符合儿童在线隐私的「最小必要」原则；在中国大陆上线还需完成《儿童个人信息网络保护规定》合规评估与算法备案。
      </div>

      <div class="row" style="margin-top:16px;gap:10px">
        <button class="btn ghost small" style="flex:1" id="backChild">回到孩子端</button>
        <button class="btn ghost small" style="flex:1" id="resetAll">清除本机数据</button>
      </div>
      <p class="tiny muted" style="text-align:center;margin:18px 0 0">家庭码 ${esc(store.familyCode || "—")} · 星芽英语 StarSprout v1.0</p>
    </div>
    ${tabbar("parent")}`;

  app.querySelectorAll("[data-age]").forEach((b) => {
    b.onclick = async () => {
      const age = Number(b.dataset.age);
      if (age === kid.child.age) return;
      try {
        await api(`/parent/children/${kid.child.id}/age`, {
          method: "POST",
          token: store.parentToken,
          body: { age },
        });
        const levelName = age <= 5 ? "小芽 Pre-A1" : age <= 8 ? "探索者 A1" : "远行者 A2";
        toast(`已切到 ${levelName}`);
        store.me = null;
        renderParent();
      } catch (err) {
        toast(err.message);
      }
    };
  });
  app.querySelectorAll("[data-goal]").forEach((b) => {
    b.onclick = async () => {
      try {
        await api(`/parent/children/${kid.child.id}/goal`, { method: "POST", body: { minutes: Number(b.dataset.goal) }, token: store.parentToken });
        toast("目标已更新");
        renderParent();
      } catch (err) {
        toast(err.message);
      }
    };
  });
  $("#startAsKid").onclick = async () => {
    try {
      const picked = await api(`/children/${kid.child.id}/select`, { method: "POST", token: store.parentToken });
      store.token = picked.token;
      store.child = picked.child;
      store.role = "child";
      store.me = null;
      saveStore();
      location.hash = "#/today";
    } catch (err) {
      toast(err.message);
    }
  };
  $("#kidSwitch")?.addEventListener("click", (e) => {
    const add = e.target.closest("#addKid");
    if (add) return openAddChild();
    const b = e.target.closest("[data-kid]");
    if (!b) return;
    store.parentKid = b.dataset.kid;
    renderParent();
  });
  $("#redeemBtn").onclick = async () => {
    const code = $("#redeemCode").value.trim().toUpperCase();
    if (!code) return toast("先输入兑换码");
    try {
      const res = await api("/redeem", { method: "POST", token: store.parentToken, body: { code } });
      $("#redeemMsg").innerHTML = `<div class="feedback good" style="margin-top:10px">
        <h4>兑换成功 ${esc(res.plan_name)}</h4>
        <p>+${res.days} 天，到期时间 ${esc(String(res.expires_at).slice(0, 10))}</p></div>`;
      $("#redeemCode").value = "";
      celebrate();
    } catch (err) {
      $("#redeemMsg").innerHTML = `<div class="warn" style="margin-top:10px">${esc(err.message)}</div>`;
    }
  };
  $("#backChild").onclick = () => (location.hash = "#/today");
  if ($("#openPlans")) $("#openPlans").onclick = () => (location.hash = "#/plans");
  $("#exportData").onclick = async () => {
    try {
      const data = await api(`/parent/export/${kid.child.id}`, { token: store.parentToken });
      try {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `starsproud-${kid.child.name}-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 3000);
        toast("已导出学习数据");
      } catch (_) {
        // 某些内嵌浏览器禁用 Blob 下载：退化成可复制的文本框
        const layer = $("#sheet");
        showSheet(layer);
        layer.innerHTML = `<div class="sheet-mask"></div><div class="sheet">
          <h3>导出数据</h3><p class="tiny muted">这个浏览器不允许直接下载，可以长按复制下面的 JSON。</p>
          <textarea class="input" style="height:220px;font-size:11px" readonly>${esc(JSON.stringify(data))}</textarea>
          <button class="btn block" style="margin-top:10px" id="closeExport">完成</button></div>`;
        layer.querySelector(".sheet-mask").onclick = () => hideSheet(layer);
        $("#closeExport").onclick = () => hideSheet(layer);
      }
    } catch (err) {
      toast(err.message);
    }
  };
  $("#deleteChild").onclick = async () => {
    if (!confirm(`删除「${kid.child.name}」的全部学习数据？导出后再删更稳妥，删除后无法恢复。`)) return;
    if (!confirm("这是最后确认：档案、作答记录、发音分数都会被清除。")) return;
    try {
      await api(`/parent/children/${kid.child.id}`, { method: "DELETE", token: store.parentToken });
      store.child = null;
      store.token = null;
      store.role = "parent";
      saveStore();
      toast("档案已删除");
      renderParent();
    } catch (err) {
      toast(err.message);
    }
  };
  $("#resetAll").onclick = () => {
    if (!confirm("清除本机的登录状态？后端的家庭数据不会被删除。")) return;
    localStorage.removeItem(LS_KEY);
    location.hash = "#/today";
    location.reload();
  };
  bindTabs();
}

/* ------------------------------------------------------------------ 路由 */
function bindTabs() {
  app.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.onclick = () => (location.hash = `#/${btn.dataset.tab}`);
  });
}

function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

async function router() {
  const route = (location.hash || "#/today").replace("#/", "").split("?")[0];
  if (!store.token && !["today", "parent", "privacy", "plans"].includes(route)) {
    return renderOnboard();
  }
  // 从家长区返回孩子端时恢复孩子身份（两个令牌并存，按路由切换）
  if (["today", "garden", "chat", "lesson", "reader", "story"].includes(route) && store.token) {
    store.role = "child";
  }
  if (route.startsWith("reader/")) {
    if (store.token) store.role = "child";
    return renderReader(route.slice("reader/".length));
  }
  if (route.startsWith("story/")) {
    if (store.token) store.role = "child";
    const sid = route.slice("story/".length);
    if (sid === "ai") {
      return store.aiStory ? renderAiStory(store.aiStory) : renderStory();
    }
    return renderStoryDetail(sid);
  }
  switch (route) {
    case "lesson":
      if (!store.lesson) return startLesson("lesson");
      return renderStep();
    case "garden": {
      // 花园需要孩子 token；家长态下先切回
      if (store.role !== "child" && store.token) store.role = "child";
      return renderGarden();
    }
    case "chat":
      return renderChat();
    case "parent":
      return renderParent();
    case "reader":
      return renderReaderList();
    case "plans":
      return renderPlans();
    case "story":
      return renderStory();
    case "privacy":
      return renderPrivacy();
    default:
      return renderToday();
  }
}

function updateOnline() {
  let bar = document.getElementById("offlineBar");
  const pending = pendingCount();
  if (!navigator.onLine) {
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "offlineBar";
      bar.className = "offline-bar";
      document.body.appendChild(bar);
    }
    bar.textContent = pending
      ? `离线中：${pending} 条记录待同步，联网后自动补上。`
      : "现在是离线状态：已打开的页面还能看，作答会先存本机。";
    return;
  }
  if (!bar) return;
  if (pending) {
    bar.textContent = `正在同步 ${pending} 条离线记录…`;
    flushQueue().then(() => {
      if (!pendingCount()) document.getElementById("offlineBar")?.remove();
    });
    return;
  }
  bar.remove();
}

window.addEventListener("online", updateOnline);
window.addEventListener("offline", updateOnline);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") flushQueue();
});
window.addEventListener("hashchange", router);

if (navigator.serviceWorker && navigator.serviceWorker.register) {
  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("/sw.js")
      .then((reg) => {
        reg.update?.();
        // 新版本接管后自动刷新一次，避免用户一直看着旧缓存的界面
        navigator.serviceWorker.addEventListener("controllerchange", () => {
          if (sessionStorage.getItem("starsproud.sw-reloaded")) return;
          sessionStorage.setItem("starsproud.sw-reloaded", "1");
          location.reload();
        });
      })
      .catch(() => {
        /* 预览环境/非安全上下文可能禁用 SW，不影响功能 */
      });
  });
}

/* 出错不要静默失败：把错误显示在页面上，而不是让按钮「点了没反应」 */
function showFatal(message) {
  if (document.getElementById("fatalBar")) return;
  const bar = document.createElement("div");
  bar.id = "fatalBar";
  bar.className = "fatal-bar";
  bar.innerHTML = `<span>页面遇到一点问题：${esc(message.slice(0, 120))}</span><button id="fatalReload">重新加载</button>`;
  document.body.appendChild(bar);
  bar.querySelector("#fatalReload").onclick = () => location.reload();
}
window.addEventListener("error", (e) => showFatal(e.message || "脚本错误"));
window.addEventListener("unhandledrejection", (e) => showFatal(String((e.reason && e.reason.message) || e.reason || "请求失败")));

loadStore();
// /admin 这类深链接来自「家长控制台」的直觉输入：直接进家长区
if (/^\/admin\/?$/i.test(location.pathname) && !location.hash) {
  location.replace(`${location.pathname}#/parent`);
}
guardOverlay();
updateOnline();
checkPronounceStatus();
flushQueue();
router();
