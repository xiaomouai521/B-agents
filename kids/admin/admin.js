/* 星芽英语 · 运营后台（无依赖单页）
   目标：一个人能完成 客服补偿 / 看数据 / 发兑换码 / 调模型 四件事。 */
(() => {
  const API = "/api/v1/admin";
  const app = document.getElementById("app");
  const store = { token: sessionStorage.getItem("starsprout.admin") || null, tab: "overview", family: null, codes: [] };

  const $ = (s, r = document) => r.querySelector(s);
  const esc = (v = "") =>
    String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const yuan = (cents) => {
    const v = Number(cents || 0) / 100;
    return "¥" + v.toLocaleString("zh-CN", { minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2 });
  };
  const day = (iso) => (iso ? String(iso).slice(0, 10) : "—");

  function toast(msg) {
    document.querySelectorAll(".toast").forEach((t) => t.remove());
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2200);
  }

  async function api(path, { method = "GET", body } = {}) {
    const hadToken = Boolean(store.token);
    const headers = { "Content-Type": "application/json" };
    if (store.token) {
      headers.Authorization = `Bearer ${store.token}`;
      headers["X-StarSprout-Token"] = store.token;
    }
    const url = `${API}${path}` + (store.token ? `${path.includes("?") ? "&" : "?"}t=${encodeURIComponent(store.token)}` : "");
    const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data.detail;
      const message = typeof detail === "string" ? detail : detail?.message || "请求失败";
      // 只有「带着令牌还被拒」才算过期；登录时的 401 是密码错
      if ((res.status === 401 || res.status === 403) && hadToken) {
        store.token = null;
        sessionStorage.removeItem("starsprout.admin");
        renderLogin("登录已过期，请重新输入后台密码");
        throw new Error("需要重新登录");
      }
      throw new Error(message);
    }
    return data;
  }

  /* ------------------------------------------------------------ 登录 */
  function renderLogin(msg = "") {
    app.innerHTML = `
      <div class="login-wrap">
        <div class="login-card">
          <div class="brand"><span>🌱</span>星芽英语 · 运营后台</div>
          <h1>一个人也能运营</h1>
          <p>用户、订单、订阅、兑换码、模型配置与统计都在这里。后台不展示孩子的对话原文。</p>
          <div class="field">
            <label>后台密码</label>
            <input class="input" id="pw" type="password" placeholder="STARSPROUT_ADMIN_PASSWORD" autocomplete="current-password" />
          </div>
          <button class="btn" id="login" style="width:100%">进入后台</button>
          ${msg ? `<p class="tiny" style="color:var(--danger);margin:12px 0 0">${esc(msg)}</p>` : ""}
          <p class="tiny muted" style="margin:16px 0 0">演示默认密码 <span class="mono">starsprout-admin</span>，上线前请用环境变量覆盖。</p>
        </div>
      </div>`;
    const submit = async () => {
      try {
        const res = await api("/login", { method: "POST", body: { password: $("#pw").value } });
        store.token = res.token;
        sessionStorage.setItem("starsprout.admin", res.token);
        if (res.default_password) toast("正在使用默认密码，上线前请修改");
        render();
      } catch (err) {
        if (store.token) toast(err.message);
        else renderLogin(err.message);
      }
    };
    $("#login").onclick = submit;
    $("#pw").addEventListener("keydown", (e) => e.key === "Enter" && submit());
  }

  /* ------------------------------------------------------------ 外壳 */
  async function render() {
    if (!store.token) return renderLogin();
    app.innerHTML = `
      <div class="topbar">
        <div class="top-left">
          <div class="brand"><span>🌱</span>星芽英语</div>
          <div>
            <div class="title">运营后台</div>
            <div class="sub" id="topSub">正在加载…</div>
          </div>
        </div>
        <div class="row">
          <span class="pill" id="enginePill">引擎</span>
          <a class="btn ghost small" href="/" target="_blank" rel="noreferrer">打开孩子端</a>
          <button class="btn ghost small" id="logout">退出</button>
        </div>
      </div>
      <div class="tabs" id="tabs"></div>
      <div id="screen"></div>`;
    $("#logout").onclick = () => {
      store.token = null;
      sessionStorage.removeItem("starsprout.admin");
      renderLogin();
    };
    const tabs = [
      ["overview", "概览"],
      ["users", "用户"],
      ["orders", "订单"],
      ["codes", "兑换码"],
      ["model", "大模型与配置"],
    ];
    $("#tabs").innerHTML = tabs
      .map(([id, label]) => `<button class="tab ${store.tab === id ? "on" : ""}" data-tab="${id}">${label}</button>`)
      .join("");
    $("#tabs").addEventListener("click", (e) => {
      const b = e.target.closest("[data-tab]");
      if (!b) return;
      store.tab = b.dataset.tab;
      render();
    });
    try {
      if (store.tab === "overview") await renderOverview();
      else if (store.tab === "users") await renderUsers();
      else if (store.tab === "orders") await renderOrders();
      else if (store.tab === "codes") await renderCodes();
      else await renderModel();
    } catch (err) {
      $("#screen").innerHTML = `<div class="card"><h2>加载失败</h2><p class="hint">${esc(err.message)}</p>
        <button class="btn ghost small" onclick="location.reload()">刷新</button></div>`;
    }
  }

  function engineText(llm) {
    const online = llm && llm.effective_engine === "online";
    $("#enginePill").className = `pill ${online ? "" : "grey"}`;
    $("#enginePill").textContent = online ? `模型在线 · ${llm.model}` : "离线引擎";
  }

  /* ------------------------------------------------------------ 概览 */
  async function renderOverview() {
    const [ov, series] = await Promise.all([api("/overview"), api("/stats?days=14")]);
    engineText(ov.engine);
    $("#topSub").textContent = `家庭 ${ov.families} · 孩子 ${ov.children} · 今日活跃 ${ov.active_today} · ${day(ov.generated_at)}`;
    const max = Math.max(1, ...series.days.map((d) => d.answers));
    const kpi = (value, label, sub = "") =>
      `<div class="kpi-card"><b>${value}</b><small>${label}</small>${sub ? `<div class="delta">${sub}</div>` : ""}</div>`;
    $("#screen").innerHTML = `
      <div class="grid kpi" style="margin-bottom:16px">
        ${kpi(ov.families, "注册家庭", `近 7 天 +${ov.new_families_7d}`)}
        ${kpi(ov.children, "孩子档案")}
        ${kpi(ov.active_today, "今日活跃孩子", `7 天 ${ov.active_7d}`)}
        ${kpi(ov.answers_today, "今日作答", `累计 ${ov.answers_total}`)}
        ${kpi(yuan(ov.revenue_cents), "订阅收入（沙箱）", `${ov.orders} 笔订单 · 有效 ${ov.active_subscriptions}`)}
        ${kpi(`${ov.redeem.used}/${ov.redeem.total}`, "兑换码已用/总数")}
      </div>

      <div class="card">
        <h2>最近 14 天作答量</h2>
        <p class="hint">柱子越高表示当天孩子作答越多，空柱=没人练习。下面这一行是付费与内容侧的关键数。</p>
        <div class="chart">
          ${series.days
            .map(
              (d) =>
                `<div class="bar" title="${d.day} · ${d.answers} 次作答 · ${d.active_children} 人 · 新增 ${d.new_families} 家庭">
                   <i style="height:${Math.max(3, Math.round((d.answers / max) * 100))}%"></i>
                   <small>${d.day.slice(5)}</small>
                 </div>`
            )
            .join("")}
        </div>
      </div>

      <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr))">
        <div class="card">
          <h2>内容消费</h2>
          <div class="kv">
            <div>读物完成</div><div>${ov.readers_done} 次</div>
            <div>故事读完</div><div>${ov.stories_read} 篇次</div>
            <div>AI 生成故事</div><div>${ov.ai_stories} 篇</div>
            <div>对话轮数</div><div>${ov.chats} 轮</div>
            <div>累计学习时长</div><div>${ov.minutes_total} 分钟</div>
          </div>
        </div>
        <div class="card">
          <h2>方案分布</h2>
          <div class="kv">
            <div>免费</div><div>${ov.plans.free || 0} 个家庭</div>
            <div>Plus</div><div>${ov.plans.plus || 0} 个家庭</div>
            <div>Family</div><div>${ov.plans.family || 0} 个家庭</div>
          </div>
          <p class="tiny muted" style="margin:12px 0 0">配额只对 AI 对话、故事生成、音素评测、档案数生效；课程与读物不限次。</p>
        </div>
      </div>

      <div class="note">
        <b>数据口径</b>：全部来自本机 SQLite；收入是沙箱订单金额之和，不代表真实到账。
        后台默认不展示孩子的作答原文与对话内容，只给计数与时间。
      </div>`;
  }

  /* ------------------------------------------------------------ 用户 */
  async function renderUsers() {
    $("#topSub").textContent = "按家庭码或孩子小名搜索；点一行可改订阅或删除。";
    $("#screen").innerHTML = `
      <div class="card">
        <div class="row" style="justify-content:space-between">
          <div class="row" style="flex:1">
            <input class="input" id="q" placeholder="搜索家庭码 / 孩子小名" style="max-width:280px" />
            <button class="btn ghost" id="search">搜索</button>
          </div>
          <button class="btn ghost small" id="refresh">刷新</button>
        </div>
        <div id="list" style="margin-top:14px"><p class="muted">正在加载…</p></div>
      </div>
      <div id="detail"></div>`;
    const load = async (q = "") => {
      const data = await api(`/families?q=${encodeURIComponent(q)}&limit=50`);
      $("#list").innerHTML = data.families.length
        ? `<div class="table-wrap"><table>
            <thead><tr><th>家庭码</th><th>孩子</th><th>方案</th><th>XP</th><th>注册时间</th><th>到期</th></tr></thead>
            <tbody>${data.families
              .map(
                (f) => `<tr data-fam="${esc(f.id)}" style="cursor:pointer">
                  <td class="mono">${esc(f.code)}</td>
                  <td>${f.children}</td>
                  <td><span class="pill ${f.plan_effective === "free" ? "grey" : ""}">${esc(f.plan_effective)}</span></td>
                  <td>${f.xp}</td>
                  <td>${day(f.created_at)}</td>
                  <td>${day(f.plan_expires_at)}</td>
                </tr>`
              )
              .join("")}</tbody></table></div>
            <p class="tiny muted" style="margin:10px 0 0">共 ${data.total} 个家庭</p>`
        : `<p class="muted">没有匹配的家庭。</p>`;
    };
    $("#search").onclick = () => load($("#q").value).catch((e) => toast(e.message));
    $("#q").addEventListener("keydown", (e) => e.key === "Enter" && load($("#q").value).catch((err) => toast(err.message)));
    $("#refresh").onclick = () => load($("#q").value).catch((e) => toast(e.message));
    $("#list").addEventListener("click", (e) => {
      const tr = e.target.closest("[data-fam]");
      if (tr) openFamily(tr.dataset.fam);
    });
    await load();
  }

  async function openFamily(id) {
    const box = $("#detail");
    box.innerHTML = `<div class="detail"><p class="muted">正在读取家庭…</p></div>`;
    const d = await api(`/families/${id}`);
    const fam = d.family;
    box.innerHTML = `
      <div class="detail">
        <div class="row" style="justify-content:space-between">
          <h3>家庭 <span class="mono">${esc(fam.code)}</span> <span class="pill ${d.plan_effective === "free" ? "grey" : ""}">${esc(d.plan_effective)}</span></h3>
          <button class="btn ghost small" id="closeDetail">关闭</button>
        </div>
        <div class="kv" style="margin:10px 0 14px">
          <div>家庭 ID</div><div class="mono">${esc(fam.id)}</div>
          <div>注册时间</div><div>${esc(fam.created_at)}</div>
          <div>订阅到期</div><div>${esc(fam.plan_expires_at || "—")}</div>
        </div>

        <h3>孩子</h3>
        ${d.children.length
          ? `<div class="table-wrap"><table><thead><tr><th>小名</th><th>年龄</th><th>级别</th><th>XP</th><th>连续</th><th>时长</th></tr></thead>
            <tbody>${d.children
              .map(
                (c) => `<tr><td>${esc(c.name)}</td><td>${c.age}</td><td>${esc(c.level_id)}</td>
                  <td>${c.xp ?? 0}</td><td>${c.streak_current ?? 0} 天</td><td>${Math.round(c.total_minutes ?? 0)} 分</td></tr>`
              )
              .join("")}</tbody></table></div>`
          : `<p class="muted">还没有孩子档案。</p>`}

        <h3 style="margin-top:16px">配额</h3>
        <div class="row">
          ${d.quotas
            .map((q) => `<span class="pill grey">${esc(q.label)} ${q.used}/${q.limit}</span>`)
            .join("")}
        </div>

        <h3 style="margin-top:16px">人工开通</h3>
        <div class="row">
          <button class="btn ghost small" data-plan="plus" data-days="30">Plus 30 天</button>
          <button class="btn ghost small" data-plan="plus" data-days="365">Plus 1 年</button>
          <button class="btn ghost small" data-plan="family" data-days="365">Family 1 年</button>
          <button class="btn ghost small" data-plan="free" data-days="0">改回免费</button>
          <button class="btn danger small" id="delFam">删除该家庭</button>
        </div>
        <p class="tiny muted" style="margin:10px 0 0">人工开通会写一条 provider=admin 的 0 元订单，方便对账。</p>
      </div>`;
    $("#closeDetail").onclick = () => (box.innerHTML = "");
    box.querySelectorAll("[data-plan]").forEach((b) => {
      b.onclick = async () => {
        try {
          await api(`/families/${id}/plan`, {
            method: "POST",
            body: { plan: b.dataset.plan, days: Number(b.dataset.days) || 365 },
          });
          toast("订阅已更新");
          openFamily(id);
        } catch (e) {
          toast(e.message);
        }
      };
    });
    $("#delFam").onclick = async () => {
      if (!confirm(`删除家庭 ${fam.code}？孩子、作答、对话、订阅会一起删除，且不可恢复。`)) return;
      if (!confirm("这是最后确认：真的要删除吗？")) return;
      try {
        await api(`/families/${id}`, { method: "DELETE" });
        toast("家庭已删除");
        box.innerHTML = "";
        render();
      } catch (e) {
        toast(e.message);
      }
    };
  }

  /* ------------------------------------------------------------ 订单 */
  async function renderOrders() {
    const d = await api("/orders?limit=100");
    $("#topSub").textContent = `共 ${d.count} 笔订单，有效订单金额 ${yuan(d.revenue_cents)}。`;
    $("#screen").innerHTML = `
      <div class="card">
        <h2>订单流水</h2>
        <p class="hint">沙箱支付：下单立即生效、不扣款；人工开通与兑换码也会记 0 元流水。</p>
        ${d.orders.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>时间</th><th>家庭码</th><th>方案</th><th>周期</th><th>金额</th><th>渠道</th><th>状态</th><th>到期</th></tr></thead>
              <tbody>${d.orders
                .map(
                  (o) => `<tr>
                    <td>${day(o.created_at)}</td>
                    <td class="mono">${esc(o.family_code || "—")}</td>
                    <td>${esc(o.plan)}</td>
                    <td>${esc(o.cycle)}</td>
                    <td>${yuan(o.amount_cents)}</td>
                    <td>${esc(o.provider)}</td>
                    <td><span class="pill ${o.status === "active" ? "" : "grey"}">${esc(o.status)}</span></td>
                    <td>${day(o.expires_at)}</td>
                  </tr>`
                )
                .join("")}</tbody></table></div>`
          : `<p class="muted">还没有订单。可以先在「用户」里人工开通，或在「兑换码」里发码。</p>`}
      </div>`;
  }

  /* ------------------------------------------------------------ 兑换码 */
  async function renderCodes() {
    const d = await api("/redeem-codes?limit=200");
    $("#topSub").textContent = `兑换码 ${d.used}/${d.total} 已使用。`;
    $("#screen").innerHTML = `
      <div class="card">
        <h2>生成兑换码</h2>
        <p class="hint">适合渠道赠送、线下活动、客服补偿。家长在孩子端「家长区 → 兑换码」输入即可生效。</p>
        <div class="row" style="align-items:flex-end">
          <div class="field" style="margin:0"><label>方案</label>
            <select class="input" id="codePlan"><option value="plus">Plus</option><option value="family">Family</option></select></div>
          <div class="field" style="margin:0;width:120px"><label>天数</label>
            <input class="input" id="codeDays" type="number" value="365" min="1" max="1095" /></div>
          <div class="field" style="margin:0;width:120px"><label>数量</label>
            <input class="input" id="codeCount" type="number" value="10" min="1" max="200" /></div>
          <div class="field" style="margin:0;flex:1;min-width:160px"><label>备注</label>
            <input class="input" id="codeNote" placeholder="例如：小红书 12 月活动" maxlength="60" /></div>
          <button class="btn" id="gen">生成</button>
        </div>
        <div id="freshCodes" style="margin-top:14px">
          ${store.lastCodes && store.lastCodes.length
            ? `<p class="tiny muted">刚生成 ${store.lastCodes.length} 个（点击复制）：</p>
               <div class="code-list">${store.lastCodes.map((c) => `<span class="code" data-copy="${esc(c)}">${esc(c)}</span>`).join("")}</div>`
            : ""}
        </div>
      </div>

      <div class="card">
        <h2>已生成</h2>
        ${d.codes.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>兑换码</th><th>方案</th><th>天数</th><th>备注</th><th>状态</th><th>生成时间</th><th></th></tr></thead>
              <tbody>${d.codes
                .map(
                  (c) => `<tr>
                    <td class="mono">${esc(c.code)}</td>
                    <td>${esc(c.plan)}</td>
                    <td>${c.days}</td>
                    <td>${esc(c.note || "—")}</td>
                    <td>${c.used_by ? `<span class="pill grey">已用 · ${esc(c.used_family_code || "")}</span>` : '<span class="pill">未使用</span>'}</td>
                    <td>${day(c.created_at)}</td>
                    <td>${c.used_by ? "" : `<button class="btn ghost small" data-revoke="${esc(c.code)}">撤销</button>`}</td>
                  </tr>`
                )
                .join("")}</tbody></table></div>`
          : `<p class="muted">还没有兑换码。</p>`}
      </div>`;
    $("#gen").onclick = async () => {
      try {
        const res = await api("/redeem-codes", {
          method: "POST",
          body: {
            plan: $("#codePlan").value,
            days: Number($("#codeDays").value) || 365,
            count: Number($("#codeCount").value) || 10,
            note: $("#codeNote").value,
          },
        });
        store.lastCodes = res.codes;
        toast(`已生成 ${res.count} 个兑换码`);
        renderCodes();
      } catch (e) {
        toast(e.message);
      }
    };
    $("#screen").addEventListener("click", async (e) => {
      const copy = e.target.closest("[data-copy]");
      if (copy) {
        navigator.clipboard?.writeText(copy.dataset.copy).then(
          () => toast("已复制 " + copy.dataset.copy),
          () => toast(copy.dataset.copy)
        );
        return;
      }
      const rev = e.target.closest("[data-revoke]");
      if (rev) {
        try {
          await api(`/redeem-codes/${rev.dataset.revoke}`, { method: "DELETE" });
          toast("已撤销");
          renderCodes();
        } catch (err) {
          toast(err.message);
        }
      }
    });
  }

  /* ------------------------------------------------------------ 模型 / 配置 */
  async function renderModel() {
    const d = await api("/config");
    $("#topSub").textContent = `引擎：${d.llm.effective_engine === "online" ? "在线模型" : "离线引擎（零密钥可用）"}`;
    $("#screen").innerHTML = `
      <div class="card">
        <h2>大模型</h2>
        <p class="hint">密钥只从环境变量读取（STARSPROUT_LLM_API_KEY），后台不显示也写不了 key——避免后台被拖库时连模型额度一起丢。</p>
        <div class="row" style="gap:10px;margin-bottom:14px">
          <span class="pill ${d.llm.effective_engine === "online" ? "" : "grey"}">${d.llm.effective_engine === "online" ? "在线" : "离线"}</span>
          <span class="pill ${d.llm.has_key ? "" : "danger"}">${d.llm.has_key ? "已配置 key" : "未配置 key"}</span>
          <span class="pill sky">${esc(d.llm.model)}</span>
          ${d.llm.key_hint ? `<span class="pill grey">${esc(d.llm.key_hint)}</span>` : ""}
        </div>
        <div class="field"><label>启用在线模型</label>
          <select class="input" id="cfg-llm_enabled">
            <option value="1" ${d.values.llm_enabled === "1" ? "selected" : ""}>开启（失败自动回落离线）</option>
            <option value="0" ${d.values.llm_enabled === "0" ? "selected" : ""}>关闭（只用离线引擎）</option>
          </select>
        </div>
        <div class="field"><label>Base URL</label>
          <input class="input" id="cfg-llm_base_url" value="${esc(d.values.llm_base_url)}" placeholder="https://api.deepseek.com/v1" />
        </div>
        <div class="field"><label>模型名称</label>
          <input class="input" id="cfg-llm_model" value="${esc(d.values.llm_model)}" placeholder="deepseek-chat" />
        </div>
        <div class="row">
          <div class="field" style="flex:1;min-width:150px"><label>超时（秒）</label>
            <input class="input" id="cfg-llm_timeout" value="${esc(d.values.llm_timeout)}" /></div>
          <div class="field" style="flex:1;min-width:150px"><label>故事长度上限（词）</label>
            <input class="input" id="cfg-story_max_words" value="${esc(d.values.story_max_words)}" /></div>
          <div class="field" style="flex:1;min-width:200px"><label>对话页家长提示语</label>
            <input class="input" id="cfg-chat_daily_note" value="${esc(d.values.chat_daily_note)}" maxlength="60" /></div>
        </div>
        <div class="row">
          <button class="btn" id="saveCfg">保存配置</button>
          <button class="btn ghost" id="testCfg">测试模型连通</button>
        </div>
        <div id="cfgResult" style="margin-top:12px"></div>
      </div>

      <div class="card">
        <h2>内容与配额（只读）</h2>
        <div class="kv">
          <div>故事库</div><div>12 篇分级故事（sprout 4 / explorer 4 / pathfinder 4），免费不限次</div>
          <div>解码读物</div><div>11 篇，按级别解锁</div>
          <div>课程</div><div>3 级 15 单元 170 项</div>
          <div>配额</div><div>Free 8 轮对话 / Plus 40 / Family 120（家庭共享）</div>
        </div>
      </div>`;
    const keys = ["llm_enabled", "llm_base_url", "llm_model", "llm_timeout", "story_max_words", "chat_daily_note"];
    $("#saveCfg").onclick = async () => {
      const values = {};
      keys.forEach((k) => (values[k] = $(`#cfg-${k}`).value));
      try {
        const res = await api("/config", { method: "PUT", body: { values } });
        engineText(res.llm);
        $("#cfgResult").innerHTML = `<div class="note">已保存。当前引擎：${res.llm.effective_engine === "online" ? "在线" : "离线（无 key 或已关闭）"}。</div>`;
        toast("配置已保存");
      } catch (e) {
        toast(e.message);
      }
    };
    $("#testCfg").onclick = async () => {
      $("#cfgResult").innerHTML = `<p class="muted">正在调用模型…</p>`;
      try {
        const res = await api("/config/test", { method: "POST" });
        $("#cfgResult").innerHTML = res.ok
          ? `<div class="note" style="background:var(--leaf-soft);border-color:#cfe6d7;color:var(--leaf-dark)">
               模型可用：生成了《${esc(res.title)}》，${res.paragraphs} 段。</div>`
          : `<div class="note">${esc(res.detail)}</div>`;
      } catch (e) {
        $("#cfgResult").innerHTML = `<div class="note">测试失败：${esc(e.message)}</div>`;
      }
    };
  }

  render();
})();
