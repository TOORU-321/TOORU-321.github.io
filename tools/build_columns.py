#!/usr/bin/env python3
# coding: utf-8
"""
コラム量産ビルダー
  入力 : src/columns/*.md  （フロントマター + Notion流の本文）
  出力 : preview/columnNN.html（各記事）/ preview/columns.html（一覧）
本文の変換ルール：
  - 空行            … まとまり（段落）の区切り（約2行ぶんの余白）
  - まとまり内の改行 … <br> で詰める（1〜4行）
  - ## 見出し / ### 小見出し … <h2> / <h3>
  - ***             … ✦ セクション区切り
  - 「- 」で始まる行のまとまり … 箇条書き
  - **STEP n：…**   … STEP見出し
  - 行に ↓ を含むまとまり … フロー図（↓ は中央・金）
  - **強調** → <strong> / _強調_ → <em>（金）
"""
import os, re, glob, html, datetime, json, math, collections, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.join(ROOT, "src", "columns")
OUT  = os.path.join(ROOT, "columns")          # 公開フォルダ（他アプリと混ざらないよう独立）
ASSETS = os.path.join(OUT, "assets")
BASE_URL = "https://columns.l-mine.com/"      # 本番の公開ドメイン（sitemap 用）

# 独自運用への移行済みヘッダー（コネワン l-mine.com 依存を撤去）。
# href=None のメニューは「準備中」表示（span.soon＝リンク無効・独自版が未整備の項目）。
NAV = [
    ("ホーム", "https://columns.l-mine.com/", False),
    ("行動経済学への想い", "https://columns.l-mine.com/behavioral-economics-lp", False),
    ("コラム", "./", True),
    ("オンラインコース一覧", None, False),  # 準備中（独自のコース一覧ページ未整備）
    ("動画・オンラインコース視聴", "https://columns.l-mine.com/elabo-plus-lp", False),
    ("KINDLE小説", "https://columns.l-mine.com/book-intro-dark", False),
    ("お問い合わせ", "https://columns.l-mine.com/contact", False),
    ("ログイン", "https://columns.l-mine.com/app/", False),  # エルラボ＋（Firebase認証）
]
FOOT_LINKS = [
    ("利用規約", "https://l-mine.com/term"),
    ("特定商取引法に基づく表示", "https://l-mine.com/about"),
    ("プライバシーポリシー", "https://l-mine.com/privacy"),
    ("免責事項", "https://l-mine.com/mensekizikou"),
]
CATS = ["SNS", "マーケティング", "行動経済学", "ビジネス", "コンテンツビジネス", "起業"]
INSTA = "https://www.instagram.com/tooru_lab/"
X_URL = "https://x.com/LMeta321"
LP_URL = "https://l-mine.com/business/the-3-2-1-lab"
APP_URL = "https://columns.l-mine.com/app/"           # 会員制の動画視聴Webアプリ「エルラボ＋」本体
ELABO_LP = "https://columns.l-mine.com/elabo-plus-lp"  # エルラボ＋の案内LP（コラム内の誘導はこちら経由）
SHINDAN_URL = "https://columns.l-mine.com/shindan-entry/"  # SNS事業の現在地診断（ショートLP＝唯一の入口。診断本体のURLは配らない）
QUIZ_URL = "https://columns.l-mine.com/kiso_quiz"      # 行動経済学クイズ（2級が入口。ページ上部から1級へ移動できる）
TEMPLATE_FROM = 98                                # この番号以降のコラムに エルラボ＋ の案内を付与（オファーテンプレ）
ELABO_OPTIN_FROM = 100                            # この番号以降は「エルラボ＋」を主オプトインに（No.100=アプリリリース。99以下はメルマガ主体のまま）
ELABO_GAS_URL = "https://script.google.com/macros/s/AKfycbzoOGUIcrH4yOWYyC7MzhvqRdxZqhhh3svfshpSdd0ht2LVUcVQSWyZhJrAG10wVxBT/exec"  # エルラボ＋アプリと同一のGAS

# ---- SEO / アクセス解析 ----
GA4_ID = "G-TLV00VTDZL"                            # Google Analytics 4 測定ID（全ページ共通）
SITE_NAME = "L-MINE"                               # og:site_name / publisher 名
AUTHOR_NAME = "とーる"                             # 記事著者（JSON-LD author）
DEFAULT_OG_IMAGE = BASE_URL + "columns/assets/columns-top.jpg"  # ヒーロー画像が無い記事のOGP代替

# コラム一覧の見出し（2026-10-23 とーる決定）。部屋の名前は「コラム」の上に少し大きく出す。
ROOM_NAME = "論理のアトリエ"
ROOM_LEAD = "人はなぜ、そう選んでしまうのか。ビジネスにも、日々の暮らしにも効く考え方を、ひとつずつ形にしていきます。"

# おすすめコラム（全記事の下部に表示・とーる選定）。ここに番号を並べるだけで差し替え可。存在しない番号／自分自身は自動スキップ。
RECOMMENDED = [112, 107, 103, 89, 73, 71, 65]

# 記事末尾は、上から 診断 → クイズ → エルラボ＋ の3枠（2026-09-24 とーる判断＝A案）。
# 前の2つは登録不要・無料で試せる入口。最後にエルラボ＋の案内へつなぐ。

# 診断の案内。読んだ直後に、自分の事業へ当ててみてもらうための入口。
# リンク先はショートLPに一本化する（診断本体のURLは配らない）。
SHINDAN_TYPE_URL = "https://columns.l-mine.com/shindan-type/"  # 伝わり方タイプ診断（10問・約1分）


def shindan_footer(c=None):
    # frontmatter に shindan_type: true がある記事は、伝わり方タイプ診断へ向ける
    # （#89「どっちのタイプか」の回。診断LPのフッターからも#89へリンクしていて相互になる・2026-12-15）
    if c and c.get("shindan_type", "").strip().lower() == "true":
        n = c["number"]
        url = (SHINDAN_TYPE_URL + "?utm_source=column&utm_medium=footer"
               f"&utm_campaign=shindan_type&utm_content=column{n}")
        return f'''    <aside class="optin optin-shindan">
      <div class="optin-k">約1分で分かる｜SNSの伝わり方タイプ診断</div>
      <p>話すと伝わるタイプか、見せて惹きつけるタイプか。10問に答えるだけで、あなたに合った伝え方の型が分かります。登録不要・無料です。</p>
      <a class="optin-btn" href="{html.escape(url)}" target="_blank" rel="noopener">あなたはどっちのタイプ？ 無料で診断する →</a>
    </aside>'''
    return f'''    <aside class="optin optin-shindan">
      <div class="optin-k">約3分で分かる｜SNS事業の現在地診断</div>
      <p>やることは分かっていても、どれから手をつけるかで迷う。全21問・5択で、お客様・商品・届け方を5つの軸から見て、「いま、最初に整えたい一か所」をお返しします。登録不要・無料です。</p>
      <a class="optin-btn" href="{SHINDAN_URL}" target="_blank" rel="noopener">無料で診断する（約3分） →</a>
    </aside>'''

# クイズの案内。入口は2級。ページ上部の切り替えから1級・応用コースにも移動できるので、
# リンクは1本にしている。
def quiz_footer():
    return f'''    <aside class="optin optin-quiz">
      <div class="optin-k">無料で腕試し｜行動経済学クイズ</div>
      <p>読んだ知識は、使ってみると身につきます。2級・基礎コース99問と、1級・応用コース60問。登録不要、5問から挑戦できます。</p>
      <a class="optin-btn" href="{QUIZ_URL}" target="_blank" rel="noopener">クイズに挑戦する →</a>
    </aside>'''

# 記事末尾のオプトイン枠。n>=ELABO_OPTIN_FROM でエルラボ＋主体、それ未満はメルマガ主体（n>=TEMPLATE_FROM でエルラボ＋の控えめ1行を追記）
# 記事途中からのメンバー限定ゲート。本文は静的HTMLへ埋めず、既存のエルラボ＋認証とGASを利用する。
_MEMBER_GATE_TEMPLATE = '''
      <div class="member-gate" id="mgGate__GID__" data-gate-id="__GID__">
        <div class="mg-lock">&#128274;</div>
        <p class="mg-msg">ここから先は、エルラボ＋メンバー限定です。<br>続きは、アプリ内のシークレットコラム<br><strong>「__GATE_TITLE__」</strong>でお読みいただけます。</p>
        <div class="mg-actions"><a class="mg-btn mg-btn-primary" href="__APP_COLUMN_URL__" target="_blank" rel="noopener">アプリで続きを読む &#8594;</a><a class="mg-btn mg-btn-secondary" href="__ELABO_LP__" target="_blank" rel="noopener">エルラボ＋について &#8594;</a></div>__NOTE_ALT__
      </div>'''

def member_gate_html(gate_id, note_url="", note_price="", gate_title=""):
    # note単品購入の導線は showLocked() の中だけに出す。会員はゲートが開くので showLocked() が
    # 走らず、この導線は表示されない（＝月額会員に「単品でも買える」と見せない）。
    alt = ""
    if note_url:
        price = note_price or "¥300"
        alt = ('<p class="mg-alt">続きだけ読みたい方は、noteでも単品でお読みいただけます（'
               + html.escape(price) + '）。<br>'
               + '<a href="' + html.escape(note_url) + '" target="_blank" rel="noopener">noteで読む →</a><br>'
               + '<span class="mg-sub">※たくさん読むなら、エルラボ＋のほうが安いです。</span></p>')
    return (_MEMBER_GATE_TEMPLATE
            # ?column=ID はアプリ側のディープリンク（該当の限定コラムを直接開く）
            .replace("__APP_COLUMN_URL__", APP_URL + ("?column=" + html.escape(str(gate_id))))
            .replace("__GATE_TITLE__", html.escape(gate_title or "メンバー限定コラム"))
            .replace("__GID__", html.escape(str(gate_id)))
            .replace("__ELABO_LP__", ELABO_LP)
            .replace("__APP_URL__", APP_URL)
            .replace("__NOTE_ALT__", alt))

def optin_footer(n):
    # 全コラム統一：記事末尾は「エルラボ＋」案内に統一（旧『3-2-1ラボ』メルマガ＝停止中のため撤去）。
    # メルマガ（消えないマーケティング 7日間無料レター）の登録は、各コラムの optin-popup.js が担当。
    return f'''    <aside class="optin">
      <div class="optin-k">月2回のオンライン勉強会｜エルラボ＋</div>
      <p>行動経済学 × SNSマーケティングのオンライン勉強会を、月2回開いています。参加できなかった回はアーカイブで見返せて、体系立てた動画講座もそろっています。まずは、無料の講座から。</p>
      <a class="optin-btn" href="{ELABO_LP}" target="_blank" rel="noopener">エルラボ＋を見てみる →</a>
    </aside>'''

# スクロール追従ポップアップ。n>=ELABO_OPTIN_FROM でエルラボ＋を主ボタン、それ未満はメルマガ主体
def popup_html(n):
    if n >= ELABO_OPTIN_FROM:
        # アプリ（主）→ メルマガ → インスタ の順で全3ボタンを表示
        txt = 'コラムでは書ききれない話を、動画・メルマガ・SNSでも発信しています。気が向いたら、こちらも。'
        btns = (f'      <a class="lm-pop-app lm-pop-app-primary" href="{ELABO_LP}" target="_blank" rel="noopener">エルラボ＋を見てみる</a>\n'
                f'      <a class="lm-pop-mag" href="{LP_URL}" target="_blank" rel="noopener">メルマガ『3-2-1ラボ』</a>\n'
                f'      <a class="lm-pop-insta" href="{INSTA}" target="_blank" rel="noopener">Instagramを見てみる</a>')
    else:
        txt = 'コラムでは書ききれない話を、SNSとメルマガでも発信しています。気が向いたら、覗いてみてください。'
        app_btn = (f'\n      <a class="lm-pop-app" href="{ELABO_LP}" target="_blank" rel="noopener">オンライン勉強会｜エルラボ＋</a>'
                   if n >= TEMPLATE_FROM else '')
        btns = (f'      <a class="lm-pop-insta" href="{INSTA}" target="_blank" rel="noopener">Instagramを見てみる</a>\n'
                f'      <a class="lm-pop-mag" href="{LP_URL}" target="_blank" rel="noopener">メルマガ『3-2-1ラボ』</a>{app_btn}')
    return f'''<div id="lm-popup" class="lm-popup" aria-hidden="true">
    <button class="lm-pop-close" type="button" aria-label="閉じる">&times;</button>
    <div class="lm-pop-head">
      <img class="lm-pop-ico" src="assets/pop-icon.png" alt="とーる" loading="lazy">
      <div class="lm-pop-head-tx">
        <div class="lm-pop-eyebrow">もっと、とーるの話</div>
        <div class="lm-pop-ttl">よかったら、こちらも</div>
      </div>
    </div>
    <p class="lm-pop-txt">{txt}</p>
    <div class="lm-pop-btns">
{btns}
    </div>
  </div>'''

def nav_html():
    out = []
    for label, href, active in NAV:
        if href is None:  # 準備中（独自版なし）＝リンクにせず span.soon
            out.append(f'      <span class="soon">{label}</span>')
            continue
        cls = ' class="active"' if active else ''
        out.append(f'      <a href="{href}"{cls}>{label}</a>')
    return "\n".join(out)

def foot_html():
    links = "".join(f'<a href="{h}">{l}</a>' for l, h in FOOT_LINKS)
    return links

# ---- SEO / GA4 ヘルパー ----
def ga4_head():
    """Google Analytics 4（gtag.js）。全ページ共通で head 上部に置く。"""
    return f'''<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  // 本番ドメインのときだけ計測する（ローカル確認やテストページを数えない）
  if (/(^|\\.)l-mine\\.com$/.test(location.hostname)) gtag('config', '{GA4_ID}');
</script>'''

def _attr(s):
    return html.escape(str(s), quote=True)


# Cloudflare Pages（2026-12-05 移行）は .html を拡張子なしのURLへ308で飛ばす。
# canonical・og:url・構造化データ・sitemap は、飛ばされる前の最終URLで揃える。
# 揃っていないと Search Console が「ページにリダイレクトがあります」で弾く（2026-12-10 通知）。
def pub(path):
    """リポジトリ内のファイルの場所 -> 実際に配信される公開URL（BASE_URL からの相対）。"""
    if path.endswith("/index.html"):
        return path[: -len("index.html")]     # foo/index.html -> foo/
    if path == "index.html":
        return ""                              # そのディレクトリ自身
    if path.endswith(".html"):
        return path[:-5]                       # foo.html -> foo
    return path

def article_seo(c):
    """記事ページの description / canonical / OGP / Twitter / 構造化データ。"""
    n = c["number"]
    url = BASE_URL + f"columns/column{n}"
    title = c["title"]
    desc = (c.get("excerpt") or "").strip() or title
    img = (BASE_URL + f"columns/assets/column{n}-hero.jpg") if hero_exists(n) else DEFAULT_OG_IMAGE
    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "headline": title,
        "description": desc,
        "image": img,
        "datePublished": c["date"],
        "dateModified": c["date"],
        "author": {"@type": "Person", "name": AUTHOR_NAME, "url": BASE_URL},
        "publisher": {"@type": "Organization", "name": SITE_NAME,
                      "logo": {"@type": "ImageObject", "url": BASE_URL + "assets/logo.png"}},
        "articleSection": c.get("category", ""),
        "keywords": ", ".join(c.get("tags", [])),
    }
    crumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "ホーム", "item": BASE_URL},
            {"@type": "ListItem", "position": 2, "name": "コラム", "item": BASE_URL + "columns/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": url},
        ],
    }
    return f'''<meta name="description" content="{_attr(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{_attr(title)}">
<meta property="og:description" content="{_attr(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:site_name" content="{_attr(SITE_NAME)}">
<meta property="article:published_time" content="{c["date"]}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{_attr(title)}">
<meta name="twitter:description" content="{_attr(desc)}">
<meta name="twitter:image" content="{img}">
<script type="application/ld+json">{json.dumps(article_ld, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumb_ld, ensure_ascii=False)}</script>'''

def index_seo(page):
    """コラム一覧ページの description / canonical / OGP。"""
    url = BASE_URL + "columns/" + pub(page_file(page))
    title = "コラム｜とーる 猫好きの行動経済アナリスト"
    base_desc = f"{ROOM_NAME}｜{ROOM_LEAD}とーる（行動経済アナリスト）のコラム一覧です。"
    desc = base_desc if page == 1 else f"（{page}ページ目）{base_desc}"
    return f'''<meta name="description" content="{_attr(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{_attr(title)}">
<meta property="og:description" content="{_attr(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{DEFAULT_OG_IMAGE}">
<meta property="og:site_name" content="{_attr(SITE_NAME)}">
<meta name="twitter:card" content="summary_large_image">'''

def contrib_html():
    return f'''    <div class="contrib">
      <div class="ph"><img src="assets/toru.jpg" alt="とーる"></div>
      <div class="pad">
        <div class="lab">Columnist</div>
        <h4>とーる</h4>
        <div class="role">行動経済アナリスト / デジタルクリエイター</div>
        <p>1985年生まれ、名古屋市在住。第1回行動経済学検定1級合格者で、日本営業科学協会認定の行動経済アナリスト。知識を活かしてビジネスをする起業初心者を全般サポートしています。</p>
        <div class="links"><a href="{INSTA}" target="_blank" rel="noopener">Instagram</a><a href="{X_URL}" target="_blank" rel="noopener">X</a></div>
      </div>
    </div>'''

# ---------- 本文変換 ----------
VALID_NUMS = set()  # 存在するコラム番号（main で投入）

def inline(s):
    s = html.escape(s, quote=False)
    stash = []
    def hold(frag):
        stash.append(frag)
        return f'\x00{len(stash)-1}\x00'
    # <url> の角括弧を除去
    s = re.sub(r'&lt;(https?://[^&\s]+?)&gt;', r'\1', s)
    # Markdownリンクは生URL変換より先に退避する。
    s = re.sub(
        r'\[([^\]]+)\]\((https?://[^)]+)\)',
        lambda m: hold(f'<a href="{m.group(2)}" target="_blank" rel="noopener">{m.group(1)}</a>'),
        s,
    )
    # 生URL → リンク（プレースホルダに退避して bold/em の影響を受けないように）
    s = re.sub(r'https?://[^\s<>「」（）、。&]+',
               lambda m: hold(f'<a href="{m.group(0)}" target="_blank" rel="noopener">{m.group(0)}</a>'), s)
    # コラム間参照 #NN / #コラムNN → 該当記事へリンク（存在する番号のみ・退避）
    def xref(m, disp):
        n = int(m.group(1))
        return hold(f'<a href="column{n}">{disp}</a>') if n in VALID_NUMS else m.group(0)
    s = re.sub(r'#コラム(\d+)', lambda m: xref(m, f'#コラム{m.group(1)}'), s)
    s = re.sub(r'(?<![">\d\x00])#(\d+)', lambda m: xref(m, f'#{m.group(1)}'), s)
    # 強調
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'_(.+?)_', r'<em>\1</em>', s)
    # プレースホルダ復元
    s = re.sub(r'\x00(\d+)\x00', lambda m: stash[int(m.group(1))], s)
    return s

def note_reading_units(lines, sentence_breaks_only=False):
    """句読点で視線を縦へ送りつつ、短すぎる行は前後へつなぐ。"""
    units = []
    for source_line in lines:
        line = source_line.strip()
        plain = re.sub(r'[*_]', '', line)
        # Markdown強調を途中で切るとタグが段落をまたぐため、強調行は原稿単位を優先する。
        if "**" in line or len(plain) <= 30:
            candidates = [line]
        else:
            # まず句点・疑問符で切る。読点では、記事側が明示した場合だけ改行する。
            candidates = [s for s in re.findall(r'.*?[。！？!?](?:[」』）】"])*|.+$', line) if s]
            expanded = []
            for candidate in candidates:
                candidate_plain = re.sub(r'[*_]', '', candidate)
                if not sentence_breaks_only and len(candidate_plain) > 34:
                    expanded.extend(s for s in re.split(r'(?<=、)', candidate) if s)
                else:
                    expanded.append(candidate)
            candidates = expanded

        for candidate in candidates:
            candidate = candidate.strip()
            candidate_len = len(re.sub(r'[*_]', '', candidate))
            previous_len = len(re.sub(r'[*_]', '', units[-1])) if units else 0
            continues_previous = re.match(
                r'^(の方|という|といった|みたい|だから|なので|ですが|でも|そして|また|から|ので|のに|を|が|に|で|と|へ)',
                re.sub(r'^[「『（(]+', '', candidate),
            )
            # 短い一言だけが孤立する場合は、直前の行につないで不自然な空行を防ぐ。
            # 番号つき・記号つきの箇条書きは1項目1行のまま（前後の行とつながない）
            list_item = r'^(\d+[.．、]\s|[・→]|- )'
            is_list = re.match(list_item, candidate) or (units and re.match(list_item, units[-1]))
            if units and not is_list and (continues_previous or ((candidate_len < 11 or previous_len < 9) and previous_len + candidate_len <= 34)):
                units[-1] += candidate
            else:
                units.append(candidate)
    return units


def note_paragraphs(lines, sentence_breaks_only=False):
    """3〜4行を基本に、意味の切れ目で段落を閉じる。"""
    units = note_reading_units(lines, sentence_breaks_only)
    chunks = [units[i:i + 4] for i in range(0, len(units), 4)]
    # 最後が1行だけなら、直前の4行段落から1行移して3行+2行にする。
    if len(chunks) >= 2 and len(chunks[-1]) == 1 and len(chunks[-2]) == 4:
        chunks[-1].insert(0, chunks[-2].pop())
    return chunks


def convert_body(body, sign, readable_breaks=False, note_layout=False, sentence_breaks_only=False):
    # 見出し・区切りは、原稿側に空行がなくても独立ブロックとして扱う。
    # note_layout は行数で機械的に切らず、文の終わりを見て意味段落へ整える。
    body = re.sub(r'(?m)^(\*\*\*|#{2,3} .+|> .+)$', r'\n\1\n', body)
    blocks = re.split(r'\n[ \t]*\n', body.strip("\n"))
    out = []
    headings = []
    heading_no = 0
    for blk in blocks:
        lines = [l for l in blk.split("\n") if l.strip() != ""]
        if not lines:
            continue
        raw = "\n".join(lines).strip()
        # セクション区切り
        if raw == "***":
            out.append('<p class="sec">&#10022;</p>')
            continue
        # 引用・結論ボックス（> で始まる行）
        if all(l.lstrip().startswith("> ") for l in lines):
            quote = "<br>".join(inline(l.lstrip()[2:].strip()) for l in lines)
            out.append(f'<blockquote class="key-message">{quote}</blockquote>')
            continue
        # オプトイン案内マーカー → 集約LPへのリンク
        if raw == "[準備中]":
            out.append(f'<p class="optin-inline"><a href="{LP_URL}" target="_blank" rel="noopener">▶ メルマガ・無料講座の詳細・ご登録はこちら（3-2-1ラボ）</a></p>')
            continue
        # 本文画像  ![alt](src)
        mi = re.match(r'^!\[(.*?)\]\((.+?)\)$', lines[0]) if len(lines) == 1 else None
        if mi:
            alt = html.escape(mi.group(1))
            out.append(f'<figure class="cimg"><img src="{mi.group(2).strip()}" alt="{alt}" loading="lazy">'
                       + (f'<figcaption>{alt}</figcaption>' if alt else '') + '</figure>')
            continue
        # 見出し
        if len(lines) == 1 and lines[0].startswith("### "):
            out.append(f'<h3>{inline(lines[0][4:].strip())}</h3>')
            continue
        if len(lines) == 1 and lines[0].startswith("## "):
            heading_text = lines[0][3:].strip()
            if note_layout:
                heading_no += 1
                heading_id = f"section-{heading_no}"
                headings.append((heading_id, heading_text))
                out.append(f'<h2 id="{heading_id}">{inline(heading_text)}</h2>')
            else:
                out.append(f'<h2>{inline(heading_text)}</h2>')
            continue
        # STEP
        m = re.match(r'^\*\*\s*(STEP\s*\d+)\s*[：:]\s*(.+?)\s*\*\*$', lines[0]) if len(lines) == 1 else None
        if m:
            out.append(f'<p class="step-h"><span class="lab">{m.group(1)}</span><b>{inline(m.group(2))}</b></p>')
            continue
        # 箇条書き
        if all(l.lstrip().startswith("- ") for l in lines):
            items = "".join(f'<li>{inline(l.lstrip()[2:].strip())}</li>' for l in lines)
            out.append(f'<ul>{items}</ul>')
            continue
        # フロー図（↓ を含む）
        if any(l.strip() == "↓" for l in lines):
            inner = []
            for l in lines:
                if l.strip() == "↓":
                    inner.append('<p class="flow">&darr;</p>')
                else:
                    inner.append(f'<p>{inline(l.strip())}</p>')
            out.append('<div class="flowbox">' + "".join(inner) + '</div>')
            continue
        # 通常まとまり。note型は句読点改行を基本に、3〜4行で意味段落を閉じる。
        if note_layout:
            chunks = note_paragraphs(lines, sentence_breaks_only)
        elif readable_breaks:
            chunks, chunk, visual_lines = [], [], 0
            for line in lines:
                plain = re.sub(r'[*_]', '', line.strip())
                line_visual = max(1, (len(plain) + 17) // 18)
                if chunk and visual_lines + line_visual > 4:
                    chunks.append(chunk)
                    chunk, visual_lines = [], 0
                chunk.append(line)
                visual_lines += line_visual
            if chunk:
                chunks.append(chunk)
        else:
            chunks = [lines]
        for chunk in chunks:
            if note_layout:
                # 句読点で視線を下へ送り、横方向の目線移動を短くする。
                content = "<br>".join(inline(l.strip()) for l in chunk)
            else:
                # 従来記事は、原稿で明示された改行をそのまま維持する。
                content = "<br>".join(inline(l.strip()) for l in chunk)
            out.append("<p>" + content + "</p>")
    if sign:
        out.append(f'<p class="sign">{inline(sign)}</p>')

    # noteと同じく、導入文の後・最初の本編見出しの前にネイティブ目次を置く。
    if note_layout and headings:
        toc_items = "".join(
            f'<li><a href="#{hid}"><span>{i:02d}</span>{inline(text)}</a></li>'
            for i, (hid, text) in enumerate(headings, 1)
        )
        toc = ('<nav class="article-toc" aria-label="目次">'
               '<div class="toc-label"><span>Contents</span><b>目次</b></div>'
               f'<ol>{toc_items}</ol></nav>')
        insert_at = next((i for i, item in enumerate(out)
                          if item.startswith('<p class="sec">') or item.startswith('<h2 ')), len(out))
        out.insert(insert_at, toc)

    # 冒頭の最初の意味段落にだけ導入用クラスを付ける。
    if note_layout:
        for i, item in enumerate(out):
            if item.startswith('<p>'):
                out[i] = item.replace('<p>', '<p class="intro-lead">', 1)
                break
    return "\n      ".join(out)

# ---------- フロントマター ----------
def parse(path):
    txt = open(path, encoding="utf-8").read()
    m = re.match(r'^---\n(.*?)\n---\n(.*)$', txt, re.S)
    meta = {}
    for line in m.group(1).split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    meta["body"] = m.group(2)
    meta["number"] = int(meta["number"])
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    return meta

def hero_exists(n):
    return os.path.exists(os.path.join(ASSETS, f"column{n}-hero.jpg"))

def write_generated(path, content):
    """テンプレート内の改行を変換せず、そのまま書き出す。"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)

def thumb_html(c, cls):
    n = c["number"]
    if hero_exists(n):
        return f'<div class="{cls}"><img src="assets/column{n}-hero.jpg" alt=""></div>'
    return f'<div class="{cls}"><span class="fb">Illustration</span></div>'

def label(c):
    if c.get("series") == "Act":
        return f'Act#{c.get("series_no", "")}'
    return f'コラム＃{c["number"]}'

# おすすめコラム（記事下部・とーる選定）。RECOMMENDED の順、存在しない番号／自分自身は自動スキップ。
def recommended_html(n, cols):
    by_num = {c["number"]: c for c in cols}
    picks = [by_num[r] for r in RECOMMENDED if r in by_num and r != n]
    if not picks:
        return ''
    cards = "\n".join(
        f'''        <a class="rec-card" href="column{c["number"]}">
          {thumb_html(c, "rec-thumb")}
          <div class="rec-b"><span class="rec-m">{label(c)}</span><h3 class="rec-t">{html.escape(c["title"])}</h3></div>
        </a>'''
        for c in picks)
    return f'''<style>
.reccols{{max-width:1180px;margin:0 auto;padding:54px 24px 6px;border-top:1px solid #e7e2d8}}
.reccols .rec-hd{{text-align:center;margin-bottom:26px}}
.reccols .rec-k{{display:block;font:600 12px/1 "Cormorant Garamond",serif;letter-spacing:.3em;text-transform:uppercase;color:#a98b4e}}
.reccols .rec-h2{{margin:7px 0 0;font:600 24px/1.3 "Shippori Mincho B1",serif;color:#1c1a16}}
.reccols .rec-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:20px}}
.reccols .rec-card{{display:block;text-decoration:none;color:inherit;background:#fff;border:1px solid #eae5db;transition:transform .2s ease,box-shadow .2s ease}}
.reccols .rec-card:hover{{transform:translateY(-3px);box-shadow:0 14px 30px rgba(0,0,0,.08)}}
.reccols .rec-thumb{{aspect-ratio:16/10;overflow:hidden;background:#f2efe8}}
.reccols .rec-thumb img{{width:100%;height:100%;object-fit:cover;display:block}}
.reccols .rec-thumb .fb{{display:flex;align-items:center;justify-content:center;height:100%;font:500 12px "Cormorant Garamond",serif;letter-spacing:.2em;color:#b3aa98}}
.reccols .rec-b{{padding:13px 14px 15px}}
.reccols .rec-m{{font:600 11px/1 "Cormorant Garamond",serif;letter-spacing:.1em;color:#a98b4e}}
.reccols .rec-t{{margin:6px 0 0;font:600 15px/1.5 "Shippori Mincho B1",serif;color:#211f1a;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
@media(max-width:600px){{.reccols{{padding:40px 16px 2px}}.reccols .rec-grid{{grid-template-columns:1fr 1fr;gap:12px}}.reccols .rec-t{{font-size:13px}}}}
</style>
    <section class="reccols" aria-label="おすすめコラム">
      <div class="rec-hd"><span class="rec-k">Recommended</span><h2 class="rec-h2">おすすめコラム</h2></div>
      <div class="rec-grid">
{cards}
      </div>
    </section>'''

# あわせて読みたい（本文の直後・2本）。読み終えた人に「次の1本」を出して回遊を戻す（2026-10-13 週次解析から）。
# 選び方：題名・要約・本文の言葉の近さ（文字2-gramのTF-IDF）。古い記事のタグは大分類ばかりで近さを測れないため。
# frontmatter の related: 29, 11 で手動指定もできる（指定分が優先、足りない分を自動で補う）。
_REL_VEC = {}

def _rel_vectors(cols):
    key = tuple(sorted(x["number"] for x in cols))
    if _REL_VEC.get("key") == key:
        return _REL_VEC["vec"]
    docs = {}
    for x in cols:
        body = re.sub(r'[#*_>\-\[\]()!`]|https?://\S+', ' ', x["body"])
        text = (x["title"] + " ") * 3 + x.get("excerpt", "") + " " + body
        grams = collections.Counter()
        for w in re.findall(r'[一-龥ぁ-んァ-ヶーA-Za-z0-9]+', text):
            grams.update(w[i:i+2] for i in range(len(w) - 1))
        docs[x["number"]] = grams
    df = collections.Counter(g for grams in docs.values() for g in grams)
    total = len(docs)
    vec = {}
    for num, grams in docs.items():
        v = {g: (1 + math.log(cnt)) * math.log(total / df[g]) for g, cnt in grams.items() if df[g] < total * 0.5}
        norm = math.sqrt(sum(w * w for w in v.values())) or 1
        vec[num] = {g: w / norm for g, w in v.items()}
    _REL_VEC.update(key=key, vec=vec)
    return vec

def related_picks(c, cols, k=2):
    n = c["number"]
    by_num = {x["number"]: x for x in cols}
    manual = [int(v) for v in re.findall(r'\d+', c.get("related", ""))]
    picks = [by_num[m] for m in manual if m in by_num and m != n][:k]
    vec = _rel_vectors(cols)
    mine = vec[n]
    taken = {x["number"] for x in picks} | {n}
    scored = sorted(((sum(w * vec[num].get(g, 0) for g, w in mine.items()), num)
                     for num in vec if num not in taken), reverse=True)
    picks += [by_num[num] for _, num in scored[:k - len(picks)]]
    return picks

def related_html(c, cols):
    picks = related_picks(c, cols)
    if not picks:
        return ''
    cards = "\n".join(
        f'''        <a class="rel-card" href="column{x["number"]}">
          {thumb_html(x, "rel-thumb")}
          <div class="rel-b"><span class="rel-m">{label(x)}</span><span class="rel-t">{html.escape(x["title"])}</span></div>
        </a>'''
        for x in picks)
    return f'''<style>
.related{{max-width:680px;margin:44px 0 0}}
.related .rel-k{{font:600 15px/1.4 "Shippori Mincho B1",serif;color:#1c1a16;margin:0 0 14px;display:flex;align-items:center;gap:10px}}
.related .rel-k::after{{content:"";flex:1;height:1px;background:#e7e2d8}}
.related .rel-card{{display:flex;gap:14px;align-items:center;text-decoration:none;color:inherit;background:#fff;border:1px solid #eae5db;padding:10px;margin-bottom:10px;transition:box-shadow .2s ease}}
.related .rel-card:hover{{box-shadow:0 10px 24px rgba(0,0,0,.07)}}
.related .rel-thumb{{flex:0 0 120px;aspect-ratio:16/10;overflow:hidden;background:#f2efe8}}
.related .rel-thumb img{{width:100%;height:100%;object-fit:cover;display:block}}
.related .rel-thumb .fb{{display:flex;align-items:center;justify-content:center;height:100%;font:500 11px "Cormorant Garamond",serif;letter-spacing:.2em;color:#b3aa98}}
.related .rel-m{{display:block;font:600 11px/1 "Cormorant Garamond",serif;letter-spacing:.1em;color:#a98b4e}}
.related .rel-t{{display:-webkit-box;margin-top:6px;font:600 15px/1.55 "Shippori Mincho B1",serif;color:#211f1a;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
@media(max-width:600px){{.related .rel-thumb{{flex-basis:96px}}.related .rel-t{{font-size:14px}}}}
</style>
    <section class="related" aria-label="あわせて読みたい">
      <h2 class="rel-k">あわせて読みたい</h2>
{cards}
    </section>'''

# シェアボタン（本文の直後・2026-10-24 とーる依頼）。X／LINE／Facebook／Threads／リンクをコピー、
# スマホは「その他」で端末の共有シート（インスタのDMなど。インスタにはWebのシェアURLが無い）。
# 押されたボタンは GA4 の share イベントで数える（本番ドメインだけ計測）。
def share_html(c):
    n = c["number"]
    url = BASE_URL + f"columns/column{n}"
    title = c["title"].split("｜")[0]
    q = urllib.parse.quote
    links = [
        ("x", "X", f"https://twitter.com/intent/tweet?text={q(title)}&url={q(url)}"),
        ("line", "LINE", f"https://social-plugins.line.me/lineit/share?url={q(url)}"),
        ("facebook", "Facebook", f"https://www.facebook.com/sharer/sharer.php?u={q(url)}"),
        ("threads", "Threads", f"https://www.threads.net/intent/post?text={q(title + ' ' + url)}"),
    ]
    btns = "".join(
        f'<a class="sh-btn sh-{k}" href="{html.escape(h)}" target="_blank" rel="noopener" data-m="{k}">{lab}</a>'
        for k, lab, h in links)
    return f'''<style>
.share{{max-width:680px;margin:40px 0 0;padding:20px 0 0;border-top:1px solid #e7e2d8}}
.share .sh-k{{font:600 14px/1.4 "Shippori Mincho B1",serif;color:#1c1a16;margin:0 0 12px}}
.share .sh-row{{display:flex;flex-wrap:wrap;gap:8px}}
.share .sh-btn{{display:inline-flex;align-items:center;justify-content:center;min-width:92px;padding:9px 14px;border:1px solid #d9d2c3;border-radius:999px;background:#fff;color:#2b2822;font-size:13px;font-weight:600;text-decoration:none;cursor:pointer;font-family:inherit;transition:background .15s ease,border-color .15s ease}}
.share .sh-btn:hover{{background:#faf6ee;border-color:#b8923e}}
.share .sh-x{{background:#111;color:#fff;border-color:#111}}.share .sh-x:hover{{background:#333;border-color:#333}}
.share .sh-line{{background:#06c755;color:#fff;border-color:#06c755}}.share .sh-line:hover{{background:#05b04b;border-color:#05b04b}}
.share .sh-more{{display:none}}
.share .sh-done{{font-size:12px;color:#8a7a55;margin:8px 0 0;min-height:1em}}
</style>
    <section class="share" aria-label="このコラムをシェアする">
      <p class="sh-k">このコラムをシェアする</p>
      <div class="sh-row">{btns}<button type="button" class="sh-btn sh-copy" data-m="copy">リンクをコピー</button><button type="button" class="sh-btn sh-more" data-m="native">その他</button></div>
      <p class="sh-done" aria-live="polite"></p>
    </section>
<script>
(function(){{
  var box=document.currentScript.previousElementSibling, url={json.dumps(url)}, title={json.dumps(title, ensure_ascii=False)};
  var done=box.querySelector('.sh-done'), more=box.querySelector('.sh-more');
  function track(m){{ try{{ if(window.gtag) gtag('event','share',{{method:m,content_type:'column',item_id:'column{n}'}}); }}catch(e){{}} }}
  if(navigator.share && /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) more.style.display='inline-flex';
  box.addEventListener('click',function(e){{
    var b=e.target.closest('.sh-btn'); if(!b) return; var m=b.getAttribute('data-m'); track(m);
    if(m==='copy'){{ e.preventDefault();
      var ok=function(){{done.textContent='リンクをコピーしました';setTimeout(function(){{done.textContent='';}},2500);}};
      var legacy=function(){{  // クリップボードAPIが使えない環境用
        var t=document.createElement('textarea'); t.value=url; t.setAttribute('readonly','');
        t.style.position='fixed'; t.style.opacity='0'; document.body.appendChild(t); t.select();
        var r=false; try{{ r=document.execCommand('copy'); }}catch(x){{}} document.body.removeChild(t);
        if(r) ok(); else done.textContent='このURLをコピーしてください：'+url;
      }};
      if(navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(ok,legacy);
      else legacy();
    }} else if(m==='native'){{ e.preventDefault(); navigator.share({{title:title,url:url}}).catch(function(){{}}); }}
  }});
}})();
</script>'''

# note版への導線（シェアボタンの下・2026-11-04 とーる依頼）。frontmatter の note_url がある記事だけ出す。
# note版は同じテーマを角度を変えて書いたもの（全文転載ではない）。限定コラム（会員ゲートあり）には出さない。
def note_link_html(c):
    url = c.get("note_url", "").strip()
    if not url or c.get("member_gate_id"):
        return ""
    n = c["number"]
    return f'''<style>
.note-link{{max-width:680px;margin:18px 0 0;padding:16px 18px;background:#fff;border:1px solid #eae5db}}
.note-link p{{margin:0;font-size:14px;line-height:1.8;color:#3a362e}}
.note-link a{{display:inline-block;margin-top:8px;font-weight:600;color:#a98b4e;text-decoration:none;border-bottom:1px solid #d9c9a3}}
.note-link a:hover{{color:#8a6f36;border-bottom-color:#b8923e}}
</style>
    <aside class="note-link" aria-label="note版">
      <p>この記事は、少し角度を変えてnoteにも書いています。<br>スキやフォローで応援してもらえると励みになります。</p>
      <a href="{html.escape(url)}" target="_blank" rel="noopener" onclick="try{{if(window.gtag)gtag('event','note_click',{{item_id:'column{n}'}})}}catch(e){{}}">noteで読む &rarr;</a>
    </aside>'''

# ローンチ脱却導線（/michi/）への案内（本文のすぐ下・2026-12-10 とーる依頼）。
# frontmatter に michi_cta: true がある記事だけ出す。「2つの系統・戦略」の回（#9 #79 #80 #89 #99）に付けた。
# 書かないこと（導線側との約束）：AIで作った話・値段・限定の期間・動画の本数。行き先は /michi/ だけ（その先のページへ直接つながない）。
def michi_cta_html(c):
    # 限定の続きがある記事にも出す（ゲートのあと・共有ボタンの前／2026-12-16 #140）
    if c.get("michi_cta", "").strip().lower() != "true":
        return ""
    n = c["number"]
    url = ("https://columns.l-mine.com/michi/?utm_source=column&utm_medium=cta"
           f"&utm_campaign=michi&utm_content=column{n}")
    return f'''<style>
.michi-cta{{max-width:680px;margin:32px 0 0;padding:22px 22px 20px;background:#fbf8f1;border:1px solid #d9c9a3;border-left:4px solid #b8923e}}
.michi-cta .h{{margin:0 0 10px;font-size:17px;font-weight:700;color:#2b2720;letter-spacing:.02em}}
.michi-cta p{{margin:0;font-size:14.5px;line-height:1.9;color:#3a362e}}
.michi-cta a{{display:inline-block;margin-top:14px;padding:11px 20px;background:#2b2720;color:#fff;font-size:14px;font-weight:600;text-decoration:none;border-radius:2px}}
.michi-cta a:hover{{background:#8a6f36}}
</style>
    <aside class="michi-cta" aria-label="無料の動画のご案内">
      <p class="h">告知した日しか売れない方へ</p>
      <p>毎回の告知で、疲れていませんか。<br>告知していない日にも売れていく「道」の考え方を、15分の動画にまとめました。<br>無料で、メールアドレスを入れるとすぐに見られます。</p>
      <a href="{html.escape(url)}" onclick="try{{if(window.gtag)gtag('event','michi_cta_click',{{item_id:'column{n}'}})}}catch(e){{}}">無料で15分の動画を見る &rarr;</a>
    </aside>'''

# ---------- 記事ページ ----------
def render_article(c, cols):
    n = c["number"]
    order = sorted(cols, key=lambda z: (z["date"], z["number"]))  # 日付昇順（古い→新しい）
    ids = [x["number"] for x in order]
    i = ids.index(n)
    older = ids[i-1] if i > 0 else None            # 前の記事（日付が古い）
    newer = ids[i+1] if i < len(ids)-1 else None   # 次の記事（日付が新しい）
    prev_html = f'<a class="prev" href="column{older}">&larr; 前の記事</a>' if older else '<span></span>'
    next_html = f'<a class="next" href="column{newer}">次の記事 &rarr;</a>' if newer else '<span></span>'
    # 最近の記事（自分以外、日付降順4件）
    recents = [x for x in sorted(cols, key=lambda z: (z["date"], z["number"]), reverse=True) if x["number"] != n][:4]
    rec_html = "\n        ".join(
        f'<a href="column{r["number"]}">{html.escape(r["title"])}<span class="d">{label(r)} — {r["date_disp_short"]}</span></a>'
        for r in recents)
    # ヒーロー（画像が無ければ枠ごと省略）
    if hero_exists(n):
        hero_block = f'<figure class="hero"><div class="frame"><img src="assets/column{n}-hero.jpg" alt="{html.escape(c["title"])}"></div></figure>'
    else:
        hero_block = ''
    tags = "".join(f'<a href="#">{t}</a>' for t in c["tags"])
    has_gate = bool(c.get("member_gate_id"))
    body = convert_body(
        c["body"],
        "" if has_gate else c.get("sign", ""),
        c.get("readable_breaks", "").lower() == "true",
        c.get("note_layout", "").lower() == "true",
        c.get("sentence_breaks_only", "").lower() == "true",
    )
    title_html = c.get("title_html", html.escape(c["title"]))
    gate_html = member_gate_html(
        c["member_gate_id"],
        c.get("member_gate_note_url", ""),
        c.get("member_gate_note_price", ""),
        c.get("member_gate_title", ""),
    ) if has_gate else ""
    sign_after_gate = f'<p class="sign">{inline(c.get("sign", ""))}</p>' if has_gate else ""
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{ga4_head()}
<title>{html.escape(c["title"])}｜とーる 猫好きの行動経済アナリスト</title>
{article_seo(c)}
<link rel="icon" href="/lab-mark-256.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@500;600;700;800&family=Noto+Sans+JP:wght@400;500;700&family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/column.css?v=20260924-shindan">
</head>
<body>
<div class="top-rule"></div>
<header class="masthead">
  <div class="mast-inner">
    <a class="brand" href="https://columns.l-mine.com/"><img class="logo" src="assets/logo.png" alt="L-MINE 2.0｜L-MINE ON-LINE SCHOOL"></a>
    <input type="checkbox" id="navtog" class="navtog" aria-hidden="true">
    <label for="navtog" class="hamb" aria-label="メニュー"><span></span><span></span><span></span></label>
    <nav class="nav">
{nav_html()}
    </nav>
  </div>
</header>

<div class="layout">
  <main class="article">
    <div class="kicker"><span class="no">{label(c)}</span><span class="div"></span><span class="cat">{html.escape(c["category"])}</span></div>
    <h1 class="title">{title_html}</h1>
    <div class="dateline"><b>文・とーる</b><span class="sep"></span><span>行動経済アナリスト</span><span class="sep"></span><span>{html.escape(c["date_disp"])}</span></div>
    <div class="rule"></div>

    {hero_block}

    <div class="body">
      {body}{gate_html}{sign_after_gate}
    </div>

{michi_cta_html(c)}{share_html(c)}
{note_link_html(c)}
{related_html(c, cols)}
{shindan_footer(c)}
{quiz_footer()}
{optin_footer(n)}

    <div class="filed"><span class="lab">Filed under</span>{tags}</div>

    <nav class="pager">{prev_html}<a class="home" href="./">Index</a>{next_html}</nav>
  </main>

  <aside class="side">
{contrib_html()}
    <div class="swidget">
      <h3>Recent</h3>
      <div class="recent">
        {rec_html}
      </div>
    </div>
  </aside>
</div>

{recommended_html(n, cols)}

<footer><div class="foot-inner"><div class="foot-links">{foot_html()}</div><div class="foot-cc">© 2026 L-MINE</div></div></footer>

<script src="/optin-popup.js" defer></script>
</body>
</html>'''

# ---------- 一覧ページ ----------
def page_file(p):
    return "index.html" if p == 1 else f"columns-{p}.html"

def page_href(p):
    """一覧ページへのリンク先（Cloudflare Pages の実URL。index.html は ./、columns-N.html は columns-N）。"""
    return "./" if p == 1 else f"columns-{p}"

def pagination_html(page, pages):
    if pages <= 1:
        return ""
    def num(p):
        return f'<span class="pn-num current">{p}</span>' if p == page else f'<a class="pn-num" href="{page_href(p)}">{p}</a>'
    prev = f'<a class="pn-side" href="{page_href(page-1)}">&larr; 前へ</a>' if page > 1 else '<span class="pn-side off">&larr; 前へ</span>'
    nxt = f'<a class="pn-side" href="{page_href(page+1)}">次へ &rarr;</a>' if page < pages else '<span class="pn-side off">次へ &rarr;</span>'
    nums = "".join(num(p) for p in range(1, pages + 1))
    return f'<nav class="pagenav">{prev}<span class="pn-nums">{nums}</span>{nxt}</nav>'

def render_index(page_cols, page, pages):
    posts = []
    for c in page_cols:
        n = c["number"]
        cat = "／".join([c["category"]] + [t for t in c["tags"] if t != c["category"]][:2])
        ex_html = f'<p class="ex">{html.escape(c["excerpt"])}</p>' if c.get("excerpt") else ''
        has_img = hero_exists(n)
        cls = "post" if has_img else "post noimg"
        thumb = f'<div class="thumb"><img src="assets/column{n}-hero.jpg" alt=""></div>' if has_img else ''
        thumb_line = f'      {thumb}\n' if thumb else ''
        posts.append(f'''    <a class="{cls}" href="column{n}">
{thumb_line}      <div class="pbody">
        <div class="meta">{label(c)} — {html.escape(c["date_disp_short"])}</div>
        <h2>{html.escape(c["title"])}</h2>
        {ex_html}
        <div class="cat"><span>{html.escape(c["category"])}</span>{("／" + html.escape("／".join([t for t in c["tags"] if t != c["category"]][:2]))) if len(c["tags"])>1 else ""}</div>
        <span class="readmore">本編を読む →</span>
      </div>
    </a>''')
    cats = "".join(f'<a href="#">{t}</a>' for t in CATS)
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{ga4_head()}
<title>コラム｜とーる 猫好きの行動経済アナリスト</title>
{index_seo(page)}
<link rel="icon" href="/lab-mark-256.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@500;600;700;800&family=Noto+Sans+JP:wght@400;500;700&family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/column.css?v=20260924-shindan">
</head>
<body>
<div class="top-rule"></div>
<header class="masthead">
  <div class="mast-inner">
    <a class="brand" href="https://columns.l-mine.com/"><img class="logo" src="assets/logo.png" alt="L-MINE 2.0｜L-MINE ON-LINE SCHOOL"></a>
    <input type="checkbox" id="navtog" class="navtog" aria-hidden="true">
    <label for="navtog" class="hamb" aria-label="メニュー"><span></span><span></span><span></span></label>
    <nav class="nav">
{nav_html()}
    </nav>
  </div>
</header>

<div class="page-head">
  <img class="ph-bg" src="assets/columns-top.jpg" alt="">
  <style>.page-head .room{{font-family:var(--mincho);font-weight:800;font-size:42px;line-height:1.3;margin-top:10px;letter-spacing:.08em;color:#fff}}.page-head .room + h1{{margin-top:4px}}@media(max-width:600px){{.page-head .room{{font-size:34px}}.page-head .room + h1{{font-size:27px}}}}</style>
  <div class="ph-inner">
    <div class="ey">Column</div>
    <div class="room">{ROOM_NAME}</div>
    <h1>コラム</h1>
    <div class="hr"></div>
  </div>
</div>

<div class="wrap">
  <div class="feedcol">
    <section class="feed">
{chr(10).join(posts)}
    </section>
    {pagination_html(page, pages)}
  </div>
  <aside class="side">
{contrib_html()}
    <div class="swidget"><h3>Categories</h3><div class="cats">{cats}</div></div>
  </aside>
</div>

<footer><div class="foot-inner"><div class="foot-links">{foot_html()}</div><div class="foot-cc">© 2026 L-MINE</div></div></footer>
<script src="/optin-popup.js" defer></script>
</body>
</html>'''

# ---------- サイトマップ（自動生成） ----------
# ルート直下の主要ページ（集客導線）。実在するものだけ sitemap に含める
# 文字列を書くと、そのままURLになる。
# ("ファイルの場所", "公開URL") と2つ書くと、存在チェックは前者、
# sitemapに載るURLは後者になる（末尾がスラッシュのURL用）。
FIXED_PAGES = [
    # SNS事業の現在地診断（2026-09-24公開）。検索に出すのはこの2ページだけ。
    # 設問・5DAY本体・復元・感想フォームは noindex のままなので載せない。
    ("shindan-entry/index.html", "shindan-entry/"),   # SNS・note・コラムから配る入口
    "shindan-5day/shindan-lp.html",                   # 詳しく読む人向けの長いLP
    "behavioral-economics-lp.html",   # 行動経済学への想い（LP）
    "elabo-plus-lp.html",             # エルラボ＋案内LP
    "book-intro-dark.html",           # KINDLE小説
    "kiso_quiz.html",                 # 行動経済学クイズ（2級・基礎コース）
    "ouyou_quiz.html",                # 行動経済学クイズ（1級・応用コース）
    # 2026-12-09 追加：noindexが無く、検索に出して価値があるのに載っていなかったもの。
    "books.html",                     # 著書一覧（著者の専門性＝AI検索が見るところ）
    ("hitblow/index.html", "hitblow/"),           # ニャット＆ブロー（公開ゲーム）
    ("shindan-type/index.html", "shindan-type/"), # SNSの伝わり方タイプ診断LP
    ("app/index.html", "app/"),                   # エルラボ＋（無料入口・ゲスト参加可）
    ("legal/index.html", "legal/"),               # 運営者情報・法的情報（信頼性の土台）
    # 2026-12-09 追加：行動経済学検定の対策ページ（AI検索・GEO の受け皿）。
    "kodo-keizaigaku-kentei.html",
    # 2026-12-09 追加：「道」の導線の入口（告知した日しか売れない方へ）。
    # 検索に出すのは入口だけ。watch.html・next.html は noindex のままなので載せない。
    ("michi/index.html", "michi/"),
]

def build_sitemap(cols, pages):
    """columns/ の実在コラム・一覧・TOP・主要ページから sitemap.xml を再生成する。
    ビルドの度に呼ぶことで、コラム追加時の登録漏れ（TOP欠落・最新記事欠落）を防ぐ。"""
    today = datetime.date.today().isoformat()
    urls = [(BASE_URL, today)]                                   # サイトのTOP（ルート）
    for p in FIXED_PAGES:                                        # 主要ページ（実在チェック）
        path, url = p if isinstance(p, tuple) else (p, pub(p))
        if os.path.exists(os.path.join(ROOT, path)):
            urls.append((BASE_URL + url, today))
    for i in range(1, pages + 1):                               # コラム一覧（index + ページ送り）
        urls.append((BASE_URL + "columns/" + pub(page_file(i)), today))
    for c in sorted(cols, key=lambda z: z["number"]):          # 各コラム記事（lastmod=投稿日）
        urls.append((BASE_URL + f'columns/column{c["number"]}', c["date"]))
    body = "\n".join(
        f'  <url>\n    <loc>{html.escape(u)}</loc>\n    <lastmod>{d}</lastmod>\n  </url>'
        for u, d in urls)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           f'{body}\n</urlset>\n')
    write_generated(os.path.join(ROOT, "sitemap.xml"), xml)
    return len(urls)

def main():
    os.makedirs(OUT, exist_ok=True)
    cols = []
    for p in glob.glob(os.path.join(SRC, "*.md")):
        c = parse(p)
        # 表示用短縮日付（YYYY.MM.DD）
        y, m, d = c["date"].split("-")
        c["date_disp_short"] = f"{y}.{m}.{d}"
        cols.append(c)
    cols.sort(key=lambda z: z["number"])
    VALID_NUMS.update(c["number"] for c in cols)  # コラム間リンク用
    for c in cols:
        write_generated(os.path.join(OUT, f'column{c["number"]}.html'), render_article(c, cols))
    desc = sorted(cols, key=lambda z: (z["date"], z["number"]), reverse=True)  # 投稿日の新しい順
    PER = 12
    chunks = [desc[i:i+PER] for i in range(0, len(desc), PER)] or [[]]
    pages = len(chunks)
    for f in glob.glob(os.path.join(OUT, "columns-*.html")):
        os.remove(f)
    for idx, chunk in enumerate(chunks):
        write_generated(os.path.join(OUT, page_file(idx+1)), render_index(chunk, idx+1, pages))
    n_urls = build_sitemap(cols, pages)
    print(f"生成完了: {len(cols)}記事 + 一覧{pages}ページ -> {OUT}")
    print(f"sitemap.xml 更新: {n_urls} URL（TOP + 主要ページ + 一覧 + 全コラム）")
    for c in sorted(cols, key=lambda z:-z["number"]):
        print(f"  No.{c['number']:>3}  column{c['number']}.html  {c['title']}")

if __name__ == "__main__":
    main()
