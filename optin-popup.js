/* =====================================================================
   コラムの追従ポップアップ（何種類かをランダムに出して、数をくらべる）
   ---------------------------------------------------------------------
   使い方：各ページの </body> 直前に次の1行を入れるだけ
     <script src="/optin-popup.js" defer></script>
     （コラム記事＋一覧ページに入っている）

   ★2026-12-06 とーる指示：「固定じゃなく メルマガ、今の診断、２つの診断 って
     ランダム表示に」「どれが多かったかを確認できる」
     ・letter    ＝ 消えないマーケティング｜7日間無料レター（メール登録フォーム）
                    ※2026-09-25 まで出していたものを、文面そのままで戻した
     ・genzaichi ＝ SNS事業の現在地診断（ショートLPへ送るだけ）
                    ※2026-09-25〜12-06 に出していたものを、文面そのまま
     ・type      ＝ SNSの伝わり方タイプ診断（診断ページへ送るだけ）
                    ※文面は診断ページ（shindan-type/index.html）の公開済みの言い回し

   ★2026-12-09 とーる指示：「コラムのポップアップを今あるポップアップとランダム表示で」
     ・michi     ＝ 告知した日しか売れない方へ（「道」の入口 /michi/ へ送るだけ）
                    ※文面は入口ページ（michi/index.html）の公開済みの言い回し
     いま出しているのは、下の ON に書いた2つ（genzaichi と michi）。
     letter と type は、作ってあるが、まだ出していない（公開のOK待ち）。
     出すときは ON に名前を足すだけ。

   ★数の見かた：GA4 の「イベント」に、次の名前で出る（設定の追加なしで見られる）
       popup_show_〇〇  … 表示された回数（〇〇は letter / genzaichi / type / michi）
       popup_go_letter   … メール登録が完了した回数
       popup_go_genzaichi / popup_go_type / popup_go_michi … ボタンを押して先のページへ進んだ回数
       popup_close_〇〇  … 閉じた回数
     「進んだ回数 ÷ 表示された回数」でくらべる。
     ※letter だけ「登録完了」、ほかは「ボタンを押した」で、ゴールの重さが違う。

   ★確認用：URLの最後に ?popup=letter / ?popup=genzaichi / ?popup=type / ?popup=michi を付けると、
     その1種類がすぐ出る（「7日間出ない」も、ON も無視）。このときは数を数えない。
   ===================================================================== */
(function () {
  "use strict";

  // ---- 設定 ---------------------------------------------------------
  var CONFIG = {
    showAfterSec: 20,               // 表示までの秒数
    showAtScrollPct: 50,            // または、この割合までスクロールしたら表示
    resnoozeDays: 7,                // 閉じた／進んだ／登録した後、再表示しない日数
    // ★キーを変えてある。前の版を閉じて「7日間出ない」状態の人にも、
    //   入れ替えた直後からくらべる対象に入ってもらうため。
    storageKey: "lm_popup_abc_v1",
    letterGasUrl: "https://script.google.com/macros/s/AKfycbzoOGUIcrH4yOWYyC7MzhvqRdxZqhhh3svfshpSdd0ht2LVUcVQSWyZhJrAG10wVxBT/exec",
    letterAction: "letter_subscribe"
  };

  var VARIANTS = [
    {
      id: "letter", kind: "form", aria: "無料メール講座のご案内",
      thumb: "/assets/kmarke-letter-v2.jpg", ratio: "16/9",
      over: "無料メール講座",
      title: "消えないマーケティング",
      sub: "7日間無料レター",
      lead: "流行が変わっても効き続ける、<br>原理原則と行動経済学。<br>7日間、1通ずつお届けします。",
      list: ["なぜ“いい商品”なのに売れないのか", "人は「感情」で買い、「理屈」で言い訳する", "流行に消えない“地盤”の作り方"],
      btn: "無料で受け取る",
      note: "※ いつでも1クリックで解除できます。"
    },
    {
      id: "genzaichi", kind: "link", aria: "無料診断のご案内",
      href: "/shindan-entry/",        // 送り先はショートLP1本（診断本体のURLは配らない）
      thumb: "/shindan-entry/ogp-v1.jpg", ratio: "1200/630",
      over: "無料・約3分の診断",
      title: "頑張ることを<br>増やす前に。",
      sub: "私、どこから整えよう？",
      lead: "発信も、サービスづくりも。<br>全部が気になる今こそ、<br>最初に見直す一か所を探してみませんか。",
      list: ["全21問・5択。お客様・商品・届け方を5つの軸で", "返ってくるのは「いま、最初に整えたい一か所」", "登録不要・無料・スマホで完結"],
      btn: "無料で診断する（約3分）",
      note: "簡易結果は診断後すぐに表示。<br>詳しい結果は、LINEで友だち追加して受け取れます。"
    },
    {
      id: "type", kind: "link", aria: "無料診断のご案内",
      href: "/shindan-type/",
      thumb: "/shindan-type/img/popup.jpg", ratio: "1200/630",
      over: "無料・約1分の診断",
      title: "あなたは<br>どっちのタイプ？",
      sub: "SNSの伝わり方タイプ診断",
      lead: "うまくいっている人のやり方を真似して、<br>しっくりこなかったこと、ありませんか。<br>それ、タイプが違うだけかもしれません。",
      list: ["全10問・約1分。登録なしで結果まで", "どっち寄りか、持っている武器がわかる", "ついやってしまう遠回りも、わかります"],
      btn: "診断をはじめる",
      note: "メールアドレスの入力は、結果のあとで大丈夫です。"
    },
    {
      id: "michi", kind: "link", aria: "無料動画のご案内",
      href: "/michi/",
      thumb: "/michi/img/popup.jpg", ratio: "1200/630",
      over: "無料・15分の動画",
      title: "告知した日しか<br>売れない方へ",
      sub: "告知していない日にも売れていく「道」の考え方",
      lead: "告知したら、売れる。<br>しなかったら、売れない。<br>で、月が変わったら、またゼロから。",
      list: ["毎日、告知しなくていい理由", "仕組みが、じつは小さく作れる理由", "フォロワーが少なくても、売りこまなくても、いい理由"],
      btn: "15分の動画を見る",
      note: "メールアドレスだけ。お金は、かかりません。"
    }
  ];

  // ★いま出す種類（ここに名前があるものだけを、同じ割合でランダムに出す）
  var ON = ["genzaichi", "michi"];

  // ---- 期間限定キャンペーンのポップアップ（camp-popup.js）-------------
  // キャンペーンの期間中は、あちらが専用のポップアップを出す。こちらは下の open() で休む。
  // 期間の判定も中身も camp-popup.js 側にある（ここには日付を書かない）。2026-12-24
  try {
    if (!window.LMCamp && !document.querySelector('script[data-lmcamp]')) {
      var cs = document.createElement("script");
      cs.src = "/camp-popup.js?v=1"; cs.async = true; cs.setAttribute("data-lmcamp", "1");
      document.head.appendChild(cs);
    }
  } catch (e) {}
  function campOn() { try { return !!(window.LMCamp && window.LMCamp.active()); } catch (e) { return false; } }

  // ---- どれを出すか -------------------------------------------------
  var forced = null;
  try {
    var m = /[?&]popup=([a-z]+)/.exec(location.search);
    if (m) for (var i = 0; i < VARIANTS.length; i++) if (VARIANTS[i].id === m[1]) forced = VARIANTS[i];
  } catch (e) {}

  // ---- 再表示の抑制 -------------------------------------------------
  if (!forced) {
    try {
      var saved = localStorage.getItem(CONFIG.storageKey);
      if (saved && Number(saved) > Date.now()) return; // まだスヌーズ期間中
    } catch (e) {}
  }

  var pool = [];
  for (var j = 0; j < VARIANTS.length; j++) if (ON.indexOf(VARIANTS[j].id) >= 0) pool.push(VARIANTS[j]);
  if (!forced && !pool.length) return;
  var V = forced || pool[Math.floor(Math.random() * pool.length)];   // ON の中から、同じ割合で

  function snooze() {
    if (forced) return;
    try {
      localStorage.setItem(CONFIG.storageKey, String(Date.now() + CONFIG.resnoozeDays * 864e5));
    } catch (e) {}
  }

  // ---- 数える（GA4。確認用の ?popup= のときは数えない）---------------
  function track(what) {
    if (forced) return;
    try {
      if (typeof window.gtag === "function") window.gtag("event", "popup_" + what + "_" + V.id);
    } catch (e) {}
  }

  // ---- スタイル（他ページと衝突しないよう全て kmo- 接頭辞）----------
  var css = ''
    // ★縦に短い画面でも中身が切れないように、はみ出したらスクロールできるようにする。
    //   flexで中央寄せしたまま溢れると上が切れるので、カード側は margin:auto にする。
    + '.kmo-overlay{position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;'
    + 'padding:20px;background:rgba(10,10,12,.72);backdrop-filter:blur(3px);opacity:0;transition:opacity .5s ease;'
    + 'overflow-y:auto;-webkit-overflow-scrolling:touch;}'
    + '.kmo-overlay.kmo-show{opacity:1;}'
    + '.kmo-card{position:relative;margin:auto;width:100%;max-width:440px;background:#141416;color:#f4f4f5;'
    + 'border:1px solid rgba(255,255,255,.08);border-radius:16px;padding:30px 30px 26px;'
    + 'box-shadow:0 24px 60px rgba(0,0,0,.55);opacity:0;transform:translateY(34px) scale(.92);'
    + 'transition:transform .6s cubic-bezier(.16,.86,.4,1),opacity .5s ease;'
    + 'font-family:-apple-system,BlinkMacSystemFont,"Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif;}'
    + '.kmo-overlay.kmo-show .kmo-card{opacity:1;transform:translateY(0) scale(1);}'
    + '.kmo-thumb{display:block;width:100%;object-fit:cover;border-radius:12px;margin:0 0 20px;background:#1d1d20;}'
    + '@media(prefers-reduced-motion:reduce){.kmo-overlay,.kmo-card{transition-duration:.01s;}}'
    + '.kmo-close{position:absolute;top:12px;right:14px;width:32px;height:32px;border:0;background:rgba(18,18,20,.5);'
    + 'color:#e6e6e9;font-size:22px;line-height:1;cursor:pointer;border-radius:8px;transition:.2s;z-index:2;}'
    + '.kmo-close:hover{background:rgba(255,255,255,.06);color:#fff;}'
    + '.kmo-over{font-size:12px;letter-spacing:.18em;color:#c9a86a;font-weight:700;margin:0 0 10px;}'
    + '.kmo-title{font-size:26px;line-height:1.35;font-weight:800;margin:0 0 4px;letter-spacing:.01em;}'
    + '.kmo-sub{font-size:16px;color:#c9a86a;font-weight:700;margin:0 0 16px;}'
    + '.kmo-lead{font-size:14px;line-height:1.75;color:#c7c7cc;margin:0 0 18px;}'
    + '.kmo-list{list-style:none;margin:0 0 22px;padding:0;}'
    + '.kmo-list li{font-size:13.5px;line-height:1.6;color:#e4e4e7;padding:7px 0 7px 26px;position:relative;'
    + 'border-top:1px solid rgba(255,255,255,.06);}'
    + '.kmo-list li:before{content:"";position:absolute;left:4px;top:14px;width:7px;height:7px;border-radius:50%;background:#c9a86a;}'
    + '.kmo-form{display:flex;flex-direction:column;gap:10px;}'
    + '.kmo-input{width:100%;box-sizing:border-box;padding:13px 15px;border-radius:10px;border:1px solid rgba(255,255,255,.14);'
    + 'background:#1d1d20;color:#fff;font-size:16px;outline:none;transition:.2s;}'   // 16px＝iPhoneで入力時に拡大されない大きさ
    + '.kmo-input:focus{border-color:#c9a86a;background:#212125;}'
    + '.kmo-btn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;box-sizing:border-box;'
    + 'min-height:54px;padding:15px;border:0;border-radius:10px;cursor:pointer;font-size:15.5px;font-weight:800;'
    + 'color:#141416;background:#e9d3a0;text-decoration:none;transition:.2s;letter-spacing:.03em;font-family:inherit;}'
    + '.kmo-btn:hover{background:#f2e2bd;transform:translateY(-1px);}'
    + '.kmo-btn:disabled{opacity:.6;cursor:default;transform:none;}'
    + '.kmo-msg{font-size:13px;min-height:18px;margin:4px 2px 0;color:#c9a86a;}'
    + '.kmo-hp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0;}'
    + '.kmo-note{font-size:11.5px;line-height:1.7;color:#78787e;margin:14px 0 0;text-align:center;}'
    + '@media(max-width:480px){.kmo-card{padding:30px 22px 22px;}.kmo-title{font-size:22px;}}'
    // ★縦に短い画面（古いiPhoneなど）では写真を省いて詰める。
    //   入れたままだと、一番大事なボタンが画面の下に隠れてしまう。
    + '@media(max-height:720px){.kmo-thumb{display:none;}.kmo-card{padding:24px 22px 18px;}'
    + '.kmo-over{margin-bottom:8px;}.kmo-title{font-size:21px;}.kmo-sub{margin-bottom:12px;}'
    + '.kmo-lead{margin-bottom:12px;}.kmo-list{margin-bottom:16px;}'
    + '.kmo-list li{padding:5px 0 5px 26px;}.kmo-list li:before{top:12px;}'
    + '.kmo-note{margin-top:10px;}}';

  // ---- マークアップ -------------------------------------------------
  var li = '';
  for (var k = 0; k < V.list.length; k++) li += '<li>' + V.list[k] + '</li>';

  var action = V.kind === "form"
    ? '<form class="kmo-form" novalidate>'
      + '<input type="text" class="kmo-hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">'
      + '<input type="email" class="kmo-input" name="email" placeholder="メールアドレス" autocomplete="email" required>'
      + '<button type="submit" class="kmo-btn">' + V.btn + '</button>'
      + '</form>'
      + '<p class="kmo-msg" data-msg></p>'
    : '<a class="kmo-btn" href="' + V.href + '" target="_blank" rel="noopener">'
      + V.btn + '<span aria-hidden="true">&rarr;</span></a>';

  var html = ''
    + '<div class="kmo-card" role="dialog" aria-modal="true" aria-label="' + V.aria + '">'
    +   '<button class="kmo-close" type="button" aria-label="閉じる">&times;</button>'
    +   (V.thumb ? '<img class="kmo-thumb" style="aspect-ratio:' + V.ratio + '" src="' + V.thumb + '" alt="" onerror="this.style.display=\'none\'">' : '')
    +   '<p class="kmo-over">' + V.over + '</p>'
    +   '<h2 class="kmo-title">' + V.title + '</h2>'
    +   '<p class="kmo-sub">' + V.sub + '</p>'
    +   '<p class="kmo-lead">' + V.lead + '</p>'
    +   '<ul class="kmo-list">' + li + '</ul>'
    +   action
    +   '<p class="kmo-note">' + V.note + '</p>'
    + '</div>';

  // ---- 生成 ---------------------------------------------------------
  var styleEl = document.createElement("style");
  styleEl.textContent = css;
  document.head.appendChild(styleEl);

  var overlay = document.createElement("div");
  overlay.className = "kmo-overlay";
  overlay.setAttribute("data-popup", V.id);
  overlay.innerHTML = html;

  var shown = false, done = false;
  function open() {
    if (shown) return;
    if (!forced && campOn()) { shown = true; unbindTriggers(); return; }   // キャンペーン中は休む（数にも入れない）
    shown = true;
    document.body.appendChild(overlay);
    void overlay.offsetWidth;   // 強制リフロー：初期状態(透明・下)を確定させてからアニメを発火
    requestAnimationFrame(function () { requestAnimationFrame(function () { overlay.classList.add("kmo-show"); }); });   // ふわっと登場
    unbindTriggers();
    track("show");
  }
  function close(silent) {
    overlay.classList.remove("kmo-show");
    snooze();
    if (!silent && !done) track("close");
    setTimeout(function () { if (overlay.parentNode) overlay.parentNode.removeChild(overlay); }, 350);
  }

  // ---- 表示トリガー（時間 / スクロール / 離脱）----------------------
  var timer = setTimeout(open, (forced ? 0.6 : CONFIG.showAfterSec) * 1000);
  function onScroll() {
    var st = window.pageYOffset || document.documentElement.scrollTop;
    var h = document.documentElement.scrollHeight - window.innerHeight;
    if (h > 0 && (st / h) * 100 >= CONFIG.showAtScrollPct) open();
  }
  function onExit(e) { if (e.clientY <= 0) open(); }
  window.addEventListener("scroll", onScroll, { passive: true });
  document.addEventListener("mouseout", onExit);
  function unbindTriggers() {
    clearTimeout(timer);
    window.removeEventListener("scroll", onScroll);
    document.removeEventListener("mouseout", onExit);
  }

  // ---- 閉じる操作 ---------------------------------------------------
  overlay.addEventListener("click", function (e) {
    if (e.target === overlay || e.target.classList.contains("kmo-close")) close();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && shown && overlay.parentNode) close(); });

  // ---- 進んだ人：診断2つ＝ボタンを押した／メルマガ＝登録が完了した ----
  if (V.kind === "link") {
    overlay.querySelector(".kmo-btn").addEventListener("click", function () {
      if (!done) { done = true; track("go"); }
      snooze();
    });
    return;
  }

  // ---- メルマガの送信（GAS → Brevo。2026-09-25 までと同じ）-----------
  overlay.querySelector(".kmo-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var form = e.currentTarget;
    var email = (form.email.value || "").trim().toLowerCase();
    var msg = overlay.querySelector("[data-msg]");
    var btn = form.querySelector("button");
    if (form.website.value) return;                       // ハニーポット（bot対策）
    if (!email || email.indexOf("@") < 0) { msg.textContent = "メールアドレスを入力してください。"; return; }
    btn.disabled = true; msg.textContent = "登録中…";
    fetch(CONFIG.letterGasUrl, {
      method: "POST",
      body: new URLSearchParams({ action: CONFIG.letterAction, email: email })
    })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.ok) {
          form.style.display = "none";
          msg.textContent = "✓ ご登録ありがとうございます！まもなく1通目が届きます。";
          if (!done) { done = true; track("go"); }
          snooze();
          setTimeout(function () { close(true); }, 2600);
        } else {
          btn.disabled = false;
          msg.textContent = "登録に失敗しました。時間をおいて再度お試しください。";
        }
      })
      .catch(function () {
        btn.disabled = false;
        msg.textContent = "通信エラーが発生しました。時間をおいて再度お試しください。";
      });
  });
})();
