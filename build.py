#!/usr/bin/env python3
"""情報ボードの公開サイトを組み立てる。

template.html（デザイン本体）と board.json から、検索エンジンが読める
index.html（中身をあらかじめ書き込んだ版）と sitemap.xml / robots.txt を作る。
公開してはいけない語が見つかったら何も書き出さずに終了コード1で止まる。

使い方: python3 -I build.py <サイトのフォルダ>
"""
import datetime
import html
import json
import os
import re
import sys

BASE_URL = "https://masashitorisu-dot.github.io/info-board/"
TITLE = "情報ボード｜市場の動き・政府動向・テクノロジーのまとめ"
DESC = ("米国株・日本株・金利為替・原油などの市場の数字と、経済産業省・デジタル庁・内閣府・金融庁の発表、"
        "AIやサイバーセキュリティの動きを、平日の朝と夕方に出典つきでまとめる情報ボードです。")
BANNED = ["鳥巣", "日経電子版", "日経の", "（日経", "nikkei.com", "BUSINESS DAILY", "物件", "楽待",
          "健美家", "示唆", "提案", "地銀", "プリセールス", "銀行には", "implication", "専用", "自分用"]
MAIN_PLACEHOLDER = '<main id="main" class="w"><p>読み込み中です…</p></main>'
UPD_PLACEHOLDER = '<p class="upd" id="upd">読み込み中…</p>'
BOARD_PLACEHOLDER = '<div class="in" id="board"></div>'

e = lambda s: html.escape(str(s or ""), quote=True)
safe = lambda u: u if isinstance(u, str) and u.startswith("https://") else ""


def card_html(c):
    out = ['<article class="it">']
    if c.get("meta"):
        out.append(f'<p class="meta">{e(c["meta"])}</p>')
    out.append(f'<h3>{e((c.get("title") or "").replace("【新規】", ""))}</h3>')
    if c.get("text"):
        out.append(f'<p class="tx">{e(c["text"])}</p>')
    pts = c.get("points") or []
    if isinstance(pts, list) and pts:
        out.append("<ul>" + "".join(f"<li>{e(p)}</li>" for p in pts) + "</ul>")
    s = c.get("source") or {}
    if s.get("name"):
        u = safe(s.get("url"))
        inner = f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">出典：{e(s["name"])}</a>' if u else f'出典：{e(s["name"])}'
        out.append(f'<p class="src">{inner}</p>')
    out.append("</article>")
    return "".join(out)


def main(site):
    tpl = open(os.path.join(site, "template.html"), encoding="utf-8").read()
    board = json.load(open(os.path.join(site, "board.json"), encoding="utf-8"))
    themes, cards = board.get("themes", []), board.get("cards", [])
    ids = {t["id"] for t in themes}
    bad = [c.get("theme") for c in cards if c.get("theme") not in ids]
    if bad:
        sys.exit(f"themes に無いテーマのカードがあります: {bad}")

    # 公開前の点検（ページの元・データ両方）
    texts = {"board.json": json.dumps(board, ensure_ascii=False)}
    gp = os.path.join(site, "gov-archive.json")
    if os.path.exists(gp):
        texts["gov-archive.json"] = json.dumps(json.load(open(gp, encoding="utf-8")), ensure_ascii=False)
    hits = [(f, w) for f, t in texts.items() for w in BANNED if w in t]
    if hits:
        sys.exit(f"公開してはいけない語が見つかったため止めました: {hits}")

    for ph in (MAIN_PLACEHOLDER, UPD_PLACEHOLDER, BOARD_PLACEHOLDER):
        if tpl.count(ph) != 1:
            sys.exit(f"template.html の差し込み位置が見つかりません: {ph}")

    # 中身をあらかじめ書き込む（JavaScriptが動くと同じ場所を描き直す）
    rows = []
    for t in themes:
        cs = [c for c in cards if c.get("theme") == t["id"]]
        body = "".join(card_html(c) for c in cs) or '<p class="empty">次の更新から集めます。</p>'
        rows.append(f'<section class="row" id="t-{e(t["id"])}"><h2>{e(t["name"])}<small>{e(t.get("group"))}</small></h2><div>{body}</div></section>')
    main_html = '<main id="main" class="w"><div class="list">' + "".join(rows) + "</div></main>"
    mk = [t["id"] for t in themes if t.get("group") == "市場"]
    qs = "".join(f'<div class="q txt"><div class="nm">{e(next(t["name"] for t in themes if t["id"]==c["theme"]))}<small>{e(c.get("meta"))}</small></div><div class="v">{e(c.get("title"))}</div></div>'
                 for c in cards if c.get("theme") in mk)

    out = tpl.replace(MAIN_PLACEHOLDER, main_html)
    out = out.replace(UPD_PLACEHOLDER, f'<p class="upd" id="upd">最終更新 {e(board.get("updated"))}</p>')
    out = out.replace(BOARD_PLACEHOLDER, f'<div class="in" id="board">{qs}</div>')

    head = [f'<meta name="description" content="{e(DESC)}">',
            f'<link rel="canonical" href="{BASE_URL}">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:title" content="{e(TITLE)}">',
            f'<meta property="og:description" content="{e(DESC)}">',
            f'<meta property="og:url" content="{BASE_URL}">',
            '<meta name="twitter:card" content="summary">']
    beacon = ""
    tok_path = os.path.join(site, "analytics-token.txt")
    if os.path.exists(tok_path):
        tok = open(tok_path, encoding="utf-8").read().strip()
        if re.fullmatch(r"[0-9a-f]{32}", tok):
            beacon = ("<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
                      f"data-cf-beacon='{{\"token\": \"{tok}\"}}'></script><!-- End Cloudflare Web Analytics -->")
    gsc_path = os.path.join(site, "google-site-verification.txt")
    if os.path.exists(gsc_path):
        g = open(gsc_path, encoding="utf-8").read().strip()
        if re.fullmatch(r"[A-Za-z0-9_\-]{20,100}", g):
            head.append(f'<meta name="google-site-verification" content="{g}">')
    out = re.sub(r"<title>.*?</title>", f"<title>{e(TITLE)}</title>\n" + "\n".join(head), out, count=1)

    if beacon:
        out = out.replace("</body>", beacon + "\n</body>", 1)

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(out)
    open(os.path.join(site, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{BASE_URL}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq></url>\n</urlset>\n")
    open(os.path.join(site, "robots.txt"), "w", encoding="utf-8").write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n")
    open(os.path.join(site, ".nojekyll"), "w").close()
    print(f"OK: テーマ{len(themes)}件・カード{len(cards)}件で index.html を作りました")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
