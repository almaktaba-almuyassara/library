#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate static SEO pages for the library from the site's own data files.

Reads:  index.html (packed app: BOOKS, __BDESC, classifier), extra.json,
        data/bk_cov.js (covers), data/av.js (series), data/tafsir/muyassar.json
Writes: books/index.html, books/<slug>/index.html, books/author/<slug>/index.html,
        books/category/<slug>/index.html, series/sira-nabawiya/index.html,
        quran/alkahf/index.html, assets/style.css, assets/covers/*, sitemap.xml

Nothing existing is modified. Book and audio links are used exactly as the app builds them.
"""
import base64, gzip, hashlib, html, json, os, re, sys, unicodedata
from urllib.parse import quote

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = "https://almaktaba-almuyassara.github.io/library"
TODAY = "2026-12-10"

AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
def ar_num(n):
    return "".join(AR_DIGITS[int(c)] for c in str(n))

def esc(s):
    return html.escape(str(s or ""), quote=True)

def slug(s, maxlen=40):
    s = str(s or "").strip()
    s = re.sub(r"[«»\"'’”“(),:;؛،.\[\]{}!?/\\|]+", " ", s)
    s = re.sub(r"\s+", "-", s).strip("-")
    return s[:maxlen].strip("-") or "page"

def short_hash(s, n=6):
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:n]

def trim(t, n=155):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    k = cut.rfind(" ")
    return (cut[:k] if k > 60 else cut).strip() + "…"

def urlpath(*parts):
    return "/".join(quote(p, safe="") for p in parts)

# ---------------------------------------------------------------- data sources
def load_app_html():
    raw = open(os.path.join(ROOT, "index.html"), encoding="utf-8", errors="replace").read()
    m = re.search(r'var\s+B\s*=\s*"([A-Za-z0-9+/=]+)"', raw)
    if not m:
        sys.exit("packed app blob not found in index.html")
    return gzip.decompress(base64.b64decode(m.group(1))).decode("utf-8", "replace")

def parse_books(app):
    i = app.find("BOOKS = `")
    if i < 0:
        sys.exit("BOOKS block not found")
    j = app.find("`", i + 10)
    rows = [l.split("|") for l in app[i + 9:j].split("\n") if l.strip()]
    return [{"title": r[0].strip(), "author": r[1].strip(), "path": r[2].strip(),
             "flags": r[3] if len(r) > 3 else "", "src": "inline"} for r in rows]

def parse_bdesc(app):
    i = app.find("__BDESC=")
    if i < 0:
        return {}
    j = app.find("{", i)
    depth, k, instr, escc = 0, j, False, False
    while k < len(app):
        c = app[k]
        if instr:
            if escc: escc = False
            elif c == "\\": escc = True
            elif c == '"': instr = False
        else:
            if c == '"': instr = True
            elif c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0: break
        k += 1
    return json.loads(app[j:k + 1])

def parse_book_host(app):
    m = re.search(r'__BOOK_HOST\s*=\s*"([^"]+)"', app)
    return m.group(1).rstrip("/") if m else ""

def parse_classifier(app):
    """Topic patterns the app itself uses for its book filters."""
    i = app.find('var T={')
    j = app.find('var EXT=', i)
    T = {}
    if i > 0 and j > i:
        for m in re.finditer(r'"([^"]+)"\s*:\s*/((?:[^/\\]|\\.)+)/', app[i:j]):
            T[m.group(1)] = m.group(2)
    EXT = {}
    if j > 0:
        seg = app[j:j + 60000]
        for m in re.finditer(r'"([^"]+)"\s*:\s*\[\s*"((?:[^"\\]|\\.)*)"\s*,\s*"((?:[^"\\]|\\.)*)"\s*\]', seg):
            EXT[m.group(1)] = [m.group(2), m.group(3)]
    return T, EXT

def topic_of(title, author, T, EXT):
    for k, p in T.items():
        try:
            if re.search(p, title): return k
        except re.error:
            pass
    for k, (p1, p2) in EXT.items():
        try:
            if p1 and re.search(p1, title): return k
        except re.error:
            pass
    return "كتب عامة"

def load_covers():
    p = os.path.join(ROOT, "data", "bk_cov.js")
    if not os.path.exists(p):
        return {}
    s = open(p, encoding="utf-8", errors="replace").read()
    return dict(re.findall(r'"([A-Za-z0-9_\-]+)":\s*"(data:image/[a-z]+;base64,[^"]+)"', s))

# ---------------------------------------------------------------- page shell
def shell(title, desc, canonical, body, depth, jsonld=None, og_type="website"):
    pre = "../" * depth
    ld = ""
    if jsonld:
        ld = '<script type="application/ld+json">%s</script>' % json.dumps(jsonld, ensure_ascii=False)
    return """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
<meta property="og:type" content="%s">
<meta property="og:site_name" content="المكتبة الميسرة">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:url" content="%s">
<meta property="og:locale" content="ar_AR">
<link rel="icon" type="image/png" href="%sicon-192.png">
<link rel="stylesheet" href="%sassets/style.css">
%s
</head>
<body>
<header class="hdr"><div class="wrap hdr-in">
  <a class="brand" href="%s">
    <img src="%sicon-192.png" alt="شعار المكتبة الميسرة" width="44" height="44">
    <span class="bt"><b>المكتبة الميسرة</b><i>العلم النافع بين يديك</i></span>
  </a>
  <nav class="nav">
    <a href="%s">الرئيسية</a>
    <a href="%sbooks/">الكتب</a>
    <a href="%sseries/sira-nabawiya/">السلاسل</a>
    <a href="%squran/alkahf/">المصحف</a>
  </nav>
</div></header>
%s
<footer class="ftr"><div class="wrap">
  <p class="dua">صدقة جارية — لا تنسونا من صالح دعائكم</p>
  <p class="fnav"><a href="%sbooks/">الكتب</a> · <a href="%sseries/sira-nabawiya/">السلاسل</a> · <a href="%squran/alkahf/">المصحف</a></p>
</div></footer>
</body>
</html>
""" % (esc(title), esc(desc), esc(canonical), og_type, esc(title), esc(desc), esc(canonical),
       pre, pre, ld, pre, pre, pre, pre, pre, pre, body, pre, pre, pre)

def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)

CSS = r""":root{
  --bg:#f6efe0; --bg2:#faf6ec; --card:#fffdf8; --text:#2a2216; --muted:#6b5f48;
  --green:#0f3a33; --green2:#145146; --gold:#d8a84c; --gold-d:#b8862f; --border:#e3d3ae;
  --shadow:0 4px 16px rgba(60,45,20,.08);
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{
  margin:0; background:var(--bg); color:var(--text);
  font-family:'Cairo','Noto Naskh Arabic','Noto Sans Arabic',Tahoma,Arial,sans-serif;
  font-size:16px; line-height:1.8;
}
a{color:var(--green); text-decoration:none}
a:hover{text-decoration:underline}
img{max-width:100%; display:block}
.wrap{max-width:1080px; margin:0 auto; padding:0 18px}

/* header */
.hdr{background:var(--green); color:#fff; box-shadow:0 2px 10px rgba(15,58,51,.18); position:sticky; top:0; z-index:20}
.hdr-in{display:flex; align-items:center; justify-content:space-between; gap:14px; min-height:68px; padding:10px 18px}
.brand{display:flex; align-items:center; gap:10px; color:#fff}
.brand img{border-radius:10px; border:1px solid rgba(216,168,76,.65)}
.bt{display:flex; flex-direction:column; line-height:1.35}
.bt b{font-size:1.05rem; color:#fff}
.bt i{font-style:normal; font-size:.72rem; color:var(--gold); letter-spacing:.2px}
.nav{display:flex; gap:16px; flex-wrap:wrap}
.nav a{color:#f3ecda; font-size:.92rem; font-weight:600}
.nav a:hover{color:var(--gold); text-decoration:none}

/* breadcrumbs */
.crumbs{font-size:.82rem; color:var(--muted); padding:16px 0 4px}
.crumbs a{color:var(--gold-d)}
.crumbs span[aria-current]{color:var(--text)}

/* headings */
h1,h2{line-height:1.4; margin:0}
.pt{font-size:1.7rem; margin:6px 0 6px}
.lead{color:var(--muted); margin:0 0 22px; font-size:.98rem; max-width:70ch}
.meta-line{color:var(--gold-d); font-weight:700; margin:0 0 8px; font-size:.9rem}

/* book page */
.book{display:grid; grid-template-columns:230px 1fr; gap:26px; align-items:start;
      background:var(--card); border:1px solid var(--border); border-radius:16px;
      box-shadow:var(--shadow); padding:22px; margin:14px 0 8px}
.bcover .cv{width:100%; border-radius:12px; border:1px solid var(--border)}
.binfo h1{font-size:1.6rem; margin:0 0 6px}
.by{margin:0 0 6px; color:var(--muted)}
.by a{font-weight:700}
.chip{display:inline-block; margin:0 0 12px}
.chip a{display:inline-block; background:#f4ecdc; border:1px solid var(--border); color:var(--gold-d);
        border-radius:999px; padding:3px 12px; font-size:.8rem; font-weight:700}
.desc{margin:0 0 16px; line-height:1.95}
.desc.muted{color:var(--muted); font-style:normal}
.acts{display:flex; gap:10px; flex-wrap:wrap; margin:6px 0 8px}
.btn{display:inline-block; border-radius:10px; padding:10px 18px; font-weight:700; font-size:.95rem; border:1px solid transparent}
.btn.primary{background:var(--green); color:#fff}
.btn.primary:hover{background:var(--green2); text-decoration:none}
.btn.ghost{background:#fff; border-color:var(--border); color:var(--green)}
.btn.ghost:hover{background:#faf3e2; text-decoration:none}
.fine{color:var(--muted); font-size:.8rem; margin:0}

/* sections and grid */
.sec{margin:34px 0}
.sec h2{font-size:1.15rem; margin:0 0 14px; padding-inline-start:10px; border-inline-start:4px solid var(--gold)}
.grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:16px}
.card{display:flex; flex-direction:column; gap:8px; background:var(--card); border:1px solid var(--border);
      border-radius:14px; padding:12px; box-shadow:var(--shadow); color:var(--text)}
.card:hover{text-decoration:none; transform:translateY(-2px); transition:transform .12s ease}
.card .cv{width:100%; aspect-ratio:3/4; object-fit:cover; border-radius:9px; border:1px solid var(--border); background:#f4ecdc}
.card .cv.cv-fallback{background:linear-gradient(160deg,#145146,#0f3a33); border:2px solid var(--gold); object-fit:fill}
.bcover .cv{max-height:320px; object-fit:contain}
.cv.cv-fallback{display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center;
             gap:8px; padding:12px 10px; background:linear-gradient(160deg,#145146,#0f3a33);
             color:#f6e6bf; border:2px solid var(--gold); border-radius:9px; aspect-ratio:3/4; overflow:hidden}
.cv-fallback .cvt{font-weight:700; font-size:.86rem; line-height:1.6; display:-webkit-box; -webkit-line-clamp:6; -webkit-box-orient:vertical; overflow:hidden}
.cv-fallback .cva{font-size:.7rem; color:var(--gold)}
.card .ct{font-size:.88rem; font-weight:700; line-height:1.55; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden}
.card .ca{font-size:.76rem; color:var(--muted); margin-top:auto}

/* pills and author list */
.pills{display:flex; flex-wrap:wrap; gap:9px}
.pill{background:var(--card); border:1px solid var(--border); border-radius:999px; padding:7px 15px;
      font-size:.88rem; font-weight:700; color:var(--green); box-shadow:var(--shadow)}
.pill span{color:var(--gold-d); font-weight:600; font-size:.8rem; margin-inline-start:4px}
.pill:hover{text-decoration:none; border-color:var(--gold)}
.alist{display:grid; grid-template-columns:repeat(auto-fill,minmax(210px,1fr)); gap:8px 18px}
.al{display:flex; align-items:baseline; justify-content:flex-start; gap:7px; padding:7px 2px; border-bottom:1px dashed var(--border); font-size:.9rem}
.al .cnt{color:var(--gold-d); font-size:.78rem}

/* series */
.eps{list-style:none; margin:0; padding:0; display:grid; gap:6px}
.eps li{display:flex; gap:12px; align-items:baseline; background:var(--card); border:1px solid var(--border);
        border-radius:10px; padding:9px 14px; font-size:.92rem}
.eps .n{color:var(--gold-d); font-weight:700; min-width:2.2em}
.eps .t{line-height:1.7}

/* mushaf */
.mushaf{background:var(--card); border:1px solid var(--border); border-radius:16px; padding:10px 22px; box-shadow:var(--shadow)}
.ayah{padding:18px 0; border-bottom:1px dashed var(--border)}
.ayah:last-child{border-bottom:0}
.ayah .an{display:inline-block; background:#f4ecdc; border:1px solid var(--border); color:var(--gold-d);
          border-radius:999px; font-size:.78rem; font-weight:700; padding:1px 10px; margin-bottom:8px}
.ayah .at{font-family:'Noto Naskh Arabic',serif; font-size:1.55rem; line-height:2.35; margin:0 0 8px; text-align:justify}
.ayah .af{margin:0; color:var(--muted); font-size:.92rem; line-height:1.95; border-inline-start:3px solid var(--gold);
          padding-inline-start:12px}

/* footer */
.ftr{background:var(--green); color:#f3ecda; margin-top:48px; padding:22px 0 26px; text-align:center}
.ftr .dua{margin:0 0 6px; color:var(--gold); font-weight:700}
.ftr .fnav{margin:0; font-size:.85rem}
.ftr a{color:#f3ecda}

/* mobile */
@media (max-width:720px){
  .hdr-in{flex-direction:column; align-items:flex-start; gap:8px; padding:12px 16px}
  .nav{gap:12px; font-size:.85rem}
  .book{grid-template-columns:1fr; gap:16px; padding:16px}
  .bcover{max-width:190px}
  .pt{font-size:1.4rem}
  .ayah .at{font-size:1.32rem; line-height:2.15}
  .grid{grid-template-columns:repeat(auto-fill,minmax(130px,1fr)); gap:12px}
}

.homegrid{grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); margin-top:10px}
.card.big{padding:26px 20px; gap:10px; min-height:130px; justify-content:center}
.card.big .ct{font-size:1.15rem}
"""

# ---------------------------------------------------------------- build
def main():
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    with open(os.path.join(ROOT, "assets", "style.css"), "w", encoding="utf-8") as f:
        f.write(CSS)

    app = load_app_html()
    books = parse_books(app)
    bdesc = parse_bdesc(app)
    host = parse_book_host(app)
    T, EXT = parse_classifier(app)
    covers = load_covers()

    recs = []
    for b in books:
        key = b["title"] + "|" + b["author"]
        recs.append({
            "title": b["title"], "author": b["author"],
            "desc": bdesc.get(key, ""),
            "url": (host + "/a/" + b["path"]) if b["path"] else "",
            "cover_id": b["path"].split("/")[0] if b["path"] else "",
        })
    extra = json.load(open(os.path.join(ROOT, "extra.json"), encoding="utf-8"))
    for x in extra.get("books", []):
        recs.append({"title": (x.get("title") or "").strip(), "author": (x.get("author") or "").strip(),
                     "desc": (x.get("description") or "").strip(), "url": x.get("url") or "",
                     "cover_id": ""})

    seen = {}
    out = []
    for r in recs:
        k = (r["title"], r["author"])
        if not r["title"] or k in seen:
            continue
        seen[k] = 1
        r["cat"] = topic_of(r["title"], r["author"], T, EXT)
        r["slug"] = slug(r["title"], 40) + "-" + short_hash(r["title"] + "|" + r["author"])
        r["author_slug"] = slug(r["author"]) if r["author"] else ""
        out.append(r)

    published = [r for r in out if r["desc"]]
    if not published:
        sys.exit("no described books found")

    # covers
    os.makedirs(os.path.join(ROOT, "assets", "covers"), exist_ok=True)
    for r in published:
        d = covers.get(r["cover_id"]) if r["cover_id"] else None
        if not d:
            r["cover"] = None
            continue
        head, b64 = d.split(",", 1)
        ext = "jpg" if "jpeg" in head else "png"
        fn = "covers/%s.%s" % (r["slug"], ext)
        with open(os.path.join(ROOT, "assets", fn), "wb") as f:
            f.write(base64.b64decode(b64))
        r["cover"] = fn

    authors = {}
    for r in published:
        if r["author"]:
            authors.setdefault(r["author"], []).append(r)
    authors = {a: v for a, v in authors.items() if len(v) >= 2}
    cats = {}
    for r in published:
        if r["cat"] != "كتب عامة":
            cats.setdefault(r["cat"], []).append(r)

    def cover_html(r, pre):
        if r.get("cover"):
            return '<img class="cv" src="%sassets/%s" alt="غلاف كتاب %s" loading="lazy">' % (pre, r["cover"], esc(r["title"]))
        return '<div class="cv cv-fallback"><span class="cvt">%s</span><span class="cva">%s</span></div>' % (esc(r["title"]), esc(r["author"]))

    def card(r, pre):
        return ('<a class="card" href="%sbooks/%s/">%s<span class="ct">%s</span><span class="ca">%s</span></a>'
                % (pre, quote(r["slug"], safe=""), cover_html(r, pre), esc(r["title"]), esc(r["author"])))

    # ---- book pages
    for r in published:
        depth = 2
        pre = "../../"
        cr = [("الرئيسية", "./"), ("الكتب", "books/")]
        if r["cat"] in cats:
            cr.append((r["cat"], "books/category/%s/" % quote(slug(r["cat"]), safe="")))
        cr.append((r["title"], None))
        crumb = '<nav class="crumbs">%s</nav>' % " ‹ ".join(
            ('<a href="%s%s">%s</a>' % (pre, h, esc(t)) if h else '<span aria-current="page">%s</span>' % esc(t))
            for t, h in cr)
        canon = "%s/books/%s/" % (SITE, quote(r["slug"], safe=""))
        title = "%s — تحميل PDF | المكتبة الميسرة" % r["title"]
        meta = trim(r["desc"]) if r["desc"] else trim("تحميل كتاب %s لـ%s من المكتبة الميسرة." % (r["title"], r["author"]))
        same_a = [x for x in authors.get(r["author"], []) if x["slug"] != r["slug"]][:8]
        same_c = [x for x in cats.get(r["cat"], []) if x["slug"] != r["slug"]][:4]
        parts = ['<main class="wrap">', crumb, '<article class="book">',
                 '<div class="bcover">%s</div>' % cover_html(r, pre), '<div class="binfo">',
                 '<h1>%s</h1>' % esc(r["title"]),
                 '<p class="by">المؤلف: %s</p>' % (
                     '<a href="%sbooks/author/%s/">%s</a>' % (pre, quote(r["author_slug"], safe=""), esc(r["author"]))
                     if r["author"] in authors else esc(r["author"])),
                 ('<p class="chip"><a href="%sbooks/category/%s/">%s</a></p>' % (pre, quote(slug(r["cat"]), safe=""), esc(r["cat"]))) if r["cat"] in cats else "",
                 ('<p class="desc">%s</p>' % esc(r["desc"])) if r["desc"] else '<p class="desc muted">لا توجد نبذة لهذا الكتاب في بيانات المكتبة.</p>',
                 '<div class="acts"><a class="btn primary" href="%s" rel="noopener">تحميل الكتاب (PDF)</a>'
                 '<a class="btn ghost" href="%s">تصفّح في المكتبة</a></div>' % (esc(r["url"]), pre),
                 '<p class="fine">التحميل مباشر من خادم المكتبة، بدون إعلانات.</p>',
                 '</div></article>']
        if same_a:
            parts.append('<section class="sec"><h2>كتب أخرى لـ%s</h2><div class="grid">%s</div></section>'
                         % (esc(r["author"]), "".join(card(x, pre) for x in same_a)))
        if same_c:
            parts.append('<section class="sec"><h2>من تصنيف %s</h2><div class="grid">%s</div></section>'
                         % (esc(r["cat"]), "".join(card(x, pre) for x in same_c)))
        parts.append("</main>")
        ld = {"@context": "https://schema.org", "@type": "Book", "name": r["title"], "inLanguage": "ar", "url": canon}
        if r["author"]:
            ld["author"] = {"@type": "Person", "name": r["author"]}
        if r["desc"]:
            ld["description"] = r["desc"]
        ld2 = {"@context": "https://schema.org", "@type": "BreadcrumbList",
               "itemListElement": [{"@type": "ListItem", "position": n + 1, "name": t,
                                    "item": (SITE + "/" + h if h else canon)} for n, (t, h) in enumerate(cr)]}
        write("books/%s/index.html" % r["slug"],
              shell(title, meta, canon, "\n".join(parts), depth, [ld, ld2], "book"))

    # ---- category pages
    for c, bs in cats.items():
        depth = 3
        pre = "../../../"
        crumb = '<nav class="crumbs"><a href="%s">الرئيسية</a> ‹ <a href="%sbooks/">الكتب</a> ‹ <span aria-current="page">%s</span></nav>' % (pre, pre, esc(c))
        canon = "%s/books/category/%s/" % (SITE, quote(slug(c), safe=""))
        body = ('<main class="wrap">%s<h1 class="pt">كتب %s</h1>'
                '<p class="lead">%s كتابًا في تصنيف %s داخل المكتبة الميسرة.</p>'
                '<div class="grid">%s</div></main>'
                % (crumb, esc(c), ar_num(len(bs)), esc(c), "".join(card(x, pre) for x in bs)))
        write("books/category/%s/index.html" % slug(c),
              shell("كتب %s — تحميل PDF | المكتبة الميسرة" % c,
                    trim("كتب %s في المكتبة الميسرة: %s كتابًا بروابط تحميل مباشرة." % (c, ar_num(len(bs)))),
                    canon, body, depth,
                    {"@context": "https://schema.org", "@type": "CollectionPage", "name": "كتب %s" % c,
                     "url": canon, "inLanguage": "ar"}))

    # ---- author pages
    for a, bs in authors.items():
        depth = 3
        pre = "../../../"
        crumb = '<nav class="crumbs"><a href="%s">الرئيسية</a> ‹ <a href="%sbooks/">الكتب</a> ‹ <span aria-current="page">كتب %s</span></nav>' % (pre, pre, esc(a))
        canon = "%s/books/author/%s/" % (SITE, quote(slug(a), safe=""))
        body = ('<main class="wrap">%s<h1 class="pt">كتب %s</h1>'
                '<p class="lead">%s كتابًا لـ%s داخل المكتبة الميسرة، بروابط تحميل مباشرة.</p>'
                '<div class="grid">%s</div></main>'
                % (crumb, esc(a), ar_num(len(bs)), esc(a), "".join(card(x, pre) for x in bs)))
        write("books/author/%s/index.html" % slug(a),
              shell("كتب %s — تحميل PDF | المكتبة الميسرة" % a,
                    trim("كتب %s في المكتبة الميسرة: %s كتابًا بروابط تحميل مباشرة." % (a, ar_num(len(bs)))),
                    canon, body, depth,
                    {"@context": "https://schema.org", "@type": "CollectionPage", "name": "كتب %s" % a,
                     "url": canon, "inLanguage": "ar"}))

    # ---- books index
    depth = 1
    pre = "../"
    crumb = '<nav class="crumbs"><a href="../">الرئيسية</a> ‹ <span aria-current="page">الكتب</span></nav>'
    cats_sorted = sorted(cats.items(), key=lambda kv: -len(kv[1]))
    authors_sorted = sorted(authors.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    chips = "".join('<a class="pill" href="category/%s/">%s <span>%s</span></a>' % (quote(slug(c), safe=""), esc(c), ar_num(len(bs)))
                    for c, bs in cats_sorted)
    alist = "".join('<a class="al" href="author/%s/"><span class="nm">%s</span><span class="cnt">%s</span></a>'
                    % (quote(slug(a), safe=""), esc(a), ar_num(len(bs))) for a, bs in authors_sorted)
    canon = SITE + "/books/"
    body = ('<main class="wrap">%s<h1 class="pt">الكتب</h1>'
            '<p class="lead">%s كتابًا بصفحة مستقلة، مرتبة حسب العلم وحسب التصنيف. لكل كتاب صفحته ونبذته ورابط تحميله.</p>'
            '<section class="sec"><h2>حسب التصنيف</h2><div class="pills">%s</div></section>'
            '<section class="sec"><h2>حسب العلم</h2><div class="alist">%s</div></section>'
            '</main>'
            % (crumb, ar_num(len(published)), chips, alist))
    write("books/index.html",
          shell("الكتب — تحميل كتب إسلامية PDF | المكتبة الميسرة",
                trim("كتب المكتبة الميسرة: %s كتابًا بصفحة مستقلة في الحديث والفقه والعقيدة والتفسير والسيرة والتزكية والتاريخ، بروابط تحميل مباشرة." % ar_num(len(published))),
                canon, body, depth,
                {"@context": "https://schema.org", "@type": "CollectionPage", "name": "الكتب",
                 "url": canon, "inLanguage": "ar"}))

    # ---- series page
    urls = ["", "books/"]
    av = open(os.path.join(ROOT, "data", "av.js"), encoding="utf-8", errors="replace").read()
    i = av.find("window.__VIDEO_DATA__=")
    series = None
    if i > 0:
        j = av.find("{", i)
        depth_n, k, instr, escc = 0, j, False, False
        while k < len(av):
            c = av[k]
            if instr:
                if escc: escc = False
                elif c == "\\": escc = True
                elif c == '"': instr = False
            else:
                if c == '"': instr = True
                elif c == "{": depth_n += 1
                elif c == "}":
                    depth_n -= 1
                    if depth_n == 0: break
            k += 1
        vids = json.loads(av[j:k + 1]).get("list", [])
        name = "سلسلة السيرة النبوية (78 حلقة) للشيخ مصطفى العدوي"
        series = next((x for x in vids if x.get("name") == name), None)
    if series:
        eps = series.get("items") or []
        crumb = '<nav class="crumbs"><a href="../../">الرئيسية</a> ‹ <span>السلاسل</span> ‹ <span aria-current="page">%s</span></nav>' % esc(series["name"])
        canon = SITE + "/series/sira-nabawiya/"
        ep_html = "".join('<li><span class="n">%s</span><span class="t">%s</span></li>' % (ar_num(n + 1), esc(e.get("t", "")))
                          for n, e in enumerate(eps))
        body = ('<main class="wrap">%s<h1 class="pt">%s</h1>'
                '<p class="meta-line">%s · %s حلقة</p>'
                '<p class="lead">سلسلة كاملة، كل حلقة بعنوانها. المشاهدة داخل المكتبة.</p>'
                '<div class="acts"><a class="btn primary" href="../../#video">شاهد السلسلة في المكتبة</a></div>'
                '<section class="sec"><h2>الحلقات</h2><ol class="eps">%s</ol></section></main>'
                % (crumb, esc(series["name"]), esc(series.get("sheikh", "")), ar_num(len(eps)), ep_html))
        write("series/sira-nabawiya/index.html",
              shell("%s — المكتبة الميسرة" % series["name"],
                    trim("سلسلة السيرة النبوية للشيخ مصطفى العدوي: %s حلقة كاملة بعناوينها، مشاهدة داخل المكتبة الميسرة." % ar_num(len(eps))),
                    canon, body, 2,
                    {"@context": "https://schema.org", "@type": "CollectionPage", "name": series["name"],
                     "url": canon, "inLanguage": "ar"}))
        urls.append("series/sira-nabawiya/")

    # ---- surah page
    taf = json.load(open(os.path.join(ROOT, "data", "tafsir", "muyassar.json"), encoding="utf-8"))
    ayat = taf.get("18") or []
    if ayat:
        blocks, n = [], 0
        while n < len(ayat):
            num, txt, tafir = ayat[n][0], ayat[n][1], ayat[n][2]
            run = [num]
            m2 = n + 1
            while m2 < len(ayat) and ayat[m2][2] == tafir:
                run.append(ayat[m2][0]); m2 += 1
            nums = ar_num(run[0]) if len(run) == 1 else "%s-%s" % (ar_num(run[0]), ar_num(run[-1]))
            texts = "".join('<p class="at">%s</p>' % esc(ayat[q][1]) for q in range(n, m2))
            blocks.append('<div class="ayah"><span class="an">%s</span>%s<p class="af">%s</p></div>' % (nums, texts, esc(tafir)))
            n = m2
        crumb = '<nav class="crumbs"><a href="../../">الرئيسية</a> ‹ <span>المصحف</span> ‹ <span aria-current="page">سورة الكهف</span></nav>'
        canon = SITE + "/quran/alkahf/"
        body = ('<main class="wrap">%s<h1 class="pt">سورة الكهف</h1>'
                '<p class="meta-line">مكية · ١١٠ آية</p>'
                '<p class="lead">نص السورة كاملة مع التفسير الميسر لكل آية.</p>'
                '<article class="mushaf">%s</article></main>' % (crumb, "".join(blocks)))
        write("quran/alkahf/index.html",
              shell("سورة الكهف مكتوبة كاملة مع التفسير الميسر | المكتبة الميسرة",
                    trim("سورة الكهف كاملة بالرسم العثماني مع التفسير الميسر لكل آية، قراءة مباشرة على المكتبة الميسرة."),
                    canon, body, 2,
                    {"@context": "https://schema.org", "@type": "Article",
                     "headline": "سورة الكهف مكتوبة كاملة مع التفسير الميسر", "inLanguage": "ar", "url": canon}))
        urls.append("quran/alkahf/")

    # ---- sitemap
    for r in published:
        urls.append("books/%s/" % quote(r["slug"], safe=""))
    for c in cats:
        urls.append("books/category/%s/" % quote(slug(c), safe=""))
    for a in authors:
        urls.append("books/author/%s/" % quote(slug(a), safe=""))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append('<url><loc>%s/%s</loc><lastmod>%s</lastmod></url>' % (SITE, u, TODAY))
    sm.append('</urlset>')
    write("sitemap.xml", "\n".join(sm))

    print("books published:", len(published))
    print("author pages:", len(authors), "category pages:", len(cats))
    print("sitemap urls:", len(urls))

if __name__ == "__main__":
    main()
