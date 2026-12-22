# -*- coding: utf-8 -*-
"""Builds the static Wasila site from template.html and content.py.

Usage:  BASE=https://yourdomain.com CONTACT_EMAIL=you@example.com python3 _build/build.py
Output goes to the repo root (one folder up from _build).
"""
import os, re, json, html, datetime, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from content import TOOLS, HOME, UI, PAGES

BASE = os.environ.get("BASE", "https://ahmedadel800600.github.io/wasila").rstrip("/")
CONTACT = os.environ.get("CONTACT_EMAIL", "").strip()
ADSENSE = os.environ.get("ADSENSE_CLIENT", "").strip()  # e.g. ca-pub-1234567890123456
TODAY = datetime.date.today().isoformat()

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
E = lambda s: html.escape(s, quote=True)

# ---- split the template ----
i = tpl.index('<link rel="stylesheet"')
j = tpl.index('<header class="top">')
head_assets = tpl[i:j]
body = tpl[j:]

h0 = body.index('<section class="hero">')
h1 = body.index("</section>", h0) + len("</section>")
n0 = body.index('<div class="filters"')
n1 = body.index("</nav>", n0) + len("</nav>")
p0 = body.index("<!-- WORD COUNTER -->")
p1 = body.index("</main>")
PRE, HERO, NAVBLOCK, PANELS, POST = body[:h0], body[h0:h1], body[n0:n1], body[p0:p1], body[p1:]

EXTRA_CSS = """<style>
html{-webkit-text-size-adjust:100%}
body{margin:0}
.seo{max-width:70ch;display:grid;gap:10px;padding-bottom:30px}
.seo h2{margin:14px 0 0;font:700 1.25rem/1.3 var(--display)}
.seo h3{margin:10px 0 0;font:600 1rem/1.4 var(--body)}
.seo p,.seo li{margin:0;color:var(--muted)}
.seo ol{margin:0;padding-inline-start:1.3rem;display:grid;gap:6px}
.sech{margin:6px 0 0;font:700 1.25rem/1.3 var(--display)}
.single .panel h2{display:none}
.hero.tool{padding-block:30px 18px}
a.ghost{text-decoration:none;display:inline-block}
.flinks{display:flex;flex-wrap:wrap;gap:6px 18px;margin-bottom:8px}
.flinks a{color:var(--muted)}
.flinks a:hover{color:var(--accent)}
</style>
"""

def parts(lang, tool=None, page=None):
    base = ["ar"] if lang == "ar" else []
    if tool:
        base.append(tool["slug"])
    if page:
        base.append(page)
    return base

def path_of(lang, tool=None, page=None):
    p = parts(lang, tool, page)
    return "/".join(p) + "/" if p else ""

def rel(from_parts, target):
    prefix = "../" * len(from_parts) if from_parts else "./"
    return prefix + target

def abs_url(path):
    return BASE + "/" + path

def alt_lang(l):
    return "en" if l == "ar" else "ar"

def icon_links(depth):
    pre = "../" * depth if depth else "./"
    return ('<link rel="icon" href="%sfavicon.svg" type="image/svg+xml">\n'
            '<link rel="icon" href="%sfavicon.ico" sizes="48x48">\n'
            '<link rel="apple-touch-icon" href="%sapple-touch-icon.png">\n' % (pre, pre, pre))

def head(lang, title, desc, canon_path, alt_path_en, alt_path_ar):
    h = ['<!doctype html>', '<html lang="%s" dir="%s">' % (lang, "rtl" if lang == "ar" else "ltr"), "<head>",
         '<meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
         "<title>%s</title>" % E(title),
         '<meta name="description" content="%s">' % E(desc),
         '<link rel="canonical" href="%s">' % abs_url(canon_path),
         '<link rel="alternate" hreflang="en" href="%s">' % abs_url(alt_path_en),
         '<link rel="alternate" hreflang="ar" href="%s">' % abs_url(alt_path_ar),
         '<link rel="alternate" hreflang="x-default" href="%s">' % abs_url(alt_path_en),
         '<meta property="og:title" content="%s">' % E(title),
         '<meta property="og:description" content="%s">' % E(desc),
         '<meta property="og:type" content="website">',
         '<meta property="og:url" content="%s">' % abs_url(canon_path),
         '<meta name="theme-color" content="#0B5FFF">']
    depth = len([x for x in canon_path.split("/") if x and not x.endswith(".html")])
    ads = ""
    if ADSENSE and not canon_path.endswith(".html"):
        ads = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s" '
               'crossorigin="anonymous"></script>\n' % E(ADSENSE))
    return "\n".join(h) + "\n" + icon_links(depth) + ads

def rewrite_nav(navblock, lang, from_parts):
    ids = {t["id"]: t for t in TOOLS}
    def sub(m):
        t = ids[m.group(2)]
        return 'href="%s" data-tool="%s"' % (rel(from_parts, path_of(lang, t)), m.group(2))
    return re.sub(r'href="#(\w+)" data-tool="(\w+)"', sub, navblock)

def footer(lang, from_parts):
    u = UI[lang]
    links = [(u["privacy"], path_of(lang, page="privacy")), (u["about"], path_of(lang, page="about")), (u["disclaimer"], path_of(lang, page="disclaimer"))]
    if CONTACT:
        links.append((u["contact"], path_of(lang, page="contact")))
    a = "".join('<a href="%s">%s</a>' % (rel(from_parts, p), E(n)) for n, p in links)
    return '<footer><div class="wrap"><div class="flinks">%s</div><div>%s</div></div></footer>' % (a, E(u["foot"]))

def app_page(lang, tool):
    """tool is a tool dict, or None for the home page."""
    u = UI[lang]
    fp = parts(lang, tool)
    my_path = path_of(lang, tool)
    en_path, ar_path = path_of("en", tool), path_of("ar", tool)
    if tool:
        c = tool[lang]
        title, desc = c["title"], c["desc"]
    else:
        title, desc = HOME[lang]["title"], HOME[lang]["desc"]

    out = head(lang, title, desc, my_path, en_path, ar_path)
    if tool:
        faq = {"@context": "https://schema.org", "@type": "FAQPage",
               "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in tool[lang]["faq"]]}
        out += '<script type="application/ld+json">%s</script>\n' % json.dumps(faq, ensure_ascii=False).replace("</", "<\\/")
    out += head_assets + EXTRA_CSS + "</head>\n<body%s>\n" % (' class="single"' if tool else "")

    pre = PRE.replace('href="#calc"', 'href="%s"' % rel(fp, path_of(lang)))
    nav = rewrite_nav(NAVBLOCK, lang, fp)
    if tool:
        c = tool[lang]
        hero = '<section class="hero tool"><h1>%s</h1><p>%s</p></section>' % (E(c["h1"]), E(c["lead"]))
        steps = "".join("<li>%s</li>" % E(s) for s in c["steps"])
        faqs = "".join("<h3>%s</h3><p>%s</p>" % (E(q), E(a)) for q, a in c["faq"])
        art = "".join("<h2>%s</h2><p>%s</p>" % (E(h), E(p)) for h, p in c.get("article", []))
        seo = ('<section class="seo"><h2>%s</h2><ol>%s</ol>%s<h2>%s</h2>%s</section>' % (E(u["how"]), steps, art, E(u["faq"]), faqs))
        main = hero + "\n" + PANELS + "\n" + seo + '\n<h2 class="sech">%s</h2>\n' % E(u["more"]) + nav
    else:
        htxt = "".join("<h2>%s</h2><p>%s</p>" % (E(h), E(p)) for h, p in HOME[lang].get("text", []))
        main = HERO + "\n" + nav + "\n" + PANELS + ('\n<section class="seo" style="padding-top:8px">%s</section>' % htxt if htxt else "")
    post = POST.replace('<footer><div class="wrap" data-i18n="foot"></div></footer>', footer(lang, fp))
    cfg = "<script>window.__LANG__=%s;window.__TOOL__=%s;window.__ALT__=%s;</script>\n" % (
        json.dumps(lang), json.dumps(tool["id"] if tool else ""), json.dumps(rel(fp, path_of(alt_lang(lang), tool))))
    post = post.replace("<script src=", cfg + "<script src=", 1)
    out += pre + main + "\n" + post
    # the template ends right after the closing script; close the document
    if "</body>" not in out:
        out += "\n</body>\n</html>\n"
    return my_path, out

def static_page(lang, page):
    u = UI[lang]
    c = PAGES[page][lang]
    fp = parts(lang, page=page)
    my_path = path_of(lang, page=page)
    out = head(lang, c["title"], c["desc"], my_path, path_of("en", page=page), path_of("ar", page=page))
    out += head_assets + EXTRA_CSS + "</head>\n<body>\n"
    alt = rel(fp, path_of(alt_lang(lang), page=page))
    out += ('<header class="top"><div class="wrap bar"><a class="brand" href="%s"><span class="mark" aria-hidden="true"></span><span>%s</span></a>'
            '<a class="ghost" href="%s" lang="%s">%s</a></div></header>\n' % (rel(fp, path_of(lang)), E(u["brand"]), alt, alt_lang(lang), E(u["other_lang"])))
    inner = ["<h1>%s</h1>" % E(c["h1"])]
    for kind, text in c["body"]:
        inner.append("<%s>%s</%s>" % (kind, E(text), kind))
    if page == "contact" and CONTACT:
        inner.append('<p dir="ltr"><a href="mailto:%s">%s</a></p>' % (E(CONTACT), E(CONTACT)))
    out += '<main class="wrap"><article class="seo" style="padding-block:34px">%s</article></main>\n' % "".join(inner)
    out += footer(lang, fp) + "\n</body>\n</html>\n"
    return my_path, out

def write(path, text):
    full = os.path.join(OUT, path, "index.html") if not path.endswith(".html") and not path.endswith(".xml") and not path.endswith(".txt") else os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(text)

pages = []
for lang in ("en", "ar"):
    p, h = app_page(lang, None); write(p, h); pages.append(p)
    for t in TOOLS:
        p, h = app_page(lang, t); write(p, h); pages.append(p)
    for pg in ("privacy", "about", "disclaimer") + (("contact",) if CONTACT else ()):
        p, h = static_page(lang, pg); write(p, h); pages.append(p)

# sitemap
urls = []
for p in pages:
    alt_en = abs_url(p.replace("ar/", "", 1) if p.startswith("ar/") else p)
    alt_ar = abs_url(p if p.startswith("ar/") else "ar/" + p)
    urls.append("<url><loc>%s</loc><lastmod>%s</lastmod>"
                '<xhtml:link rel="alternate" hreflang="en" href="%s"/><xhtml:link rel="alternate" hreflang="ar" href="%s"/></url>'
                % (abs_url(p), TODAY, alt_en, alt_ar))
sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(urls) + "\n</urlset>\n")
open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write(sitemap)
open(os.path.join(OUT, "robots.txt"), "w", encoding="utf-8").write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE)

# ads.txt (only once an AdSense publisher id is known)
if ADSENSE:
    pub = ADSENSE.replace("ca-", "", 1)
    open(os.path.join(OUT, "ads.txt"), "w", encoding="utf-8").write("google.com, %s, DIRECT, f08c47fec0942fa0\n" % pub)

# 404
nf = head("en", "Page not found | Wasila", "This page doesn't exist.", "404.html", "", "ar/").replace(
    '<link rel="alternate" hreflang="en" href="%s">' % abs_url(""), "").replace(
    '<link rel="alternate" hreflang="ar" href="%s">' % abs_url("ar/"), "").replace(
    '<link rel="alternate" hreflang="x-default" href="%s">' % abs_url(""), "")
nf = nf.replace('href="./', 'href="%s/' % BASE)
nf += head_assets + EXTRA_CSS + '<meta name="robots" content="noindex"></head>\n<body>\n'
nf += ('<main class="wrap"><article class="seo" style="padding-block:60px"><h1>Page not found / الصفحة غير موجودة</h1>'
       '<p><a href="%s/">Wasila home</a> · <a href="%s/ar/">وسيلة الرئيسية</a></p></article></main>\n</body>\n</html>\n' % (BASE, BASE))
open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(nf)

print("built %d pages for %s" % (len(pages), BASE))
