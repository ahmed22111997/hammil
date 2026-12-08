"""Generate every language x page as static HTML + sitemap.xml + robots.txt + per-language manifests.
Run:  SITE_URL=https://your-domain.com python build.py
"""
import os, json, html, shutil
from datetime import date
from i18n import LANGS, PAGES, FEAT_ICONS, ERRS, ERR_CODES

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "static")
SITE = os.getenv("SITE_URL", "http://localhost:8000").rstrip("/")
TPL = open(os.path.join(ROOT, "templates", "page.html"), encoding="utf-8").read()
DEFAULT_LANG = "en"
e = lambda s: html.escape(s, quote=True)


def url(lang, slug):
    return f"{SITE}/{lang}/" + (f"{slug}/" if slug else "")


def pname(L, platform):
    return L.get("names", {}).get(platform, platform)


def texts(L, slug):
    """Title, description, h1, subtitle and the {p} value for this page."""
    S = L["seo"]
    platform, _ = PAGES[slug]
    if slug == "":
        return S["home_title"], S["home_desc"], S["home_h1"], S["home_sub"], S["p_home"]
    p = pname(L, platform)
    if slug == "youtube-to-mp3":
        return S["mp3_title"], S["mp3_desc"], S["mp3_h1"], S["mp3_sub"], p
    f = lambda k: S[k].replace("{p}", p)
    return f("p_title"), f("p_desc"), f("p_h1"), f("p_sub"), p


def tool_label(L, slug):
    if slug == "":
        return L["brand"]
    if slug == "youtube-to-mp3":
        return L["seo"]["mp3_tool"]
    return L["seo"]["tool"].replace("{p}", pname(L, PAGES[slug][0]))


def render(lang, slug):
    L = LANGS[lang]; S = L["seo"]; ui = L["ui"]
    title, desc, h1, sub, p = texts(L, slug)
    kind = PAGES[slug][1]
    steps = [s.replace("{p}", p) for s in S["steps"]]
    faq = [(q.replace("{p}", p), a.replace("{p}", p)) for q, a in S["faq"]]
    canon = url(lang, slug)

    alternates = "\n".join(f'<link rel="alternate" hreflang="{l}" href="{url(l, slug)}">' for l in LANGS)
    alternates += f'\n<link rel="alternate" hreflang="x-default" href="{url(DEFAULT_LANG, slug)}">'

    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebApplication", "name": L["brand"], "url": canon, "description": desc,
         "applicationCategory": "MultimediaApplication", "operatingSystem": "Any", "inLanguage": lang,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}},
        {"@type": "HowTo", "name": S["how"], "inLanguage": lang,
         "step": [{"@type": "HowToStep", "position": i + 1, "text": s} for i, s in enumerate(steps)]},
        {"@type": "FAQPage", "inLanguage": lang, "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]}

    langsel = (f'<select class="langsel" aria-label="{e(S["lang"])}" onchange="location=this.value">'
               + "".join(f'<option value="{url(l, slug)}"{" selected" if l == lang else ""}>{e(LANGS[l]["name"])}</option>'
                         for l in LANGS) + "</select>")
    feats = "".join(f'<div class="feat"><b>{FEAT_ICONS[i]} {e(t)}</b>{e(d)}</div>' for i, (t, d) in enumerate(S["feats"]))
    tools = "".join(f'<a href="/{lang}/{s + "/" if s else ""}"{" class=cur" if s == slug else ""}>{e(tool_label(L, s))}</a>'
                    for s in PAGES)
    ui_js = dict(ui, errs=dict(zip(ERR_CODES, ERRS[lang])))

    out = TPL
    for k, v in ui.items():
        out = out.replace(f"%%ui.{k}%%", v if k == "footer" else e(v))
    rep = {
        "%%TITLE%%": e(title), "%%DESC%%": e(desc), "%%CANON%%": canon, "%%SITE%%": SITE,
        "%%ALTERNATES%%": alternates, "%%JSONLD%%": json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/"),
        "%%LANG%%": lang, "%%DIR%%": L["dir"], "%%H1%%": e(h1), "%%SUB%%": e(sub),
        "%%UI_JSON%%": json.dumps(ui_js, ensure_ascii=False).replace("</", "<\\/"), "%%KIND%%": kind,
        "%%LANGSEL%%": langsel, "%%FEATS%%": feats, "%%HOW_T%%": e(S["how"]),
        "%%STEPS%%": "".join(f"<li>{e(s)}</li>" for s in steps), "%%FAQ_T%%": e(S["faq_t"]),
        "%%FAQ%%": "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq),
        "%%MORE%%": e(S["more"]), "%%TOOLS%%": tools,
        'href="/manifest.webmanifest"': f'href="/{lang}/manifest.webmanifest"',
    }
    for k, v in rep.items():
        out = out.replace(k, v)
    assert "%%" not in out, f"unfilled placeholder in {lang}/{slug}"
    return out


def manifest(lang):
    L = LANGS[lang]
    return {
        "name": f'{L["brand"]} — {L["seo"]["tool"].replace("{p}", "Video")}' if lang != "ar" else "حمّل — تحميل الفيديوهات",
        "short_name": L["brand"], "start_url": f"/{lang}/", "scope": "/", "id": f"/{lang}/",
        "display": "standalone", "dir": L["dir"], "lang": lang,
        "background_color": "#f4f6f6", "theme_color": "#3f7a76",
        "icons": [{"src": f"/icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any maskable"} for s in (192, 512)],
        "share_target": {"action": f"/{lang}/", "method": "GET", "params": {"title": "title", "text": "text", "url": "url"}},
    }


def main():
    count = 0
    for lang in LANGS:
        shutil.rmtree(os.path.join(OUT, lang), ignore_errors=True)
        for slug in PAGES:
            d = os.path.join(OUT, lang, slug)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
                f.write(render(lang, slug))
            count += 1
        with open(os.path.join(OUT, lang, "manifest.webmanifest"), "w", encoding="utf-8") as f:
            json.dump(manifest(lang), f, ensure_ascii=False, indent=1)

    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for slug in PAGES:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{url(l, slug)}"/>' for l in LANGS)
        alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{url(DEFAULT_LANG, slug)}"/>'
        for lang in LANGS:
            sm.append(f"<url><loc>{url(lang, slug)}</loc><lastmod>{today}</lastmod>"
                      f"<priority>{'1.0' if not slug else '0.8'}</priority>{alts}</url>")
    sm.append("</urlset>")
    open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm))
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {SITE}/sitemap.xml\n")
    print(f"built {count} pages in {len(LANGS)} languages for {SITE}")


if __name__ == "__main__":
    main()
