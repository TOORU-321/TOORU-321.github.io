/* =====================================================================
   期間限定キャンペーンのポップアップ
   ---------------------------------------------------------------------
   キャンペーンの期間中だけ、コラムとアプリに専用のポップアップを出す。
   期間が終われば、何もしなくても出なくなる（日本時間で判定）。

   読みこみ：このファイルを直接ページに書かなくてよい。
     ・コラム … /optin-popup.js が読みこむ（期間中は、いつもの追従ポップアップを休ませる）
     ・アプリ … /news-popup.js が読みこむ（ログインして、お知らせなどを閉じたあとに出す）

   次のキャンペーンのときは、下の CAMPAIGNS に1つ足すだけ。

   ★出かた
     ・コラム … 20秒たつ／半分までスクロール／画面の上へマウスが出る、のどれか
     ・アプリ … ログインして中に入り、ほかの案内（お知らせ・色えらび等）が全部閉じたあと
     ・閉じたら snoozeDays 日は出さない。ただし最終日は、別わくでもう一度だけ出す

   ★数の見かた（GA4 のイベント。コラムの追従ポップアップと同じ名前の付け方）
       popup_show_nenmatsu / popup_go_nenmatsu / popup_close_nenmatsu

   ★確認用：URLの最後に ?camp=nenmatsu（最終日の見た目は ?camp=nenmatsu-last）を付けると、
     期間の外でも、閉じたあとでも、すぐ出る。このときは数を数えない。
   ===================================================================== */
(function () {
  "use strict";
  if (window.LMCamp) return;

  var CAMPAIGNS = [
    {
      id: "nenmatsu",
      start:   "2026-12-28T20:00:00+09:00",   // 12/27 とーるさん「明日送ろうかな」＝ポップアップはメールと同じ 12/28 20:00 から（割引そのものは 12/26 20:00 から）
      end:     "2027-01-03T23:59:59+09:00",
      lastDay: "2027-01-03T00:00:00+09:00",   // ここからは「最終日」の見た目
      href: "/nenmatsu-campaign",
      tag: "年末年始キャンペーン",
      title: "来年の土台は、<br>この休みに。",
      lastTag: "年末年始キャンペーン｜本日まで",
      lastTitle: "今日の23:59で、<br>終わります。",
      items: [
        // ★価格はここに書かない（12/24 とーる：ポップアップでは価格を出さず、くわしくはLPで）
        { badge: "いちばん人気", name: "ファネル設計完全マスター講座" },
        { badge: "土台から整えたい方へ", name: "はじめてシリーズ 4講座" }
      ],
      lead: "この2つが、期間限定の特別価格になっています。",
      until: "1月3日（日）23:59まで",
      btn: "詳細はこちら",
      later: "あとで",
      snoozeDays: 3
    }
  ];

  var LOCAL = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
  var IN_APP = location.pathname.indexOf("/app") === 0;

  // ---- どのキャンペーンか -------------------------------------------
  var C = null, phase = "main", forced = false;
  try {
    var fm = /[?&]camp=([a-z0-9]+?)(-last)?(?:&|$)/.exec(location.search);
    if (fm) for (var i = 0; i < CAMPAIGNS.length; i++) if (CAMPAIGNS[i].id === fm[1]) {
      C = CAMPAIGNS[i]; forced = true; phase = fm[2] ? "last" : "main";
    }
  } catch (e) {}
  if (!C) {
    var now = Date.now();
    for (var j = 0; j < CAMPAIGNS.length; j++) {
      var c = CAMPAIGNS[j];
      if (now >= Date.parse(c.start) && now <= Date.parse(c.end)) {
        C = c; phase = (c.lastDay && now >= Date.parse(c.lastDay)) ? "last" : "main"; break;
      }
    }
  }

  var API = window.LMCamp = {
    active: function () { return !!C; },   // 期間中か（コラムの追従ポップアップは、これを見て休む）
    shown: false                           // このページで出したか（お知らせのポップアップは、これを見て控える）
  };
  if (!C) return;

  // ---- 再表示の抑制 -------------------------------------------------
  var KEY = "lmcamp_" + C.id + "_" + phase;
  function snoozed() {
    if (forced) return false;
    try { var v = localStorage.getItem(KEY); return !!(v && Number(v) > Date.now()); } catch (e) { return false; }
  }
  function snooze() {
    if (forced) return;
    try { localStorage.setItem(KEY, String(Date.now() + C.snoozeDays * 864e5)); } catch (e) {}
  }
  if (snoozed()) return;

  function track(what) {
    if (forced) return;
    try { if (typeof window.gtag === "function") window.gtag("event", "popup_" + what + "_" + C.id); } catch (e) {}
  }

  // ---- 残り時間 -----------------------------------------------------
  function remain() {
    var ms = Date.parse(C.end) - Date.now();
    if (ms <= 0) return "";
    var min = Math.floor(ms / 6e4), d = Math.floor(min / 1440), h = Math.floor((min % 1440) / 60), mi = min % 60;
    if (d >= 1) return "あと" + d + "日と" + h + "時間";
    if (h >= 1) return "あと" + h + "時間" + mi + "分";
    return "あと" + mi + "分";
  }

  // ---- 見た目（ほかと衝突しないよう cmp- 接頭辞）---------------------
  var css = ''
    + '.cmp-ov{position:fixed;inset:0;z-index:99999;display:flex;padding:16px;background:rgba(8,7,5,.76);'
    + 'backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);opacity:0;transition:opacity .5s ease;'
    + 'overflow-y:auto;-webkit-overflow-scrolling:touch;}'
    + '.cmp-ov.on{opacity:1;}'
    + '.cmp-card{position:relative;margin:auto;width:100%;max-width:410px;box-sizing:border-box;padding:34px 26px 22px;'
    + 'background:radial-gradient(120% 70% at 50% 0%,#241d10 0%,#14120e 62%);color:#f2eede;text-align:center;'
    + 'border:1px solid rgba(227,195,129,.34);border-radius:18px;box-shadow:0 28px 70px rgba(0,0,0,.62);'
    + 'opacity:0;transform:translateY(30px) scale(.94);transition:transform .65s cubic-bezier(.16,.86,.4,1),opacity .5s ease;'
    + 'font-family:-apple-system,BlinkMacSystemFont,"Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif;}'
    + '.cmp-ov.on .cmp-card{opacity:1;transform:none;}'
    + '.cmp-card:before{content:"";position:absolute;left:22px;right:22px;top:0;height:2px;'
    + 'background:linear-gradient(90deg,transparent,#e3c381,transparent);}'
    + '.cmp-close{position:absolute;top:10px;right:10px;width:34px;height:34px;border:0;border-radius:50%;'
    + 'background:rgba(255,255,255,.06);color:#d9d2c0;font-size:21px;line-height:1;cursor:pointer;}'
    + '.cmp-close:hover{background:rgba(255,255,255,.12);color:#fff;}'
    + '.cmp-tag{display:inline-block;margin:0 0 14px;padding:5px 14px;border:1px solid rgba(227,195,129,.5);border-radius:999px;'
    + 'font-size:11.5px;letter-spacing:.16em;color:#e3c381;font-weight:700;}'
    + '.cmp-title{margin:0 0 20px;font-family:"Shippori Mincho","Hiragino Mincho ProN","Yu Mincho",serif;'
    + 'font-size:26px;line-height:1.5;font-weight:600;letter-spacing:.04em;color:#f7f1e1;}'
    + '.cmp-item{margin:0 0 10px;padding:14px 14px 15px;border:1px solid rgba(227,195,129,.2);border-radius:13px;'
    + 'background:rgba(255,255,255,.03);}'
    + '.cmp-badge{margin:0 0 5px;font-size:10.5px;letter-spacing:.14em;color:#c9a961;font-weight:700;}'
    + '.cmp-name{margin:0;font-family:"Shippori Mincho","Hiragino Mincho ProN","Yu Mincho",serif;font-size:17px;line-height:1.55;'
    + 'font-weight:600;letter-spacing:.03em;color:#f4ead0;}'
    + '.cmp-lead{margin:16px 0 0;font-size:13.5px;line-height:1.8;color:#d9d2c0;}'
    + '.cmp-until{margin:8px 0 16px;font-size:12.5px;line-height:1.7;color:#c9c3b4;}'
    + '.cmp-until b{color:#e3c381;font-weight:700;margin-left:8px;white-space:nowrap;}'
    + '.cmp-btn{display:flex;align-items:center;justify-content:center;gap:9px;width:100%;box-sizing:border-box;min-height:54px;'
    + 'padding:14px;border-radius:12px;background:linear-gradient(135deg,#ecd49a,#c9a961);color:#241a06;font-size:15.5px;'
    + 'font-weight:800;letter-spacing:.04em;text-decoration:none;transition:filter .2s,transform .2s;}'
    + '.cmp-btn:hover{filter:brightness(1.06);transform:translateY(-1px);}'
    + '.cmp-later{display:block;width:100%;margin:8px 0 0;padding:9px;border:0;background:none;color:#8f8a7e;font-size:12.5px;'
    + 'cursor:pointer;font-family:inherit;}'
    + '.cmp-later:hover{color:#c9c3b4;}'
    + '@media(max-width:480px){.cmp-card{padding:32px 18px 18px;}.cmp-title{font-size:23px;}}'
    + '@media(max-height:640px){.cmp-card{padding:28px 18px 14px;}.cmp-tag{margin-bottom:10px;}'
    + '.cmp-title{font-size:21px;margin-bottom:14px;}.cmp-item{padding:10px 12px 9px;margin-bottom:8px;}'
    + '.cmp-name{font-size:15.5px;}.cmp-lead{margin-top:10px;}.cmp-until{margin:6px 0 10px;}.cmp-btn{min-height:48px;padding:11px;}}'
    + '@media(prefers-reduced-motion:reduce){.cmp-ov,.cmp-card{transition-duration:.01s;}}';

  var items = '';
  for (var k = 0; k < C.items.length; k++) {
    var it = C.items[k];
    items += '<div class="cmp-item">'
      + (it.badge ? '<p class="cmp-badge">' + it.badge + '</p>' : '')
      + '<p class="cmp-name">' + it.name + '</p>'
      + '</div>';
  }
  var last = phase === "last";
  var href = C.href + (LOCAL ? ".html" : "");
  var html = ''
    + '<div class="cmp-card" role="dialog" aria-modal="true" aria-label="' + C.tag + 'のご案内">'
    +   '<button class="cmp-close" type="button" aria-label="閉じる">&times;</button>'
    +   '<p class="cmp-tag">' + (last ? C.lastTag : C.tag) + '</p>'
    +   '<h2 class="cmp-title">' + (last ? C.lastTitle : C.title) + '</h2>'
    +   items
    +   (C.lead ? '<p class="cmp-lead">' + C.lead + '</p>' : '')
    +   '<p class="cmp-until">' + C.until + '<b data-remain></b></p>'
    +   '<a class="cmp-btn" href="' + href + '"' + (IN_APP ? '' : ' target="_blank" rel="noopener"') + '>'
    +     C.btn + '<span aria-hidden="true">&rarr;</span></a>'
    +   '<button class="cmp-later" type="button">' + C.later + '</button>'
    + '</div>';

  var ov = document.createElement("div");
  ov.className = "cmp-ov";
  ov.setAttribute("data-camp", C.id);
  ov.innerHTML = html;

  var shown = false, done = false, tick = null;
  function paintRemain() { var el = ov.querySelector("[data-remain]"); if (el) el.textContent = remain(); }

  function open() {
    if (shown) return;
    // ほかのポップアップが出ていたら、ゆずる（少しして、もう一度ためす）
    if (document.querySelector(".nsp-ov,.jnp-ov,.kmo-overlay")) { setTimeout(open, 4000); return; }
    shown = true; API.shown = true;
    unbind();
    var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
    paintRemain();
    document.body.appendChild(ov);
    void ov.offsetWidth;
    requestAnimationFrame(function () { requestAnimationFrame(function () { ov.classList.add("on"); }); });
    setTimeout(function () { ov.classList.add("on"); }, 160);   // 裏で開いたタブでは上が動かないので、念のため
    tick = setInterval(paintRemain, 30000);
    track("show");
  }
  function close() {
    ov.classList.remove("on");
    snooze();
    if (!done) track("close");
    if (tick) { clearInterval(tick); tick = null; }
    setTimeout(function () { if (ov.parentNode) ov.parentNode.removeChild(ov); }, 380);
  }
  ov.addEventListener("click", function (e) {
    if (e.target === ov || e.target.classList.contains("cmp-close") || e.target.classList.contains("cmp-later")) close();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && shown && ov.parentNode) close(); });
  ov.querySelector(".cmp-btn").addEventListener("click", function () {
    if (!done) { done = true; track("go"); }
    snooze();
    if (IN_APP) return;                       // アプリは同じ画面で進む
    setTimeout(close, 200);                   // コラムは別タブで開くので、こちらは閉じておく
  });

  // ---- 出すタイミング -----------------------------------------------
  var timer = null, poll = null;
  function onScroll() {
    var y = window.pageYOffset || document.documentElement.scrollTop;
    var h = document.documentElement.scrollHeight - window.innerHeight;
    if (h > 0 && (y / h) * 100 >= 50) open();
  }
  function onExit(e) { if (e.clientY <= 0) open(); }
  function unbind() {
    if (timer) clearTimeout(timer);
    if (poll) clearInterval(poll);
    window.removeEventListener("scroll", onScroll);
    document.removeEventListener("mouseout", onExit);
  }

  if (!IN_APP) {
    // コラムなど：いつもの追従ポップアップと同じ出かた
    timer = setTimeout(open, (forced ? 0.6 : 20) * 1000);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("mouseout", onExit);
    return;
  }

  // アプリ：ログインして中に入り、ほかの案内が全部閉じたら出す
  var APP_MODALS = ["introOverlay", "newsModal", "themeModal", "addHomeModal", "loginModal", "regModal",
                    "legalModal", "columnsModal", "columnChooser"];
  function appBusy() {
    var lib = document.getElementById("library");
    if (!lib || lib.hidden) return true;                               // まだ入口の画面（ログイン前）
    try { var s = JSON.parse(localStorage.getItem("lmine_member") || "null"); if (s && s.tokenMode) return true; } catch (e) {}
    try { if (typeof window.LMQuiet === "function" && window.LMQuiet()) return true; } catch (e) {}   // 診断の動画を見ているあいだ
    for (var n = 0; n < APP_MODALS.length; n++) {
      var el = document.getElementById(APP_MODALS[n]);
      if (el && !el.hidden) return true;
    }
    return !!document.querySelector(".offer-modal.show,.nsp-ov,.jnp-ov,.ps-modal:not([hidden]),.sc-modal:not([hidden])");
  }
  var free = 0, tries = 0;
  poll = setInterval(function () {
    if (++tries > 2600) { clearInterval(poll); return; }               // 30分たっても出せなければ、あきらめる
    free = appBusy() ? 0 : free + 1;
    if (free >= 2) open();                                             // 2回つづけて空いていたら（約1.4秒）
  }, 700);
})();
