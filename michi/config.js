/* 「道」の導線（入口 → 15分の動画 → 続きの動画）の設定。値が空の所は「準備中」として動く。
   2026-12-07 作成（未公開）。公開前に入れるもの：
     endpoint … 登録の受け口（GAS）。action は michi_lead（GAS側の追加が要る＝_gas_patches/patches/michi）
     key      … 合言葉（GAS の michiSetup が作る値と同じもの）
     honUid   … 15分の動画（Cloudflare Stream の動画ID）
     course   … 続きの動画の決済（buy.html に渡す講座のキー。空なら「準備中」）
     soudanUrl… マンツーマンの相談の申し込み先（個別相談の予約ページ） */
window.MICHI = {
  /* 2026-12-09 サーバー側を反映した（GAS バージョン91）。受け口はタイプ診断・決済と同じもの */
  endpoint: "https://script.google.com/macros/s/AKfycbzoOGUIcrH4yOWYyC7MzhvqRdxZqhhh3svfshpSdd0ht2LVUcVQSWyZhJrAG10wVxBT/exec",
  action: "michi_lead",
  key: "29k9raq9ff73gz6bxxjhgdnyq7ws",
  annai: "/assets/videos/michi-annai-v1.mp4",
  annaiPoster: "/assets/videos/michi-annai-v1.jpg",
  streamHost: "customer-640z7yea5jqzy33p.cloudflarestream.com",
  /* 2026-12-08 Stream に上げた。l-mine.com 系でしか再生できない設定なので、手元のプレビューでは下の honPreview を使う */
  honUid: /(^|\.)l-mine\.com$|(^|\.)lmine-columns\.pages\.dev$/.test(location.hostname) ? "a0c23ecb539f1f01ff9c4e0335da3f0a" : "",
  honPreview: "/michi/_preview/hon.mp4",
  /* 2026-12-09 値段は2つ。このページを最初に開いてから24時間は限定の値段（1,650円）、そのあとは通常の値段。
     どっちで決済するかは、サーバー側（GAS の michi_offer／create_checkout&course=michi）が期限を見て決める。
     価格IDは、ここには書かない。決済は共通の buy.html を course=michi で呼ぶ */
  course: "michi",
  courseName: "ローンチ依存から脱却する3ステップ",
  regularAmount: 3300,   /* 通常の値段。サーバーに聞けなかった時の表示用（決済の金額は、いつもサーバー側が決める） */
  /* 2026-12-09 相談の受付は、ほかの導線と同じ LINE の友だち追加（l-mine-2.0-5day.html などと同じリンク） */
  /* 2026-12-10 相談の受付を、個別相談の予約ページ（/soudan/・Zoom・無料）に変えた。とーるさんの決定：
     サポート内容のページは通さない。相談の場では、オファーしない（通話の中ですすめると、電話勧誘販売に寄るため）。
     前の行き先（LINE の友だち追加）：https://vjbsvali.autosns.app/addfriend/s/IbPmuXZGSW/@956nvdmi */
  soudanUrl: "/soudan/"
};
