# -*- coding: utf-8 -*-
"""エルラボ＋アプリの「白ベース」の色を作る。

app/index.html の <style> を読み、色の指定がある所だけを
html[data-theme="light"] 付きの上書きとして app/theme-light.css に書き出す。
元の黒ベースのCSSには手を入れない（＝アプリを直したら、これを走らせ直すだけ）。

  python tools/app_theme_light.py

手で足したい直しは tools/app_theme_light_extra.css に書く（毎回うしろに付く）。
"""
import io, os, re, colorsys, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "app", "index.html")
OUT = os.path.join(ROOT, "app", "theme-light.css")
EXTRA = os.path.join(ROOT, "tools", "app_theme_light_extra.css")
PRE = 'html[data-theme="light"]'

PAGE = (0.965, 0.953, 0.925)   # 白ベースの地の色（生成り）


# ---------- 色 ----------
def parse_color(tok):
    t = tok.strip().lower()
    if t == "white": return (1.0, 1.0, 1.0, 1.0)
    if t == "black": return (0.0, 0.0, 0.0, 1.0)
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4): h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8): return None
        try:
            v = [int(h[i:i + 2], 16) / 255.0 for i in range(0, len(h), 2)]
        except ValueError:
            return None
        return (v[0], v[1], v[2], v[3] if len(v) == 4 else 1.0)
    m = re.match(r"rgba?\(([^)]*)\)", t)
    if m:
        p = [x for x in re.split(r"[,\s/]+", m.group(1).strip()) if x]
        if len(p) < 3: return None
        try:
            def ch(x): return float(x[:-1]) / 100.0 if x.endswith("%") else float(x) / 255.0
            r, g, b = ch(p[0]), ch(p[1]), ch(p[2])
            a = 1.0
            if len(p) > 3: a = float(p[3][:-1]) / 100.0 if p[3].endswith("%") else float(p[3])
        except ValueError:
            return None
        return (min(1, r), min(1, g), min(1, b), max(0.0, min(1.0, a)))
    return None


def fmt(c):
    r, g, b, a = c
    R, G, B = [int(round(max(0, min(1, x)) * 255)) for x in (r, g, b)]
    if a >= 0.999: return "#%02x%02x%02x" % (R, G, B)
    s = ("%.3f" % a).rstrip("0").rstrip(".")
    if s.startswith("0."): s = s[1:]
    return "rgba(%d,%d,%d,%s)" % (R, G, B, s or "0")


def hls(c): return colorsys.rgb_to_hls(c[0], c[1], c[2])   # h,l,s
def from_hls(h, l, s, a):
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), max(0, min(1, s)))
    return (r, g, b, a)


def lum(c):
    def f(x): return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast(a, b):
    la, lb = lum(a), lum(b)
    if la < lb: la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def over(c, base):
    a = c[3]
    return (c[0] * a + base[0] * (1 - a), c[1] * a + base[1] * (1 - a), c[2] * a + base[2] * (1 - a), 1.0)


def is_neutral(c):
    h, l, s = hls(c)
    return s < 0.22 or l < 0.06 or l > 0.97


WARM_H = 40 / 360.0


def map_bg(c):
    h, l, s = hls(c); a = c[3]
    if a <= 0.001: return c
    if l < 0.30 and (s < 0.55 or l < 0.16):          # 黒っぽい面 → 生成り〜白
        if l < 0.03 and a < 0.999:                    # 黒の半透明（幕・かげり）
            if a >= 0.45: return (0.16, 0.13, 0.08, a * 0.75)   # 画面を覆う幕は暗いまま
            return (0.30, 0.22, 0.08, a * 0.22)
        l2 = min(1.0, 0.945 + (l - 0.05) * 0.9)
        l2 = max(0.93, l2)
        return from_hls(WARM_H, l2, 0.30 if l2 < 0.995 else 0.0, a)
    if l > 0.9 and s < 0.3 and a < 0.5:               # 白の薄い重ね → うすい茶の重ね
        return (0.30, 0.22, 0.08, min(0.3, a * 0.9))
    if not is_neutral(c) and a < 0.5:                 # 金などの薄い色づけ
        hh, ll, ss = hls(c)
        return from_hls(hh, min(ll, 0.52), ss, min(0.9, a * 1.5))
    return c


def darken_to(c, base, target):
    h, l, s = hls(c); a = c[3]
    for _ in range(60):
        cc = from_hls(h, l, s, a)
        if contrast(over(cc, base), base) >= target: return cc
        l -= 0.015
        if l <= 0.05: break
    return from_hls(h, max(l, 0.05), s, a)


def map_fg(c, base=None):
    base = base or (PAGE + (1.0,))
    h, l, s = hls(c); a = c[3]
    if a <= 0.001: return c
    chroma = max(c[0], c[1], c[2]) - min(c[0], c[1], c[2])   # ほぼ白の文字（#f7f4ec など）は、明るさのせいで彩度が高く出る。色みの幅で見る
    if is_neutral(c) or s < 0.30 or chroma < 0.15:
        if l > 0.55:
            l2 = (1 - l) * 0.75 + 0.05
            c2 = from_hls(WARM_H, l2, 0.18, min(1.0, a + (0.12 if a < 0.999 else 0)))
        elif l > 0.40:
            c2 = from_hls(WARM_H, 0.36, 0.14, a)
        else:
            c2 = c
        return darken_to(c2, base, 4.6) if contrast(over(c2, base), base) < 4.6 else c2
    if contrast(over(c, base), base) < 4.6:           # 金・赤・緑など：読める濃さまで落とす
        return darken_to(from_hls(h, l, min(s, 0.72), a), base, 4.6)
    return c


def map_bd(c):
    h, l, s = hls(c); a = c[3]
    if a <= 0.001: return c
    if is_neutral(c):
        if a < 0.999:
            if l > 0.5: return (0.30, 0.22, 0.08, min(0.34, a * 1.5))
            return (0.30, 0.22, 0.08, min(0.3, a * 0.5))
        if l < 0.30: return from_hls(WARM_H, 0.86, 0.22, a)
        if l > 0.6: return from_hls(WARM_H, 0.62, 0.14, a)
        return c
    if a < 0.999: return from_hls(h, min(l, 0.45), min(s, 0.6), min(0.75, a * 1.9))
    if l > 0.62: return from_hls(h, 0.50, min(s, 0.6), a)
    return c


def map_sh(c):
    h, l, s = hls(c); a = c[3]
    if l < 0.12: return (0.35, 0.26, 0.10, a * 0.30)
    return c


def map_tsh(c):
    h, l, s = hls(c); a = c[3]
    if l < 0.12: return (c[0], c[1], c[2], a * 0.12)
    return c


# ---------- CSS を読む ----------
def strip_comments(css): return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def split_top(s, sep):
    out, buf, depth, q = [], [], 0, None
    for ch in s:
        if q:
            buf.append(ch)
            if ch == q: q = None
            continue
        if ch in "\"'": q = ch; buf.append(ch); continue
        if ch == "(": depth += 1
        elif ch == ")": depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(buf)); buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def parse_blocks(css):
    """[('rule', selector, body)] / [('at', prelude, children)] / ('raw', text)"""
    i, n, out = 0, len(css), []
    while i < n:
        j = css.find("{", i)
        if j < 0: break
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{": depth += 1
            elif css[k] == "}": depth -= 1
            k += 1
        body = css[j + 1:k - 1]
        if prelude.startswith("@media") or prelude.startswith("@supports"):
            out.append(("at", prelude, parse_blocks(body)))
        elif prelude.startswith("@"):
            out.append(("raw", prelude, body))
        else:
            out.append(("rule", prelude, body))
        i = k
    return out


COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^()]*\)|\b(?:white|black)\b")
VAR_RE = re.compile(r"var\(\s*(--[a-zA-Z0-9-]+)\s*(?:,([^()]*(?:\([^()]*\))?[^()]*))?\)")


def role_of(prop):
    p = prop.lower()
    if p in ("color", "-webkit-text-fill-color", "caret-color", "fill", "stroke", "text-decoration-color", "-webkit-text-stroke-color"): return "fg"
    if p.startswith("background"): return "bg"
    if p.startswith("border") or p.startswith("outline") or p == "column-rule": return "bd"
    if p == "box-shadow" or p == "filter": return "sh"
    if p == "text-shadow": return "tsh"
    return None


def resolve_vars(val, VARS):
    def rep(m):
        name = m.group(1)
        if name in VARS: return VARS[name]
        return m.group(0)
    for _ in range(3):
        v2 = VAR_RE.sub(rep, val)
        if v2 == val: break
        val = v2
    return val


def bg_base_of(mapped_val):
    """塗りの代表色（文字の読みやすさを測る相手）。不透明に近い時だけ返す。"""
    cols = [parse_color(m.group(0)) for m in COLOR_RE.finditer(mapped_val)]
    cols = [c for c in cols if c]
    if not cols: return None
    if min(c[3] for c in cols) < 0.6: return None
    n = float(len(cols))
    avg = (sum(c[0] for c in cols) / n, sum(c[1] for c in cols) / n, sum(c[2] for c in cols) / n, 1.0)
    return avg


# 元の色のまま残す所（オープニング動画・色えらびの見本）。selector の先頭がこれに当たるルールは上書きを作らない
KEEP_DARK = re.compile(r"^\s*(\.intro(?![\w])|\.intro-[\w-]+|\.th-sw[\w-]*)")
# 塗りだけ元のまま残す所（動画の枠。枠線と影は白ベース用に変える）
KEEP_BG = re.compile(r"^\s*\.vframe\s*$")


def process_rule(sel, body, VARS):
    parts = [x for x in split_top(sel, ",") if x.strip()]
    if all(KEEP_DARK.match(x) for x in parts): return ""
    keep_bg = all(KEEP_BG.match(x) for x in parts)
    decls = []
    for d in split_top(body, ";"):
        if ":" not in d: continue
        prop, val = d.split(":", 1)
        prop = prop.strip(); val = val.strip()
        if not prop or prop.startswith("--"): continue
        imp = ""
        m = re.search(r"\s*!important\s*$", val)
        if m: imp = " !important"; val = val[:m.start()]
        decls.append((prop, val, imp))
    # 先に塗りを決める
    own_bg, has_img, out = None, False, {}
    order = []
    for prop, val, imp in decls:
        role = role_of(prop)
        if role != "bg" or keep_bg: continue
        v = resolve_vars(val, VARS)
        if "url(" in v: has_img = True
        def rep(m):
            c = parse_color(m.group(0))
            return fmt(map_bg(c)) if c else m.group(0)
        v2 = COLOR_RE.sub(rep, _guard_urls(v))
        v2 = _unguard(v2)
        b = bg_base_of(v2)
        if b: own_bg = b
        if v2 != val: out[prop] = (v2, imp); order.append(prop)
    for prop, val, imp in decls:
        role = role_of(prop)
        if role in (None, "bg"): continue
        v = resolve_vars(val, VARS)
        if role == "fg":
            if has_img: continue                      # 画像の上の文字は元のまま
            def rep(m):
                c = parse_color(m.group(0))
                if not c: return m.group(0)
                if own_bg:
                    a, b2 = c, map_fg(c, own_bg)
                    return fmt(a if contrast(over(a, own_bg), own_bg) >= max(4.5, contrast(over(b2, own_bg), own_bg)) else b2)
                return fmt(map_fg(c))
        elif role == "bd":
            def rep(m):
                c = parse_color(m.group(0)); return fmt(map_bd(c)) if c else m.group(0)
        elif role == "sh":
            def rep(m):
                c = parse_color(m.group(0)); return fmt(map_sh(c)) if c else m.group(0)
        else:
            def rep(m):
                c = parse_color(m.group(0)); return fmt(map_tsh(c)) if c else m.group(0)
        v2 = _unguard(COLOR_RE.sub(rep, _guard_urls(v)))
        if v2 != val:
            out[prop] = (v2, imp)
            if prop not in order: order.append(prop)
    if not out: return ""
    sels = []
    for s in split_top(sel, ","):
        s = " ".join(s.split())
        if not s: continue
        if s.startswith(":root"): s = PRE + s[5:]
        elif re.match(r"html(?![\w-])", s): s = PRE + s[4:]
        else: s = PRE + " " + s
        sels.append(s)
    return "%s{%s}" % (",".join(sels), ";".join("%s:%s%s" % (p, out[p][0], out[p][1]) for p in order))


_URLS = []
def _guard_urls(v):
    def rep(m):
        _URLS.append(m.group(0)); return "\x00%d\x00" % (len(_URLS) - 1)
    return re.sub(r"url\([^)]*\)", rep, v)
def _unguard(v):
    return re.sub(r"\x00(\d+)\x00", lambda m: _URLS[int(m.group(1))], v)


def emit(blocks, VARS, indent=""):
    lines = []
    for b in blocks:
        if b[0] == "rule":
            r = process_rule(b[1], b[2], VARS)
            if r: lines.append(indent + r)
        elif b[0] == "at":
            inner = emit(b[2], VARS, indent + "  ")
            if inner: lines.append("%s%s{\n%s\n%s}" % (indent, b[1], "\n".join(inner), indent))
    return lines


def main():
    html = io.open(SRC, encoding="utf-8").read()
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    css = strip_comments(css)
    blocks = parse_blocks(css)
    # :root の変数（色だけ）
    VARS = {}
    for b in blocks:
        if b[0] == "rule" and b[1].strip() in (":root", "html", ":root,html"):
            for d in split_top(b[2], ";"):
                if ":" in d:
                    p, v = d.split(":", 1)
                    p = p.strip(); v = v.strip()
                    if p.startswith("--") and COLOR_RE.search(v): VARS[p] = v
    lines = emit(blocks, VARS)
    # 変数そのもの（HTMLに直接書かれた style と、スクリプトが入れる色のため）
    vars_light = []
    for name, v in sorted(VARS.items()):
        low = name.lower()
        if "shadow" in low: fn = map_sh
        elif any(k in low for k in ("bg", "surface", "paper")): fn = map_bg
        elif any(k in low for k in ("line", "border")): fn = map_bd
        else: fn = map_fg
        v2 = COLOR_RE.sub(lambda m: fmt(fn(parse_color(m.group(0)))) if parse_color(m.group(0)) else m.group(0), v)
        vars_light.append("%s:%s" % (name, v2))
    head = "/* 自動生成：tools/app_theme_light.py（手で直さない。直しは tools/app_theme_light_extra.css へ） */\n"
    head += "%s{color-scheme:light;%s}\n" % (PRE, ";".join(vars_light))
    extra = io.open(EXTRA, encoding="utf-8").read() if os.path.exists(EXTRA) else ""
    out = head + "\n".join(lines) + "\n\n/* ===== 手で足した直し ===== */\n" + extra
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(out)
    print("rules:", len(lines), "bytes:", len(out.encode("utf-8")), "vars:", len(VARS))


if __name__ == "__main__":
    main()
