#!/usr/bin/env python3
"""Static generator: i18n/*.json + site/ assets -> dist/. Standard library only."""
import html, json, pathlib, shutil

import legal_pages

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "dist"
SITE_URL = "https://dreamference.ai"
NAME = "Dreamference"
RAGON = "https://ragon.dreamference.ai"
REPO = "https://github.com/dreamference/ragon"
HELLO = "hello@dreamference.ai"
CAREERS = "careers@dreamference.ai"
PAPER_SHA = "a674b10631c4b91e518f8a3a3cddd3e218649a4453d75e3d30b96127c13c084e"
PAPER_TITLE = "Ragon: AI on hardware you own"

LANGUAGES = json.loads((ROOT / "i18n" / "languages.json").read_text(encoding="utf-8"))
PAGE_SLUGS = [
    ("index.html", ""),
    ("ragon/index.html", "ragon/"),
    ("research/index.html", "research/"),
    ("company/index.html", "company/"),
    ("news/index.html", "news/"),
    ("careers/index.html", "careers/"),
    ("legal/imprint/index.html", "legal/imprint/"),
    ("legal/privacy/index.html", "legal/privacy/"),
    ("404.html", "404.html"),
]


def rbrb_chart(t):
    pts = json.loads((ROOT / "data" / "rbrb.json").read_text(encoding="utf-8"))["points"]
    W, H, L, B, T = 420, 220, 44, 36, 14
    mx = max(p["rbrb_share"] for p in pts) * 1.25 or 1
    xs = [L + i * (W - L - 24) / max(1, len(pts) - 1) for i in range(len(pts))]
    ys = [T + (H - T - B) * (1 - p["rbrb_share"] / mx) for p in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{"var(--card)" if "provisional" in str(p.get("notes", "")).lower() else "var(--accent)"}" stroke="var(--accent)" stroke-width="2"/>'
        f'<text x="{x:.1f}" y="{H - 18}" text-anchor="middle" font-size="13" fill="var(--ink-soft)">{p["week"][-3:]}</text>'
        for x, y, p in zip(xs, ys, pts))
    ticks = "".join(
        f'<line x1="{L}" x2="{W}" y1="{T + (H - T - B) * (1 - f):.1f}" y2="{T + (H - T - B) * (1 - f):.1f}" stroke="var(--line)"/>'
        f'<text x="{L - 8}" y="{T + (H - T - B) * (1 - f) + 4:.1f}" text-anchor="end" font-size="13" fill="var(--ink-soft)">{round(mx * f * 100)}%</text>'
        for f in (0, .5, 1))
    prov = [p["week"] for p in pts if "provisional" in str(p.get("notes", "")).lower()]
    prov_suffix = t["rbrb.provisional_suffix"]
    rows = "".join(
        f'<tr><td>{p["week"]}{prov_suffix if p["week"] in prov else ""}</td><td>{p["rbrb_share"] * 100:.1f}%</td></tr>'
        for p in pts)
    summ = t["rbrb.svg_title"].format(
        first=pts[0]["week"],
        last=pts[-1]["week"],
        min_pct=f"{pts[0]['rbrb_share'] * 100:.0f}",
        max_pct=f"{max(p['rbrb_share'] for p in pts) * 100:.0f}",
        prov=", ".join(prov) or t["rbrb.none"],
    )
    return (
        f'<figure><svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="rbrb-t" style="width:100%;height:auto">'
        f'<title id="rbrb-t">{html.escape(summ)}</title>{ticks}'
        f'<polyline points="{line}" fill="none" stroke="var(--accent)" stroke-width="2.5"/>{dots}</svg>'
        f'<figcaption>{t["rbrb.figcaption"]}</figcaption>'
        f'<details><summary>{html.escape(t["rbrb.table_summary"])}</summary>'
        f'<div class="tablewrap"><table><thead><tr><th>{html.escape(t["rbrb.th_week"])}</th><th>{html.escape(t["rbrb.th_share"])}</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div></details></figure>'
    )


MARK = ('<svg viewBox="0 0 76 62" aria-hidden="true" focusable="false"><g stroke="currentColor" stroke-width="8" '
        'stroke-linecap="round" fill="none"><line x1="14" y1="12" x2="68" y2="8"/>'
        '<line x1="6" y1="31" x2="62" y2="27" opacity=".55"/><line x1="22" y1="50" x2="66" y2="46" opacity=".3"/></g></svg>')

MENU_ICON = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
             'stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def rel(depth):
    return "../" * depth


def lang_url_path(code, slug):
    return f"/{slug}" if code == "en" else f"/{code}/{slug}"


def plans_url(code):
    """The support plans and prices on the Ragon site, in the reader's language."""
    return f"{RAGON}/#companies" if code == "en" else f"{RAGON}/{code}/#companies"


def link(href, lang_depth):
    return href if href.startswith(("http", "mailto:", "/")) else rel(lang_depth) + href


# English only (like /legal/): planned, never written as done.
ROADMAP_COMPLIANCE = (
    "Not yet released: features that help you meet the EU AI Act, ISO/IEC 42001 and the NIST AI Risk Management "
    "Framework. An activity record, a model inventory and a compliance pack are planned for 0.9.14; data rules, a use-case "
    "register and further features are planned for 0.9.15 to 0.9.16."
)


def card(t, title, text, href, meta=""):
    m = f'<span class="meta">{meta}</span>' if meta else ""
    aria = t["ui.read_more_aria"].format(title=title)
    return f'<article class="card">{m}<h3>{title}</h3><p>{text}</p><a class="more" href="{href}" aria-label="{aria}">{t["ui.read_more"]}</a></article>'


def hero(eyebrow, h1, lede, extra=""):
    lede_html = f'<p class="lede">{lede}</p>' if lede else ""
    return f'<section class="hero"><div class="wrap"><p class="eyebrow">{eyebrow}</p><h1>{h1}</h1>{lede_html}{extra}</div></section>'


def prose(inner):
    return f'<section><div class="wrap"><div class="prose">{inner}</div></div></section>'


def render_page(lang_info, t, slug, title, desc, body, page_depth, current=None, active_langs=None):
    code = lang_info["code"]
    html_lang = lang_info["html"]
    direction = lang_info["dir"]
    site_depth = page_depth if code == "en" else page_depth + 1
    is_404 = slug == "404.html"
    sr = "/" if is_404 else rel(site_depth)
    lr = (f"/{code}/" if code != "en" else "/") if is_404 else rel(page_depth)

    nav_items = [
        ("ragon/", t["nav.product"]),
        ("research/", t["nav.research"]),
        ("news/", t["nav.news"]),
        ("company/", t["nav.company"]),
        ("careers/", t["nav.careers"]),
        (plans_url(code), t["nav.plans"]),
    ]
    foot_groups = [
        (t["foot.g_product"], [("ragon/", "Ragon"), (RAGON + "/docs/", t["foot.docs"]), (REPO + "/releases", t["foot.releases"])]),
        (t["foot.g_research"], [("research/", t["foot.research_notes"]), ("news/", t["foot.news"])]),
        (t["foot.g_company"], [("company/", t["foot.about"]), ("careers/", t["foot.careers"]), ("mailto:" + HELLO, t["foot.contact"]), (REPO, "GitHub")]),
        (t["foot.g_legal"], [(sr + "legal/", t["foot.g_legal"]), ("legal/imprint/", t["foot.imprint"]), ("legal/privacy/", t["foot.privacy"]), (REPO + "/blob/main/SECURITY.md", t["foot.security"])]),
    ]

    nav = "".join(
        f'<li><a href="{h if h.startswith("http") else lr + h}"{" aria-current=page" if h == current else ""}>{html.escape(label)}</a></li>'
        for h, label in nav_items
    )
    foot = "".join(
        f'<div><h2>{html.escape(g)}</h2><ul>'
        + "".join(f'<li><a href="{(h if h.startswith(("http", "mailto:", ".", "/")) else lr + h)}">{html.escape(lbl)}</a></li>' for h, lbl in ls)
        + "</ul></div>"
        for g, ls in foot_groups
    )

    canonical_url = SITE_URL + lang_url_path(code, slug)
    langs_for_links = active_langs or LANGUAGES
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{l["html"]}" href="{SITE_URL}{lang_url_path(l["code"], slug)}">'
        for l in langs_for_links
    ) + f'\n<link rel="alternate" hreflang="x-default" href="{SITE_URL}{lang_url_path("en", slug)}">'

    picker_links = "".join(
        f'<a href="{lang_url_path(l["code"], slug)}" data-lang="{l["code"]}" hreflang="{l["html"]}" lang="{l["html"]}"'
        + (f' dir="{l["dir"]}"' if l["dir"] == "rtl" else "")
        + (' aria-current="true"' if l["code"] == code else "")
        + f'>{l["name"]}</a>'
        for l in langs_for_links
    )
    lang_summary_aria = html.escape(f'{t["ui.lang_label"]}: {lang_info["name"]}')
    lang_group_aria = html.escape(t["ui.lang_label"])

    return f'''<!doctype html>
<html lang="{html_lang}" dir="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="color-scheme" content="light">
<link rel="canonical" href="{canonical_url}">
{alternates}
<link rel="icon" href="{sr}favicon.svg" type="image/svg+xml">
<link rel="preload" href="{sr}fonts/source-serif-4-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{sr}style.css">
<script src="{sr}theme.js"></script>
</head>
<body>
<a class="skip" href="#main">{html.escape(t["ui.skip"])}</a>
<header class="site"><div class="wrap">
<a class="brand" href="{lr}">{MARK}<span>{NAME}</span></a>
<button class="menu-toggle" type="button" aria-expanded="false" aria-label="{html.escape(t["ui.menu_aria"])}">{MENU_ICON}</button>
<div class="bar">
<nav class="main" aria-label="{html.escape(t["ui.nav_aria"])}"><ul>{nav}</ul></nav>
<details class="lang"><summary class="lang-btn" aria-label="{lang_summary_aria}"><span>{lang_info["name"]}</span></summary><div class="lang-list" role="group" aria-label="{lang_group_aria}">{picker_links}</div></details>
<button class="theme" type="button" aria-pressed="false" aria-label="{html.escape(t["ui.theme_dark_aria"])}">{html.escape(t["ui.theme_btn"])}</button>
</div>
</div></header>
<main id="main">
{body}
</main>
<footer class="site"><div class="wrap">
<div class="cols">{foot}</div>
<div class="fine"><a class="brand" href="{lr}">{MARK}<span>{NAME}</span></a>
<span>{html.escape(t["ui.fine"])}</span></div>
</div></footer>
</body>
</html>
'''


def build_pages_for_lang(lang_info, t):
    code = lang_info["code"]
    site_depth_1 = 1 if code == "en" else 2
    paper_href = rel(site_depth_1) + "papers/ragon.pdf"
    paper_journal_href = rel(site_depth_1) + "papers/ragon-journal.pdf"
    paper_prev24_href = rel(site_depth_1) + "papers/ragon-2026-12-24.pdf"
    paper_prev_href = rel(site_depth_1) + "papers/ragon-2026-12-23.pdf"
    paper_oct_href = rel(site_depth_1) + "papers/ragon-2026-10.pdf"
    paper_h3 = (
        f"<h3>{PAPER_TITLE}</h3>"
        if code == "en"
        else f'<h3 lang="en" dir="ltr">{PAPER_TITLE}</h3>'
    )
    paper_btn_attrs = "" if code == "en" else ' hreflang="en"'
    ragon_site_url = f"{RAGON}/" if code == "en" else f"{RAGON}/{code}/"
    home_url = "/" if code == "en" else f"/{code}/"

    pages = {}

    # ---- Home
    pages["index.html"] = dict(
        slug="",
        depth=0,
        current=None,
        title=t["home.title"],
        desc=t["home.desc"],
        body=hero(
            "Dreamference",
            t["home.h1"],
            t["home.lede"],
            f'<div class="btns"><a class="btn" href="ragon/">{html.escape(t["home.btn_ragon"])}</a>'
            f'<a class="btn ghost" href="company/">{html.escape(t["home.btn_company"])}</a>'
            f'<a class="btn ghost" href="{plans_url(code)}">{html.escape(t["nav.plans"])}</a></div>'
            f'<p class="prev"><a href="{rel(site_depth_1 - 1)}papers/ragon.pdf"{paper_btn_attrs}>{html.escape(t["research.btn_whitepaper"])}</a></p>',
        )
        + f'''<hr class="rule">
<section><div class="wrap"><p class="eyebrow">{html.escape(t["home.latest_eyebrow"])}</p><h2>{html.escape(t["home.latest_h2"])}</h2>
<div class="grid">
'''
        + card(t, t["home.rel_099_title"], t["home.rel_099_text"], "news/", t["home.rel_099_date"])
        + card(t, t["home.rel_0981_title"], t["home.rel_0981_text"], "news/", t["home.rel_0981_date"])
        + card(t, t["home.rel_098_title"], t["home.rel_098_text"], "news/", t["home.rel_098_date"])
        + f'''</div></div></section>
<section class="band"><div class="wrap split"><div><p class="eyebrow">{html.escape(t["home.how_eyebrow"])}</p><h2>{html.escape(t["home.how_h2"])}</h2></div>
<div><p class="lede">{html.escape(t["home.how_lede"])}</p>
<div class="stats" style="margin-top:2rem"><div class="stat"><b>0</b><span>{html.escape(t["home.stat_0"])}</span></div>
<div class="stat"><b>$0</b><span>{html.escape(t["home.stat_usd0"])}</span></div><div class="stat"><b>AGPL</b><span>{html.escape(t["home.stat_agpl"])}</span></div></div></div></div></section>
<section><div class="wrap"><p class="eyebrow">{html.escape(t["home.explore_eyebrow"])}</p><h2>{html.escape(t["home.explore_h2"])}</h2><div class="grid">'''
        + card(t, "Ragon", t["home.card_ragon_text"], "ragon/")
        + card(t, t["home.card_research_title"], t["home.card_research_text"], "research/")
        + card(t, t["home.card_company_title"], t["home.card_company_text"], "company/")
        + card(t, t["home.card_careers_title"], t["home.card_careers_text"], "careers/")
        + "</div></div></section>",
    )

    # ---- Product (Ragon)
    pages["ragon/index.html"] = dict(
        slug="ragon/",
        depth=1,
        current="ragon/",
        title=t["product.title"],
        desc=t["product.desc"],
        body=hero(
            html.escape(t["product.eyebrow"]),
            "Ragon",
            html.escape(t["product.lede"]),
            f'<div class="btns"><a class="btn" href="{ragon_site_url}">{html.escape(t["product.btn_site"])}</a>'
            f'<a class="btn ghost" href="{RAGON}/docs/get-started/installation/">{html.escape(t["product.btn_install"])}</a></div>',
        )
        + f'<section><div class="wrap"><h2>{html.escape(t["product.what_h2"])}</h2><div class="grid">'
        + card(t, html.escape(t["product.c1_title"]), html.escape(t["product.c1_text"]), f"{RAGON}/docs/reference/privacy/")
        + card(t, html.escape(t["product.c2_title"]), html.escape(t["product.c2_text"]), REPO)
        + card(t, html.escape(t["product.c3_title"]), html.escape(t["product.c3_text"]), f"{RAGON}/docs/reference/privacy/")
        + card(t, html.escape(t["product.c4_title"]), html.escape(t["product.c4_text"]), f"{RAGON}/docs/")
        + "</div></div></section>"
        + (f'<section><div class="wrap"><h2>Compliance, planned</h2><p>{html.escape(ROADMAP_COMPLIANCE)}</p></div></section>' if code == "en" else ""),
    )

    # ---- Research
    pages["research/index.html"] = dict(
        slug="research/",
        depth=1,
        current="research/",
        title=t["research.title"],
        desc=t["research.desc"],
        body=hero(html.escape(t["research.eyebrow"]), html.escape(t["research.h1"]), html.escape(t["research.lede"]),
                   f'<p class="prev"><a href="{paper_href}"{paper_btn_attrs}>{html.escape(t["research.btn_whitepaper"])}</a></p>')
        + f'<section><div class="wrap"><h2>{html.escape(t["research.paper_h2"])}</h2><div class="split"><div><p class="eyebrow">{t["research.paper_eyebrow"]}</p>'
        + f'{paper_h3}<p>{html.escape(t["research.paper_by"])}</p>'
        + f'<div class="btns"><a class="btn" href="{paper_href}"{paper_btn_attrs}>{html.escape(t["research.paper_btn"])}</a></div>'
        + f'<p class="prev"><a href="{paper_journal_href}"{paper_btn_attrs}>{html.escape(t["research.paper_journal"])}</a></p>'
        + f'<p class="prev"><a href="{paper_prev24_href}"{paper_btn_attrs}>{html.escape(t["research.paper_prev_24"])}</a></p>'
        + f'<p class="prev"><a href="{paper_prev_href}"{paper_btn_attrs}>{html.escape(t["research.paper_prev"])}</a></p>'
        + f'<p class="prev"><a href="{paper_oct_href}"{paper_btn_attrs}>{html.escape(t["research.paper_prev_oct"])}</a></p></div>'
        + f'<div class="prose"><h3>{html.escape(t["research.abstract_h3"])}</h3><p>{html.escape(t["research.abstract_p1"])}</p>'
        + f'<p>{html.escape(t["research.abstract_p2"])}</p></div></div></div></section>'
        + f'<section><div class="wrap"><h2>{html.escape(t["research.rbrb_h2"])}</h2><p class="lede">{t["research.rbrb_lede"]}</p>'
        + rbrb_chart(t)
        + f'<p><a href="https://github.com/dreamference/rbrb/blob/main/docs/rbrb.json">{html.escape(t["research.rbrb_json_link"])}</a></p></div></section>'
        + f'<section><div class="wrap"><h2>{html.escape(t["research.bench_h2"])}</h2><div class="grid">'
        + card(t, html.escape(t["research.bench_c1_title"]), html.escape(t["research.bench_c1_text"]), f"{RAGON}/docs/reference/benchmarks/", html.escape(t["research.bench_c1_meta"]))
        + card(t, html.escape(t["research.bench_c2_title"]), html.escape(t["research.bench_c2_text"]), f"{RAGON}/docs/reference/architecture/", html.escape(t["research.bench_c2_meta"]))
        + "</div></div></section>",
    )

    # ---- Company
    contact_html = t["company.contact_html"].format(
        hello=HELLO,
        issues=f"{REPO}/issues",
        security=f"{REPO}/blob/main/SECURITY.md",
    )
    pages["company/index.html"] = dict(
        slug="company/",
        depth=1,
        current="company/",
        title=t["company.title"],
        desc=t["company.desc"],
        body=hero(html.escape(t["company.eyebrow"]), html.escape(t["company.h1"]), html.escape(t["company.lede"]))
        + prose(
            f'<h2>{html.escape(t["company.mission_h2"])}</h2><p>{html.escape(t["company.mission_p"])}</p>\n'
            f'<h2>{html.escape(t["company.how_h2"])}</h2><ul><li>{html.escape(t["company.how_li1"])}</li>\n'
            f'<li>{html.escape(t["company.how_li2"])}</li>\n'
            f'<li>{html.escape(t["company.how_li3"])}</li></ul>\n'
            f'<h2>{html.escape(t["company.principles_h2"])}</h2><ul><li>{html.escape(t["company.principles_li1"])}</li>\n'
            f'<li>{html.escape(t["company.principles_li2"])}</li><li>{html.escape(t["company.principles_li3"])}</li></ul>\n'
            f'<h2>{html.escape(t["company.contact_h2"])}</h2><p>{contact_html}</p>'
        ),
    )

    # ---- News
    news_items = [
        ("2026-11-29", t["news.r1_date"], t["news.r1_title"], t["news.r1_text"]),
        ("2026-11-21", t["news.r2_date"], t["news.r2_title"], t["news.r2_text"]),
        ("2026-11-20", t["news.r3_date"], t["news.r3_title"], t["news.r3_text"]),
    ]
    pages["news/index.html"] = dict(
        slug="news/",
        depth=1,
        current="news/",
        title=t["news.title"],
        desc=t["news.desc"],
        body=hero(html.escape(t["news.eyebrow"]), html.escape(t["news.h1"]), html.escape(t["news.lede"]))
        + f'<section><div class="wrap"><h2>{html.escape(t["news.releases_h2"])}</h2><ol class="list">'
        + "".join(
            f'<li><time datetime="{iso}">{html.escape(date_str)}</time><div><h3>{title_html}</h3><p>{html.escape(txt)}</p></div></li>'
            for iso, date_str, title_html, txt in news_items
        )
        + f'</ol><p><a href="{REPO}/blob/main/CHANGELOG.md">{html.escape(t["news.changelog_link"])}</a></p></div></section>',
    )

    # ---- Careers
    careers_p1 = t["careers.p1_html"].format(careers=CAREERS)
    careers_p2 = t["careers.p2_html"].format(contributing=f"{REPO}/blob/main/CONTRIBUTING.md")
    pages["careers/index.html"] = dict(
        slug="careers/",
        depth=1,
        current="careers/",
        title=t["careers.title"],
        desc=t["careers.desc"],
        body=hero(html.escape(t["careers.eyebrow"]), html.escape(t["careers.h1"]), html.escape(t["careers.lede"]))
        + prose(f"<p>{careers_p1}</p>\n<p>{careers_p2}</p>"),
    )

    # ---- Legal: Imprint & Privacy
    imprint_note = (
        ""
        if code == "en"
        else f'<p class="legal-note">{t["legal.english_governs_html"].format(en_href="/legal/imprint/")}</p>'
    )
    imprint_contact = t["imprint.contact_html"].format(hello=HELLO)
    pages["legal/imprint/index.html"] = dict(
        slug="legal/imprint/",
        depth=2,
        current=None,
        title=t["imprint.title"],
        desc=t["imprint.desc"],
        body=hero(html.escape(t["ui.legal_eyebrow"]), html.escape(t["imprint.h1"]), "")
        + prose(f"{imprint_note}<p>Dreamference, Inc.</p><p>{imprint_contact}</p>"),
    )

    privacy_note = (
        ""
        if code == "en"
        else f'<p class="legal-note">{t["legal.english_governs_html"].format(en_href="/legal/privacy/")}</p>'
    )
    privacy_p3 = t["privacy.p3_html"].format(hello=HELLO)
    privacy_p4 = t["privacy.p4_html"].format(privacy_ref=f"{RAGON}/docs/reference/privacy/")
    pages["legal/privacy/index.html"] = dict(
        slug="legal/privacy/",
        depth=2,
        current=None,
        title=t["privacy.title"],
        desc=t["privacy.desc"],
        body=hero(html.escape(t["ui.legal_eyebrow"]), html.escape(t["privacy.h1"]), "")
        + prose(f"{privacy_note}<p>{t['privacy.p1']}</p><p>{html.escape(t['privacy.p2'])}</p><p>{privacy_p3}</p><p>{privacy_p4}</p>"),
    )

    # ---- 404
    pages["404.html"] = dict(
        slug="404.html",
        depth=0,
        current=None,
        title=t["notfound.title"],
        desc=t["notfound.desc"],
        body=hero(
            "404",
            html.escape(t["notfound.h1"]),
            html.escape(t["notfound.lede"]),
            f'<div class="btns"><a class="btn" href="{home_url}">{html.escape(t["notfound.btn_home"])}</a></div>',
        ),
    )

    return pages


def build_sitemap(active_langs):
    urls = []
    for _, slug in PAGE_SLUGS:
        if slug == "404.html":
            continue
        for l in active_langs:
            loc = SITE_URL + lang_url_path(l["code"], slug)
            urls.append(f"  <url><loc>{html.escape(loc)}</loc></url>")
    urls += [f"  <url><loc>{SITE_URL}/{slug}</loc></url>" for slug, *_ in legal_pages.PAGES]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "site", OUT)
    (OUT / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 76 62"><g stroke="#242a32" stroke-width="8" '
        'stroke-linecap="round" fill="none"><line x1="14" y1="12" x2="68" y2="8"/>'
        '<line x1="6" y1="31" x2="62" y2="27" opacity=".55"/><line x1="22" y1="50" x2="66" y2="46" opacity=".3"/></g></svg>',
        encoding="utf-8",
    )

    active_langs = [l for l in LANGUAGES if (ROOT / "i18n" / f'{l["code"]}.json').exists()]
    total = 0
    for lang_info in active_langs:
        code = lang_info["code"]
        t = json.loads((ROOT / "i18n" / f"{code}.json").read_text(encoding="utf-8"))
        pages = build_pages_for_lang(lang_info, t)
        prefix = OUT if code == "en" else OUT / code
        for rel_file, d in pages.items():
            f = prefix / rel_file
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(
                render_page(lang_info, t, d["slug"], d["title"], d["desc"], d["body"], d["depth"], d["current"], active_langs),
                encoding="utf-8",
            )
            total += 1

        if code == "en":
            # The company papers exist in English only, the binding text.
            for slug, heading, desc, body in legal_pages.PAGES:
                depth = slug.count("/")
                f = OUT / slug / "index.html"
                f.parent.mkdir(parents=True, exist_ok=True)
                page = hero(html.escape(t["ui.legal_eyebrow"]), heading, "") + prose(body())
                f.write_text(
                    render_page(lang_info, t, slug, f"{heading} | {NAME}", desc, page, depth, None, [lang_info]),
                    encoding="utf-8",
                )
                total += 1

    (OUT / "sitemap.xml").write_text(build_sitemap(active_langs), encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"built {total} pages across {len(active_langs)} languages into {OUT}")


if __name__ == "__main__":
    main()
