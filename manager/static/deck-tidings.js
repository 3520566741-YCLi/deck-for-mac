/* 设置 →「Tidings（手机资讯）」（12-07，方案 A：默认和 Deck 装在同一台 Mac 上，可搬到 24 小时主机）。
   后端 manager/tidings_setup.py（/api/tools/tidings/status、/api/tools/tidings/act）。这里只负责画和点。
   - 没装：一个「安装」按钮（install.sh --mode mac，后台低优先级），可选「插电时不让 Mac 睡」；
   - 装在本机：按顺序列出还差哪一步（后台服务 / 手机能连上 / DeepSeek / 开始推送 / 共用记忆），每步一个按钮；然后「手机扫码」；
   - 装在 24 小时主机（记忆同步已配对）：显示主机地址，「手机扫码」向主机要一次性登录票。
   皮肤：沿用设置「助手」那套 .group / .as-row / .as-chip / .btn，新拟态和液态玻璃各自的样式已在 dashboard.html 里。 */
(function () {
  "use strict";
  var H = window.DeckHost;
  if (!H) return;
  var esc = H.esc, $ = H.$;
  var S = { st: null, busy: "", err: "", qr: null, awake: false, arm: 0, timer: null };

  // 英文界面（设置 → 语言）：这一块的文案
  if (window.DeckLang && DeckLang.add) {
    DeckLang.add({
      "Tidings（手机资讯）": "Tidings (news on your phone)", "正在检查…": "Checking…",
      "后台服务": "Background service", "在运行。Mac 睡着时暂停，醒来后把错过的大事合成一条推送。": "Running. It pauses while the Mac sleeps; on wake, the big stories you missed arrive as one push.",
      "网页在运行，抓取刚启动或卡住了，稍等一分钟。": "The web page is up; fetching just started or is stuck. Give it a minute.",
      "没在运行。可以点「重新安装」修复。": "Not running. Tap “Reinstall” to fix it.", "运行中": "Running", "启动中": "Starting", "没运行": "Stopped", "重新安装": "Reinstall",
      "手机能连上": "Phone can connect", "手机在外面也能打开：": "Opens from anywhere: ", "已连通": "Connected",
      "Mac 和 iPhone 都装 Tailscale（免费，App Store 搜 Tailscale）并登录同一个账号，手机在外面也能安全打开，网页推送也需要它给的 HTTPS。": "Install Tailscale (free, search the App Store) on both the Mac and the iPhone and sign in to the same account. The phone can then open Tidings safely from anywhere, and web push gets the HTTPS it needs.",
      "装好了": "Done", "Tailscale 已装但没登录：点菜单栏的 Tailscale 图标登录。iPhone 上也登录同一个账号。": "Tailscale is installed but signed out: sign in from its menu-bar icon, and with the same account on the iPhone.",
      "登录好了": "Signed in", "开启 HTTPS": "Turn on HTTPS",
      "DeepSeek（打分、简报、问 Vesper）": "DeepSeek (scoring, briefings, Ask Vesper)", "已填好。每天大约几毛钱，设置页能看用量。": "Set. Usually a few cents a day; usage is shown in Tidings settings.",
      "不填也能用（只按关键词打分，没有简报和聊天）。可以直接用 Deck 里那把 key。": "Optional (without it: keyword scoring only, no briefings or chat). You can reuse Deck's key.",
      "已填": "Set", "用 Deck 的 key": "Use Deck's key", "推送": "Push",
      "现在是试运行：只记日志不推送。确认没问题就开始推送。": "Dry run: it logs but doesn't push. Start pushing when you're happy.",
      "已开始推送。只推大事，夜里 22:30–07:00 勿扰。": "Pushing. Big stories only; quiet 22:30–07:00.", "开始推送": "Start pushing", "推送中": "Pushing",
      "和 Deck 共用 Vesper 的记忆": "Share Vesper's memory with Deck", "已连上：手机上对 Vesper 说的，Mac 上的 Vesper 也知道。": "Linked: what you tell Vesper on the phone, Vesper on the Mac knows too.",
      "连上后两边的 Vesper 共用记忆，手机收藏也会出现在 Deck 的资讯页。": "Once linked, both Vespers share memory and phone saves show up in Deck's News tab.", "已连上": "Linked", "连上": "Link",
      "用 iPhone 相机扫这个码": "Scan this with the iPhone camera", "Safari 打开就已登录": "Safari opens already signed in", "点「分享」→「添加到主屏幕」": "Tap Share → Add to Home Screen",
      "从主屏幕打开，点「开启通知」": "Open it from the Home Screen and tap “Turn on notifications”", "这个码过期了，再点一次「换一个码」。": "This code has expired. Tap “New code”.",
      "换一个码": "New code", "手机扫码": "Phone sign-in", "给 iPhone 出一个登录二维码。换手机、家人用都从这里扫。": "Show a sign-in QR code for the iPhone. Use it again for a new phone or family.",
      "先把上面的步骤做完。": "Finish the steps above first.", "显示二维码": "Show QR code", "正在停用…": "Turning off…", "正在安装 Tidings…": "Installing Tidings…",
      "在后台慢慢装，不影响 Deck 和别的软件。大约 1～3 分钟。": "Installing quietly in the background without slowing Deck or other apps. About 1–3 minutes.", "进行中": "Working",
      "想要全天准点（Mac 合盖也推）：以后买了 24 小时小主机、NAS 或云服务器，用": "Want pushes around the clock, lid closed too? Later, on an always-on home server, NAS or cloud server, use",
      "一键搬过去，见 Tidings 说明。": "to move everything over; see the Tidings guide.", "停用": "Turn off", "再点一次确认停用": "Tap again to turn off",
      "装在 24 小时主机上": "Running on an always-on machine", "还没同步成功：去手机 Tidings「设置 → Vesper 的记忆」里点允许。": "Not synced yet: approve this Mac in Tidings on the phone, Settings → Vesper's memory.",
      "等允许": "Waiting", "在这台 Mac 上装 Tidings": "Install Tidings on this Mac",
      "重要的股票和加密货币快讯推到 iPhone，每天 07:30 / 12:30 / 21:00 三期简报，Vesper 和 Deck 共用记忆。装在这台 Mac 上最省事；Mac 睡着时不推，醒来补一条。": "Important stock and crypto news pushed to your iPhone, briefings at 07:30 / 12:30 / 21:00, and Vesper shares memory with Deck. Installing on this Mac is simplest; no pushes while it sleeps, one catch-up push on wake.",
      "安装": "Install", "插着电时不让 Mac 自动睡眠": "Keep the Mac awake on power", "推送更准点。只在插电时生效，屏幕照常熄灭；合上盖子还是会睡。": "More punctual pushes. Only on power; the screen still turns off, and closing the lid still sleeps.",
      "Tidings 装在一台 24 小时开着的机器上，然后在那台机器的说明里用记忆同步和 Deck 配对，配好后这里会显示状态和手机扫码。": "Install Tidings on an always-on machine, then pair it with Deck through memory sync (see its guide). Its status and phone sign-in will show up here.",
      "需要 Python 3.10 以上（macOS 自带的太旧）。打开「终端」运行": "Needs Python 3.10 or newer (the one built into macOS is too old). In Terminal run", "，或到 python.org 下载安装包，装好再点一次。": ", or get the installer from python.org, then tap again.",
      "先在这台 Mac 和 iPhone 上都装 Tailscale（免费，App Store 搜 Tailscale），登录同一个账号，再回来点一次。": "Install Tailscale (free, App Store) on this Mac and the iPhone, sign in to the same account, then tap again.",
      "手机还连不上：先完成上面「手机能连上」这一步。": "The phone can't connect yet: finish “Phone can connect” above first.",
      "开始安装了": "Installing", "已停用，数据都留着": "Turned off; your data is kept", "HTTPS 开好了": "HTTPS is on", "已填好 DeepSeek key": "DeepSeek key set", "开始推送了": "Pushing now", "已和 Deck 共用记忆": "Memory shared with Deck", "好了": "Done",
    });
    if (DeckLang.rule) {
      DeckLang.rule(/^Tailscale 已登录（(.+)），还差一步：给 Tidings 开 HTTPS。$/, "Tailscale is signed in ($1). One step left: turn on HTTPS for Tidings.");
      DeckLang.rule(/^这个码 (\d+) 分钟内有效，只能用一次。$/, "Valid for $1 min, works once.");
      DeckLang.rule(/^上次安装没成功（(-?\d+)），最后几行：$/, "The last install failed ($1). Last lines:");
      DeckLang.rule(/^记忆同步正常，最近一次 (.*)$/, function (m, t) { return "Memory sync OK, last " + (DeckLang.t ? DeckLang.t(t) : t); });
    }
  }

  function call(op, body, cb) {
    H.post("/api/tools/tidings/" + op, body || {}, function (code, r) { cb(code === 200 && r ? r : { error: code ? "出错了（" + code + "）" : "Deck 服务没响应" }); });
  }
  function load(cb) { call("status", {}, function (r) { if (!r.error) S.st = r; if (cb) cb(); }); }

  function chip(ok, yes, no) { return '<span class="as-chip' + (ok ? " ok" : "") + '">' + (ok ? yes : no) + "</span>"; }
  function btn(t, label, cls, extra) {
    return '<button class="btn sm ' + (cls || "") + '" data-press data-td="' + t + '"' + (S.busy ? " disabled" : "") + (extra || "") + ">" + label + "</button>";
  }
  function row(title, sub, right) {
    return '<div class="as-row"><span class="as-t"><span class="as-tt">' + title + "</span>" + (sub ? "<small>" + sub + "</small>" : "") + "</span>" + (right || "") + "</div>";
  }
  var ERR = {
    need_python: "需要 Python 3.10 以上（macOS 自带的太旧）。打开「终端」运行 <span class=\"td-code\">brew install python@3.12</span>，或到 python.org 下载安装包，装好再点一次。",
    need_tailscale: "先在这台 Mac 和 iPhone 上都装 Tailscale（免费，App Store 搜 Tailscale），登录同一个账号，再回来点一次。",
    need_https: "手机还连不上：先完成上面「手机能连上」这一步。",
  };
  function errText(e) { return ERR[e] || esc(e || ""); }

  function stepsLocal(st) {
    var L = st.local, ts = st.tailscale, h = "";
    h += row("后台服务", L.web && L.engine ? "在运行。Mac 睡着时暂停，醒来后把错过的大事合成一条推送。" : L.web ? "网页在运行，抓取刚启动或卡住了，稍等一分钟。" : "没在运行。可以点「重新安装」修复。",
             chip(L.web && L.engine, "运行中", L.web ? "启动中" : "没运行") + (L.web ? "" : btn("install", "重新安装")));
    var phoneOk = !!st.https, sub, right;
    if (phoneOk) { sub = "手机在外面也能打开：" + '<span class="td-code">' + esc(st.https) + "</span>"; right = chip(true, "已连通", ""); }
    else if (!ts.found) { sub = "Mac 和 iPhone 都装 Tailscale（免费，App Store 搜 Tailscale）并登录同一个账号，手机在外面也能安全打开，网页推送也需要它给的 HTTPS。"; right = btn("recheck", "装好了"); }
    else if (!ts.running) { sub = "Tailscale 已装但没登录：点菜单栏的 Tailscale 图标登录。iPhone 上也登录同一个账号。"; right = btn("recheck", "登录好了"); }
    else { sub = "Tailscale 已登录（" + esc(ts.dns) + "），还差一步：给 Tidings 开 HTTPS。"; right = btn("serve", "开启 HTTPS", "primary"); }
    h += row("手机能连上", sub, right);
    h += row("DeepSeek（打分、简报、问 Vesper）", L.deepseek ? "已填好。每天大约几毛钱，设置页能看用量。" : "不填也能用（只按关键词打分，没有简报和聊天）。可以直接用 Deck 里那把 key。",
             L.deepseek ? chip(true, "已填", "") : btn("key", "用 Deck 的 key"));
    h += row("推送", L.dry_run ? "现在是试运行：只记日志不推送。确认没问题就开始推送。" : "已开始推送。只推大事，夜里 22:30–07:00 勿扰。",
             L.dry_run ? btn("live", "开始推送", "primary") : chip(true, "推送中", ""));
    var paired = st.memsync.url && st.memsync.url.indexOf("http://127.0.0.1") === 0;
    h += row("和 Deck 共用 Vesper 的记忆", paired ? "已连上：手机上对 Vesper 说的，Mac 上的 Vesper 也知道。" : "连上后两边的 Vesper 共用记忆，手机收藏也会出现在 Deck 的资讯页。",
             paired ? chip(true, "已连上", "") : btn("pair", "连上"));
    return h;
  }

  function qrBlock(st) {
    var can = st.mode === "remote" || !!st.https;
    var h = '<div class="as-sec td-qr-sec">';
    if (S.qr && S.qr.url) {
      var left = Math.max(0, Math.round((S.qr.expires * 1000 - Date.now()) / 60000));
      h += '<div class="td-qr-wrap"><div id="tdQr" class="td-qr">' + (S.qr.svg || "") + "</div>" +
        '<div class="td-qr-t"><b>用 iPhone 相机扫这个码</b><ol class="td-steps"><li>Safari 打开就已登录</li><li>点「分享」→「添加到主屏幕」</li><li>从主屏幕打开，点「开启通知」</li></ol>' +
        '<small>' + (left > 0 ? "这个码 " + left + " 分钟内有效，只能用一次。" : "这个码过期了，再点一次「换一个码」。") + "</small>" +
        '<div class="as-act">' + btn("qr", "换一个码") + btn("qrclose", "收起") + "</div></div></div>";
    } else {
      h += '<div class="as-act"><span class="as-t"><span class="as-tt">手机扫码</span><small>' +
        (can ? "给 iPhone 出一个登录二维码。换手机、家人用都从这里扫。" : "先把上面的步骤做完。") + "</small></span>" +
        btn("qr", "显示二维码", can ? "primary" : "", can ? "" : " disabled") + "</div>";
    }
    return h + "</div>";
  }

  function paint() {
    var el = $("tidingsBox");
    if (!el) return;
    var st = S.st, h = '<div class="gtitle">Tidings（手机资讯）</div><div class="group as-box td-box">';
    if (!st) {
      h += row("Tidings", "正在检查…", "");
    } else if (st.job && st.job.running) {
      h += row(st.job.what === "uninstall" ? "正在停用…" : "正在安装 Tidings…", "在后台慢慢装，不影响 Deck 和别的软件。大约 1～3 分钟。", '<span class="as-chip">进行中</span>');
      if (st.job.log && st.job.log.length) h += '<div class="as-sec"><pre class="td-log">' + esc(st.job.log.slice(-6).join("\n")) + "</pre></div>";
    } else if (st.mode === "local") {
      h += stepsLocal(st) + qrBlock(st);
      h += '<div class="as-row"><span class="as-t"><small>想要全天准点（Mac 合盖也推）：以后买了 24 小时小主机、NAS 或云服务器，用 <span class="td-code">python -m radar export</span> 一键搬过去，见 Tidings 说明。</small></span>' +
        btn("uninstall", S.arm > Date.now() ? "再点一次确认停用" : "停用", S.arm > Date.now() ? "danger" : "") + "</div>";
    } else if (st.mode === "remote") {
      h += row("装在 24 小时主机上", '<span class="td-code">' + esc(st.memsync.url) + "</span><br>" +
               (st.memsync.ok ? "记忆同步正常，最近一次 " + esc(H.ago ? H.ago(st.memsync.last_ok * 1000) : "") : "还没同步成功：去手机 Tidings「设置 → Vesper 的记忆」里点允许。"),
               chip(st.memsync.ok, "已连上", "等允许"));
      h += qrBlock(st);
    } else if (st.local.available) {
      h += row("在这台 Mac 上装 Tidings",
               "重要的股票和加密货币快讯推到 iPhone，每天 07:30 / 12:30 / 21:00 三期简报，Vesper 和 Deck 共用记忆。装在这台 Mac 上最省事；Mac 睡着时不推，醒来补一条。",
               btn("install", "安装", "primary"));
      h += '<div class="as-row"><span class="as-t"><span class="as-tt">插着电时不让 Mac 自动睡眠</span><small>推送更准点。只在插电时生效，屏幕照常熄灭；合上盖子还是会睡。</small></span>' +
        '<button class="switch" role="switch" data-td="awake" aria-checked="' + S.awake + '" aria-label="插电时不让 Mac 睡眠"></button></div>';
      if (st.job && st.job.rc) h += '<div class="as-sec"><p class="note warn">上次安装没成功（' + st.job.rc + '），最后几行：</p><pre class="td-log">' + esc((st.job.log || []).slice(-6).join("\n")) + "</pre></div>";
    } else {
      h += row("Tidings", "Tidings 装在一台 24 小时开着的机器上，然后在那台机器的说明里用记忆同步和 Deck 配对，配好后这里会显示状态和手机扫码。", "");
    }
    if (S.err) h += '<div class="as-sec"><p class="note warn as-err">' + errText(S.err) + "</p></div>";
    el.innerHTML = h + "</div>";
    if (S.qr && S.qr.url && !S.qr.svg) drawQr(S.qr.url);
  }

  function drawQr(text) {
    function go() {
      try {
        var q = window.qrcode(0, "M"); q.addData(text); q.make();
        var el = $("tdQr"); if (el) el.innerHTML = q.createSvgTag({ cellSize: 4, margin: 0, scalable: true });
      } catch (e) { /* 画不出来时下面还有文字步骤 */ }
    }
    if (window.qrcode) return go();
    var s = document.createElement("script");
    s.src = "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/qrcode.min.js";   // 和「iPad 访问」同一个
    s.onload = go; document.head.appendChild(s);
  }

  function poll() {
    clearTimeout(S.timer);
    if (!$("tidingsBox")) return;
    load(function () {
      paint();
      var fast = S.st && S.st.job && S.st.job.running;
      S.timer = setTimeout(poll, fast ? 2000 : 15000);
    });
  }

  function act(t) {
    S.err = "";
    if (t === "awake") { S.awake = !S.awake; return paint(); }
    if (t === "recheck") return poll();
    if (t === "qrclose") { S.qr = null; return paint(); }
    if (t === "uninstall" && !(S.arm > Date.now())) { S.arm = Date.now() + 4000; paint(); return setTimeout(paint, 4100); }
    S.busy = t; paint();
    call("act", { op: t === "qr" ? "qr" : t, awake: S.awake }, function (r) {
      S.busy = "";
      if (r.error) S.err = r.error;
      else if (t === "qr") S.qr = r;
      else if (H.toast) H.toast({ install: "开始安装了", uninstall: "已停用，数据都留着", serve: "HTTPS 开好了", key: "已填好 DeepSeek key",
                                  live: "开始推送了", pair: "已和 Deck 共用记忆" }[t] || "好了");
      poll();
    });
  }

  document.addEventListener("click", function (e) {
    var el = e.target.closest && e.target.closest("[data-td]");
    if (!el || el.disabled || !$("tidingsBox") || !$("tidingsBox").contains(el)) return;
    e.preventDefault(); e.stopPropagation();
    act(el.getAttribute("data-td"));
  });

  function box() { paint(); poll(); }
  // Vesper 也能看状态、出二维码（vesper_tools.py 里的 tidings_status / tidings_qr 调同一个后端）
  function show(qr) { if (qr && qr.url) S.qr = qr; paint(); poll(); }
  window.DeckTidings = { box: box, refresh: poll, show: show };
})();
