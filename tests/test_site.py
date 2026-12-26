import contextlib, fcntl, functools, hashlib, html, http.server, json, os, pathlib, re, shutil, socket, subprocess, sys, tempfile, threading, time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
subprocess.run([sys.executable, str(ROOT / "build.py")], check=True, capture_output=True)
DIST = ROOT / "dist"
PAGES = sorted(DIST.rglob("*.html"))
LEGAL_SLUGS = ["legal/", "legal/support-terms/", "legal/data-processing/", "legal/licences/", "legal/lifecycle/"]
LEGAL_FILES = [(slug + "index.html", slug) for slug in LEGAL_SLUGS]  # English only
LANGUAGES = json.loads((ROOT / "i18n" / "languages.json").read_text(encoding="utf-8"))
LANG_BY_CODE = {l["code"]: l for l in LANGUAGES}
EN_I18N = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))
FORBID = ["anthr" + "opic", "cla" + "ude"]
# The one sentence that may name the two companies: the goal sentence in the English abstract of the research page, once.
GOAL = "Match Anthr" + "opic and Open" + "AI on hardware you own."
GOAL_PAGE = "research/index.html"
GOAL_SOURCE = "i18n/en.json"


def forbidden_hits(text, where):
    """Forbidden words left in text after the goal sentence is allowed where it is allowed (and only once there)."""
    low = text.lower()
    n = text.count(GOAL)
    if where in (GOAL_PAGE, GOAL_SOURCE):
        if n > 1:
            return ["goal sentence twice"]
        low = text.replace(GOAL, "").lower()
    elif n:
        return ["goal sentence outside the research page"]
    return [w for w in FORBID if w in low]

EXPECTED_LANG_CODES = ["en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "mr", "vi", "te", "sw", "ha", "tr"]
PAGE_FILES = [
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

# SHA-256 digests of English <title> + <meta name="description"> + <main id="main">...</main> from commit 118fd91
ENGLISH_MAIN_HASHES = {
    "index.html": "42877eec59637812a579217ba43e26b35c3308c570c121dc1c51a16e4c0f2e88",
    "ragon/index.html": "a22a5e390a54fe3b684f0cbd6942922beead2c9a0ffd5d2f21e7f733445e8426",
    "research/index.html": "47eea302e95551ec5e27a544e9cdf6da6d6a65416ca173dfa718b2a964a1304f",
    "company/index.html": "a49668839fbaeb5f0084cc3b0008421173ee213f4709cb3d88db250c7560ae98",
    "news/index.html": "1c291ef743574cecfcab164ccf4bc2c37418cc4ea3713b2fe73431734fc67072",
    "careers/index.html": "58f732a2f14885486e03f74bf12afa5148fcb16d5cf0b7223ad4d8bc0a9ebf87",
    "legal/imprint/index.html": "948643bd253c4e5e2765e8dd23a345e105864e9e3de785bb2d219458aaaedb3d",
    "legal/privacy/index.html": "de39379d6707d5076e62fc462c8119905fe9601d8058428114c3660791d311f0",
    "404.html": "0d53c1db7679831701a3c19b51c5b1971c0a73df95ad66da617e160b73f4c672",
}

RELEASE_TITLE_KEYS = {
    "home.rel_099_title",
    "home.rel_0981_title",
    "home.rel_098_title",
    "news.r1_title",
    "news.r2_title",
    "news.r3_title",
}

# Genuine 1-word dictionary cognates shared between English and specific Latin-script languages
GENUINE_COGNATES = {
    "de": {"Mission", "Benchmark"},
    "es": {"Legal", "(provisional)"},
    "fr": {"Menu", "Documentation", "Contact", "Architecture", "Mission", "Benchmark"},
    "pt": {"Menu", "Legal", "Benchmark"},
    "id": {"Menu", "Legal", "Benchmark", "per token", "29 November 2026", "21 November 2026", "20 November 2026"},
    "tr": {"Benchmark"},
    "vi": {"Menu", "Benchmark"},
    "sw": {"Menu", "Benchmark"},
    "ha": {"Menu", "Benchmark"},
    "pcm": {"Menu", "Product", "Research", "News", "Company", "Careers", "Legal", "Contact", "Releases", "Privacy", "Documentation", "Benchmark", "Reference", "Architecture", "Mission", "Principles", "Paper", "Abstract", "Imprint", "Home", "Week", "Share", "Theme", "Main", "Explore", "Latest", "About", "Privacy notice", "29 November 2026", "21 November 2026", "20 November 2026"},
}


class P(HTMLParser):
    VOID = {"meta", "link", "img", "br", "hr", "input"}

    def __init__(s):
        super().__init__()
        s.h1 = 0
        s.title = ""
        s.in_t = False
        s.refs = []
        s.ids = set()
        s.stack = []
        s.imgs = []
        s.lm = set()
        s.html_attrs = {}
        s.canonical = None
        s.alternates = {}
        s.picker_langs = []
        s.picker_current = []
        s.in_picker = 0

    def handle_starttag(s, t, a):
        a = dict(a)
        if t == "html":
            s.html_attrs = a
        if t == "h1":
            s.h1 += 1
        if t == "title":
            s.in_t = True
        if t == "link":
            if a.get("rel") == "canonical":
                s.canonical = a.get("href")
            elif a.get("rel") == "alternate" and "hreflang" in a:
                s.alternates[a["hreflang"]] = a.get("href")
        for k in ("href", "src"):
            if k in a:
                s.refs.append(a[k])
        if "id" in a:
            s.ids.add(a["id"])
        if t in ("main", "nav", "header", "footer"):
            s.lm.add(t)
        if t == "img":
            s.imgs.append(a.get("src", ""))
        if t == "details" and "lang" in a.get("class", "").split():
            s.in_picker = 1
        elif s.in_picker and t not in s.VOID:
            s.in_picker += 1
        if s.in_picker and t == "a" and "data-lang" in a:
            s.picker_langs.append((a["data-lang"], a.get("href", ""), a.get("hreflang", ""), a.get("dir", "")))
            if a.get("aria-current") == "true":
                s.picker_current.append(a["data-lang"])
        if t not in s.VOID:
            s.stack.append(t)

    def handle_endtag(s, t):
        if t == "title":
            s.in_t = False
        if t in s.VOID:
            return
        if s.in_picker:
            s.in_picker -= 1
        assert s.stack and s.stack[-1] == t, f"unbalanced </{t}> stack={s.stack[-3:]}"
        s.stack.pop()

    def handle_data(s, d):
        if s.in_t:
            s.title += d


def parse(f):
    p = P()
    p.feed(f.read_text(encoding="utf-8"))
    assert not p.stack, f"{f}: unclosed {p.stack}"
    return p


def page_lang_and_slug(f: pathlib.Path) -> tuple[str, str]:
    rel_parts = f.relative_to(DIST).parts
    if rel_parts[0] in LANG_BY_CODE and rel_parts[0] != "en":
        code = rel_parts[0]
        sub = "/".join(rel_parts[1:])
    else:
        code = "en"
        sub = "/".join(rel_parts)
    slug = dict(PAGE_FILES + LEGAL_FILES)[sub]
    return code, slug


def test_pages_exist_all_20_languages_and_sitemap():
    assert [l["code"] for l in LANGUAGES] == EXPECTED_LANG_CODES
    names = {str(f.relative_to(DIST)) for f in PAGES}
    expected = set()
    for code in EXPECTED_LANG_CODES:
        for rel_file, _ in PAGE_FILES:
            expected.add(rel_file if code == "en" else f"{code}/{rel_file}")
    expected |= {rel_file for rel_file, _ in LEGAL_FILES}
    assert names == expected, f"missing={expected - names}, extra={names - expected}"
    assert len(PAGES) == 20 * 9 + len(LEGAL_SLUGS)

    sitemap = DIST / "sitemap.xml"
    assert sitemap.exists()
    root = ET.fromstring(sitemap.read_text(encoding="utf-8"))
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text for el in root.findall("sm:url/sm:loc", ns)}
    expected_locs = set()
    for code in EXPECTED_LANG_CODES:
        for _, slug in PAGE_FILES:
            if slug == "404.html":
                continue
            prefix = "/" if code == "en" else f"/{code}/"
            expected_locs.add(f"https://dreamference.ai{prefix}{slug}")
    expected_locs |= {f"https://dreamference.ai/{slug}" for slug in LEGAL_SLUGS}
    assert locs == expected_locs
    assert all("404" not in u for u in locs)
    assert "Sitemap: https://dreamference.ai/sitemap.xml" in (DIST / "robots.txt").read_text(encoding="utf-8")


def test_english_text_unchanged():
    for rel_file, expected_sha in ENGLISH_MAIN_HASHES.items():
        t = (DIST / rel_file).read_text(encoding="utf-8")
        title = re.search(r"<title>.*?</title>", t, re.S).group(0)
        desc = re.search(r'<meta name="description"[^>]+>', t).group(0)
        main = re.search(r'<main id="main">.*?</main>', t, re.S).group(0)
        digest = hashlib.sha256((title + "\n" + desc + "\n" + main).encode("utf-8")).hexdigest()
        assert digest == expected_sha, f"English text changed in {rel_file}"
        assert "legal-note" not in main


def test_the_rbrb_data_link_points_to_the_data_repository():
    pages = [p for p in DIST.rglob("research/index.html") if "docs/rbrb.json" in p.read_text(encoding="utf-8")]
    assert len(pages) == len(LANGUAGES)
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert 'href="https://github.com/dreamference/rbrb/blob/main/docs/rbrb.json"' in text
        assert "dreamference/ragon/blob/main/docs/rbrb.json" not in text


def test_i18n_keys_complete_and_translated():
    en_keys = set(EN_I18N.keys())
    placeholder_re = re.compile(r"\{[a-z_]+\}")
    non_latin = {"zh", "hi", "ar", "bn", "ur", "ru", "ja", "mr", "te"}

    for l in LANGUAGES:
        code = l["code"]
        p = ROOT / "i18n" / f"{code}.json"
        assert p.exists(), f"missing i18n/{code}.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        assert set(data.keys()) == en_keys, f"{code}: key mismatch diff={set(data.keys()) ^ en_keys}"

        for k, val in data.items():
            assert isinstance(val, str) and val.strip(), f"{code}:{k} is empty"
            en_val = EN_I18N[k]
            assert set(placeholder_re.findall(val)) == set(placeholder_re.findall(en_val)), f"{code}:{k} placeholder mismatch"
            if code == "en" or k in RELEASE_TITLE_KEYS:
                continue
            allowed = GENUINE_COGNATES.get(code, set())
            if en_val.strip() in allowed:
                continue
            if len(en_val.split()) >= 3:
                assert val.strip() != en_val.strip(), f"{code}:{k} left untranslated: {val!r}"
            elif code in non_latin:
                assert val.strip() != en_val.strip(), f"{code}:{k} left in English in non-Latin language: {val!r}"
            else:
                assert val.strip() != en_val.strip(), f"{code}:{k} untranslated: {val!r}"

        if code != "en":
            # Fixed brand names preserved where required
            assert "Dreamference" in data["home.title"]
            assert "Dreamference, Inc." in data["home.desc"]
            assert "Ragon" in data["product.desc"]
            assert "DGX Spark" in data["product.lede"]
            # A language listed in pending.json still carries the earlier English text
            pending = json.loads((ROOT / "i18n" / "pending.json").read_text(encoding="utf-8"))
            if code not in pending.get("research.abstract_p1", []):
                assert "GB10" in data["research.abstract_p1"]
            # Joining machines is in test; every language names the release
            assert "0.9.12" in data["research.abstract_p2"]
            # Paper button and eyebrow mark the PDF as English (differs from plain "(PDF)")
            assert data["research.paper_btn"].strip() != EN_I18N["research.paper_btn"].strip()
            assert "href=\"{en_href}\"" in data["legal.english_governs_html"]
            assert "hreflang=\"en\"" in data["legal.english_governs_html"]


def test_one_h1_title_landmarks_lang_dir_hreflang_canonical_and_picker():
    paper_title = "Ragon: AI on hardware you own"
    for f in PAGES:
        p = parse(f)
        t = f.read_text(encoding="utf-8")
        code, slug = page_lang_and_slug(f)
        info = LANG_BY_CODE[code]

        assert p.h1 == 1, f
        assert p.title.strip(), f
        assert {"main", "nav", "header", "footer"} <= p.lm, f
        assert p.html_attrs.get("lang") == info["html"], (f, p.html_attrs)
        assert p.html_attrs.get("dir") == info["dir"], (f, p.html_attrs)

        expected_path = f"/{slug}" if code == "en" else f"/{code}/{slug}"
        assert p.canonical == f"https://dreamference.ai{expected_path}", (f, p.canonical)

        if slug in LEGAL_SLUGS:
            assert code == "en" and [c for c, _, _, _ in p.picker_langs] == ["en"], f
            assert set(p.alternates) == {"en", "x-default"}, f
            continue

        assert len(p.alternates) == 21, (f, len(p.alternates))
        assert p.alternates.get("x-default") == f"https://dreamference.ai/{slug}", f
        for l in LANGUAGES:
            lp = f"/{slug}" if l["code"] == "en" else f"/{l['code']}/{slug}"
            assert p.alternates.get(l["html"]) == f"https://dreamference.ai{lp}", (f, l["code"])

        # Picker has all 20 languages in order and marks current language
        assert [c for c, _, _, _ in p.picker_langs] == EXPECTED_LANG_CODES, f
        assert p.picker_current == [code], (f, p.picker_current)
        for lc, href, hl, d in p.picker_langs:
            li = LANG_BY_CODE[lc]
            lp = f"/{slug}" if lc == "en" else f"/{lc}/{slug}"
            assert href == lp and hl == li["html"], (f, lc, href, hl)
            if li["dir"] == "rtl":
                assert d == "rtl", (f, lc)

        # Page-specific invariants across all 19 translated languages
        if slug == "research/":
            assert paper_title in t, f
            assert 'papers/ragon.pdf"' in t and 'papers/ragon-2026-10.pdf"' in t, f
            assert 'papers/ragon-journal.pdf"' in t, f
            assert 'papers/ragon-2026-12-23.pdf"' in t, f
            assert 'papers/ragon-2026-12-24.pdf"' in t, f
            if code != "en":
                assert f'<h3 lang="en" dir="ltr">{paper_title}</h3>' in t, f
                assert 'papers/ragon.pdf" hreflang="en"' in t, f
                assert 'papers/ragon-2026-10.pdf" hreflang="en"' in t, f
        if slug in ("legal/imprint/", "legal/privacy/") and code != "en":
            assert 'class="legal-note"' in t and 'hreflang="en"' in t, f
        if slug == "legal/imprint/":
            assert "<p>Dreamference, Inc.</p>" in t, f
            assert "hello@dreamference.ai" in t, f
            prose_m = re.search(r'<div class="prose">(.*?)</div>', t, re.S).group(1)
            p_count = prose_m.count("<p")
            assert p_count == (2 if code == "en" else 3), (f, p_count)


def test_links_resolve():
    for f in PAGES:
        p = parse(f)
        for r in p.refs:
            if r.startswith(("http://", "https://", "mailto:")):
                continue
            if r.startswith("#"):
                assert r[1:] in p.ids, (f, r)
                continue
            clean = r.split("#")[0]
            path = DIST / clean.lstrip("/") if clean.startswith("/") else (f.parent / clean).resolve()
            if path.is_dir():
                path = path / "index.html"
            assert path.exists(), (f, r)


def test_front_page_and_menu_point_to_the_support_plans():
    for l in LANGUAGES:
        code = l["code"]
        page = (DIST / ("index.html" if code == "en" else f"{code}/index.html")).read_text(encoding="utf-8")
        i18n = json.loads((ROOT / "i18n" / f"{code}.json").read_text(encoding="utf-8"))
        target = "https://ragon.dreamference.ai/" + ("" if code == "en" else f"{code}/") + "#companies"
        link = f'href="{target}">{html.escape(i18n["nav.plans"])}</a>'
        header, main = page.split('<main id="main">', 1)
        assert link in header and link in main, code


def test_no_external_runtime_requests():
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r'<(script|link|img|iframe)[^>]+(src|href)="https?://[^"]*"[^>]*(rel="stylesheet"|src=)', t), f
        assert not re.search(r'<script[^>]+src="https?:', t), f
    css = (DIST / "style.css").read_text(encoding="utf-8")
    assert "http" not in css


def test_no_images_except_svg_and_fonts():
    for f in DIST.rglob("*"):
        if f.is_file():
            assert f.suffix in {".html", ".css", ".js", ".svg", ".woff2", ".txt", ".pdf", ".xml", ""}, f
    for f in PAGES:
        assert not parse(f).imgs, f


def test_no_reference_name():
    for f in list(ROOT.rglob("*")):
        if (
            f.is_file()
            and ".git" not in f.parts
            and f.suffix not in {".png", ".woff2", ".pyc", ".pdf"}
            and "__pycache__" not in f.parts
            and ".pytest_cache" not in f.parts
            and f.name != "test_site.py"
            and "dist" not in f.parts
        ):
            rel = f.relative_to(ROOT).as_posix()
            assert not forbidden_hits(f.read_text(errors="ignore"), rel), f
    for f in PAGES:
        rel = f.relative_to(DIST).as_posix()
        assert not forbidden_hits(f.read_text(encoding="utf-8"), rel), f
    assert (DIST / GOAL_PAGE).read_text(encoding="utf-8").count(html.escape(GOAL)) == 1


def test_goal_sentence_exception_is_exactly_one_sentence_on_one_page():
    page = "<p>We present Ragon. " + GOAL + " It runs here.</p>"
    assert forbidden_hits(page, GOAL_PAGE) == []
    assert forbidden_hits(page + " " + GOAL, GOAL_PAGE) == ["goal sentence twice"]
    assert forbidden_hits(page, "company/index.html") == ["goal sentence outside the research page"]
    assert forbidden_hits(page, "i18n/de.json") == ["goal sentence outside the research page"]
    for name in ("Anthr" + "opic", "Cla" + "ude", "anthr" + "opic"):
        assert forbidden_hits(page + " We beat " + name + " here.", GOAL_PAGE) == [name.lower() if name != "Cla" + "ude" else "cla" + "ude"]
    assert forbidden_hits("A near copy: Match Anthr" + "opic on hardware you own.", GOAL_PAGE) == ["anthr" + "opic"]


ROADMAP_LINE = (
    "Not yet released: features that help you meet the EU AI Act, ISO/IEC 42001 and the NIST AI Risk Management "
    "Framework. An activity record, a model inventory and a compliance pack are planned for 0.9.14; data rules, a use-case "
    "register and further features are planned for 0.9.15 to 0.9.16."
)


def test_compliance_roadmap_line_is_on_the_product_page_once_marked_planned():
    page = (DIST / "ragon/index.html").read_text(encoding="utf-8")
    assert page.count(html.escape(ROADMAP_LINE)) == 1
    line = ROADMAP_LINE.lower()
    assert line.startswith("not yet released") and "planned for" in line
    assert page.count("<h2>Compliance, planned</h2>") == 1
    for word in ("compliant", "certified", "certification", "certifies"):
        assert word not in line
    # nothing outside the line says the site is compliant or certified
    main = re.search(r'<main id="main">.*?</main>', page, re.S).group(0).lower()
    assert "compliant" not in main and "certified" not in main
    # English only: no other language page carries it
    assert sum(ROADMAP_LINE[:30] in f.read_text(encoding="utf-8") for f in PAGES) == 1


def test_no_placeholder_markers():
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        assert "OWNER" not in t and "data-owner" not in t and "Placeholder" not in t, f
        assert "TODO" not in t and "lorem" not in t.lower(), f


def test_css_has_both_themes_and_focus_and_rtl():
    css = (DIST / "style.css").read_text(encoding="utf-8")
    assert "[data-theme=dark]" in css and "prefers-color-scheme" not in css and "focus-visible" in css and "prefers-reduced-motion" in css
    assert "[dir=rtl]" in css


def test_light_is_the_default():
    js = (DIST / "theme.js").read_text(encoding="utf-8")
    assert "matchMedia" not in js and "localStorage.getItem" in js and 's==="dark"' in js
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        assert '<meta name="color-scheme" content="light">' in t and "data-theme=" not in t and 'aria-pressed="false"' in t, f


def test_whitepaper_link_on_front_page_and_top_of_research():
    for l in LANGUAGES:
        code = l["code"]
        base = DIST if code == "en" else DIST / code
        label = html.escape(json.loads((ROOT / "i18n" / f"{code}.json").read_text(encoding="utf-8"))["research.btn_whitepaper"])
        for page in (base / "index.html", base / "research" / "index.html"):
            t = page.read_text(encoding="utf-8")
            top = re.search(r'<section class="hero">.*?</section>', t, re.S).group(0)
            href = re.search(r'<a href="([^"]*papers/ragon\.pdf)"[^>]*>' + re.escape(label) + "</a>", top).group(1)
            assert (page.parent / href).resolve() == (DIST / "papers" / "ragon.pdf").resolve(), page

def test_pending_translations_name_real_keys_and_languages():
    pending = json.loads((ROOT / "i18n" / "pending.json").read_text(encoding="utf-8"))
    codes = {l["code"] for l in LANGUAGES} - {"en"}
    for key, langs in pending.items():
        if key != "_comment":
            assert key in EN_I18N and langs and set(langs) <= codes, key


def test_page_weight_budget():
    for f in PAGES:
        # The licence tables list some 190 components.
        limit = 80_000 if f.parent == DIST / "legal" / "licences" else 30_000
        assert f.stat().st_size < limit, f"{f}: {f.stat().st_size} bytes"
    assert (DIST / "style.css").stat().st_size < 12_000


def test_papers_are_the_checked_files_and_anonymous():
    papers = {
        "ragon.pdf": "324bb13e3ef44e2cf200906e6dd6beca1960749364871033c84e857b4c8f1c28",
        "ragon-journal.pdf": "a674b10631c4b91e518f8a3a3cddd3e218649a4453d75e3d30b96127c13c084e",
        "ragon-2026-12-24.pdf": "6d026dce9045dabb50f1d375bf2beaa5ac664ccd8e339b64518def421653d789",
        "ragon-2026-12-23.pdf": "7957bff0c902b0f523ce9cee27c3b052dc5f62719d6a742a17e82e44733cbb23",
        "ragon-2026-10.pdf": "8c07b5d9e3c2a0713ffe7060132bdb6a010ac61ed7a0bf074b65cc10aeefcecb",
    }
    assert {f.name for f in (DIST / "papers").iterdir()} == set(papers)
    for name, sha in papers.items():
        raw = (DIST / "papers" / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == sha, name
        for w in (b"klad" + b"ko", b"ideas" + b"inai", b"gmail" + b".com", b"/ho" + b"me/"):
            assert w not in raw.lower(), (name, w)


def test_mailboxes():
    for code in EXPECTED_LANG_CODES:
        base = DIST if code == "en" else DIST / code
        allt = "".join(f.read_text(encoding="utf-8") for f in base.glob("**/*.html") if code != "en" or f.relative_to(DIST).parts[0] not in LANG_BY_CODE)
        assert "careers@dreamference.ai" in allt and "hello@dreamference.ai" in allt, code


# ---- Headless browser checks (Chrome DevTools pipe, Python stdlib only) ----

class ChromePipe:
    def __init__(self, binary: str):
        self.profile = pathlib.Path(tempfile.mkdtemp(prefix="dfsite-chrome-"))
        to_r, self._to_w = os.pipe()
        self._from_r, from_w = os.pipe()

        def wire():
            r_dup = fcntl.fcntl(to_r, fcntl.F_DUPFD, 10)
            w_dup = fcntl.fcntl(from_w, fcntl.F_DUPFD, 10)
            os.dup2(r_dup, 3)
            os.dup2(w_dup, 4)

        self.proc = subprocess.Popen(
            [
                binary,
                "--no-sandbox",
                "--headless=new",
                "--remote-debugging-pipe",
                "--no-first-run",
                "--no-default-browser-check",
                "--password-store=basic",
                "--use-mock-keychain",
                "--disable-extensions",
                "--disable-background-networking",
                "--hide-scrollbars",
                f"--user-data-dir={self.profile}",
                "about:blank",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            preexec_fn=wire,
            close_fds=False,
        )
        os.close(to_r)
        os.close(from_w)
        self._id = 0
        self._lock = threading.Lock()
        self._cond = threading.Condition()
        self._ans = {}
        self._ev = []
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        buf = b""
        while True:
            try:
                chunk = os.read(self._from_r, 65536)
            except OSError:
                chunk = b""
            if not chunk:
                with self._cond:
                    self._ans[-1] = {"error": {"message": "pipe closed"}}
                    self._cond.notify_all()
                return
            *msgs, buf = (buf + chunk).split(b"\0")
            with self._cond:
                for raw in msgs:
                    m = json.loads(raw)
                    if "id" in m:
                        self._ans[m["id"]] = m
                    else:
                        self._ev.append(m)
                self._cond.notify_all()

    def send(self, method: str, params=None, session=None, timeout: float = 25.0):
        with self._lock:
            self._id += 1
            cid = self._id
        msg = {"id": cid, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        os.write(self._to_w, json.dumps(msg).encode() + b"\0")
        end = time.monotonic() + timeout
        with self._cond:
            while cid not in self._ans and -1 not in self._ans:
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError(method)
                self._cond.wait(left)
            ans = self._ans.pop(cid, None) or self._ans[-1]
        if "error" in ans:
            raise RuntimeError(f"{method}: {ans['error']}")
        return ans.get("result", {})

    def wait_event(self, session: str, method: str, since: int = 0, timeout: float = 25.0):
        end = time.monotonic() + timeout
        with self._cond:
            while True:
                for ev in self._ev[since:]:
                    if ev.get("sessionId") == session and ev.get("method") == method:
                        return ev
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError(f"event {method}")
                self._cond.wait(left)

    def event_mark(self) -> int:
        with self._cond:
            return len(self._ev)

    def close(self):
        with contextlib.suppress(Exception):
            self.send("Browser.close", timeout=4)
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        for fd in (self._to_w, self._from_r):
            with contextlib.suppress(OSError):
                os.close(fd)
        shutil.rmtree(self.profile, ignore_errors=True)


def _find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    return None


@pytest.fixture(scope="module")
def browser():
    b = _find_chrome()
    if not b:
        pytest.skip("no headless Chrome binary installed")
    c = ChromePipe(b)
    try:
        yield c
    finally:
        c.close()


@pytest.fixture(scope="module")
def site_server():
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(QuietHandler, directory=str(DIST))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.shutdown()
        srv.server_close()


HEADER_PROBE_JS = r"""
(() => {
  const header = document.querySelector('header.site');
  if (!header) return { error: 'no header' };
  const visible = (el) => {
    if (!el) return false;
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const hr = header.getBoundingClientRect();
  const brand = header.querySelector('.brand');
  const toggle = header.querySelector('.menu-toggle');
  const bar = header.querySelector('.bar');
  const compact = header.classList.contains('is-compact');
  const isOpen = header.classList.contains('is-open');
  const candidates = [];
  if (brand) candidates.push({ id: 'brand', kind: 'brand', el: brand });
  if (compact) {
    if (toggle) candidates.push({ id: 'toggle', kind: 'toggle', el: toggle });
  } else if (bar && visible(bar)) {
    for (const a of bar.querySelectorAll('nav.main a')) {
      candidates.push({ id: 'nav:' + a.textContent.trim(), kind: 'nav', el: a });
    }
    const langSum = bar.querySelector('details.lang > summary');
    if (langSum) candidates.push({ id: 'lang', kind: 'lang', el: langSum });
    const theme = bar.querySelector('.theme');
    if (theme) candidates.push({ id: 'theme', kind: 'theme', el: theme });
  }
  const items = [];
  for (const c of candidates) {
    if (!visible(c.el)) continue;
    const r = c.el.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(c.el);
    const tr = range.getBoundingClientRect();
    const internalClip = c.el.scrollWidth > c.el.clientWidth + 1.5 || c.el.scrollHeight > c.el.clientHeight + 2;
    const wrapped = tr.height > 30;
    items.push({
      id: c.id, kind: c.kind,
      left: r.left, right: r.right, top: r.top, bottom: r.bottom,
      width: r.width, height: r.height,
      internalClip, wrapped
    });
  }
  const EPS = 0.75;
  const overlaps = [];
  for (let i = 0; i < items.length; i++) {
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i], b = items[j];
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > EPS && oy > EPS) overlaps.push(`${a.id}<->${b.id}(${ox.toFixed(1)}px)`);
    }
  }
  const clipped = [];
  for (const it of items) {
    const reasons = [];
    if (it.left < -EPS || it.right > innerWidth + EPS) reasons.push('viewport-out');
    if (it.top < hr.top - EPS || (!isOpen && it.bottom > hr.bottom + EPS)) reasons.push('header-out');
    if (it.internalClip) reasons.push('internal-clip');
    if (it.wrapped) reasons.push('wrapped');
    if (reasons.length) clipped.push(`${it.id}:${reasons.join(',')}`);
  }
  const rows = [];
  for (const it of items) {
    const cy = (it.top + it.bottom) / 2;
    if (!rows.some((y) => Math.abs(y - cy) <= 12)) rows.push(cy);
  }
  const pageOverflow = document.documentElement.scrollWidth > innerWidth + 1;
  return {
    dir: getComputedStyle(document.body).direction,
    compact,
    rows: rows.length,
    pageOverflow,
    items,
    overlaps,
    clipped,
  };
})()
"""

SETTLE_JS = "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"


def _nav_tab(browser: ChromePipe, url: str, width: int = 1440):
    tid = browser.send("Target.createTarget", {"url": "about:blank"})["targetId"]
    sid = browser.send("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
    browser.send("Page.enable", session=sid)
    browser.send("Runtime.enable", session=sid)
    browser.send(
        "Emulation.setDeviceMetricsOverride",
        {"width": width, "height": 900, "deviceScaleFactor": 1, "mobile": width < 600},
        session=sid,
    )
    mark = browser.event_mark()
    browser.send("Page.navigate", {"url": url}, session=sid)
    browser.wait_event(sid, "Page.loadEventFired", since=mark)
    browser.send("Runtime.evaluate", {"expression": "document.fonts.ready", "awaitPromise": True}, session=sid)
    return tid, sid


def test_browser_header_no_overlap_360_to_1920_all_20_languages(browser, site_server):
    widths = (360, 390, 480, 768, 900, 1024, 1150, 1280, 1440, 1920)
    failures = []

    for l in LANGUAGES:
        code = l["code"]
        if code == "en":
            path = "/research/"
        elif code in ("ru", "id", "ar", "ur"):
            path = f"/{code}/research/"
        else:
            path = f"/{code}/"
        tid, sid = _nav_tab(browser, site_server + path, 1440)
        try:
            for theme in ("light", "dark"):
                browser.send(
                    "Runtime.evaluate",
                    {"expression": f"document.documentElement.dataset.theme={theme!r}"},
                    session=sid,
                )
                for w in widths:
                    browser.send(
                        "Emulation.setDeviceMetricsOverride",
                        {"width": w, "height": 900, "deviceScaleFactor": 1, "mobile": w < 600},
                        session=sid,
                    )
                    browser.send("Runtime.evaluate", {"expression": SETTLE_JS, "awaitPromise": True}, session=sid)
                    probe = browser.send(
                        "Runtime.evaluate",
                        {"expression": HEADER_PROBE_JS, "returnByValue": True},
                        session=sid,
                    )["result"]["value"]
                    lbl = f"{code}@{w}px({theme})"
                    if probe.get("error"):
                        failures.append(f"{lbl}: {probe['error']}")
                        continue
                    if probe["overlaps"]:
                        failures.append(f"{lbl}: overlaps={probe['overlaps']}")
                    if probe["clipped"]:
                        failures.append(f"{lbl}: clipped={probe['clipped']}")
                    if probe["rows"] != 1:
                        failures.append(f"{lbl}: rows={probe['rows']}")
                    if probe["pageOverflow"]:
                        failures.append(f"{lbl}: horizontal page overflow")

                    # Check LTR / RTL directional bar ordering
                    rtl = l["dir"] == "rtl"
                    items = probe["items"]
                    if probe["compact"]:
                        by_k = {it["kind"]: it for it in items}
                        br, tg = by_k.get("brand"), by_k.get("toggle")
                        if not (br and tg):
                            failures.append(f"{lbl}: missing brand/toggle in compact mode")
                        elif rtl and not (br["left"] >= tg["right"] - 1):
                            failures.append(f"{lbl}: RTL compact order wrong")
                        elif not rtl and not (br["right"] <= tg["left"] + 1):
                            failures.append(f"{lbl}: LTR compact order wrong")
                    else:
                        xs = [it["left"] for it in items]
                        if len(items) < 8:
                            failures.append(f"{lbl}: missing expanded items ({len(items)})")
                        elif rtl and xs != sorted(xs, reverse=True):
                            failures.append(f"{lbl}: RTL expanded order not strictly right-to-left: {xs}")
                        elif not rtl and xs != sorted(xs):
                            failures.append(f"{lbl}: LTR expanded order not strictly left-to-right: {xs}")

            # Open language dropdown at 1440px and check it stays inside viewport
            browser.send(
                "Emulation.setDeviceMetricsOverride",
                {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False},
                session=sid,
            )
            browser.send("Runtime.evaluate", {"expression": SETTLE_JS, "awaitPromise": True}, session=sid)
            dd = browser.send(
                "Runtime.evaluate",
                {
                    "expression": """(() => {
                      const d = document.querySelector('details.lang');
                      d.open = true;
                      const r = d.querySelector('.lang-list').getBoundingClientRect();
                      d.open = false;
                      return { left: r.left, right: r.right, width: r.width, vw: innerWidth };
                    })()""",
                    "returnByValue": True,
                },
                session=sid,
            )["result"]["value"]
            if dd["width"] <= 0 or dd["left"] < -1 or dd["right"] > dd["vw"] + 1:
                failures.append(f"{code}@1440px dropdown out of viewport: {dd}")

            # Open compact menu drawer at 360px and check drawer + picker stay inside viewport
            browser.send(
                "Emulation.setDeviceMetricsOverride",
                {"width": 360, "height": 900, "deviceScaleFactor": 1, "mobile": True},
                session=sid,
            )
            browser.send("Runtime.evaluate", {"expression": SETTLE_JS, "awaitPromise": True}, session=sid)
            drawer = browser.send(
                "Runtime.evaluate",
                {
                    "expression": """(() => {
                      const t = document.querySelector('.menu-toggle');
                      t.click();
                      const bar = document.querySelector('header.site .bar').getBoundingClientRect();
                      const d = document.querySelector('details.lang');
                      d.open = true;
                      const ll = d.querySelector('.lang-list').getBoundingClientRect();
                      d.open = false;
                      t.click();
                      return { barL: bar.left, barR: bar.right, llL: ll.left, llR: ll.right, vw: innerWidth };
                    })()""",
                    "returnByValue": True,
                },
                session=sid,
            )["result"]["value"]
            if drawer["barL"] < -1 or drawer["barR"] > drawer["vw"] + 1 or drawer["llL"] < -1 or drawer["llR"] > drawer["vw"] + 1:
                failures.append(f"{code}@360px drawer out of viewport: {drawer}")
        finally:
            browser.send("Target.closeTarget", {"targetId": tid})

    assert not failures, "\n".join(failures[:30])


def test_browser_rtl_pages_mirrored(browser, site_server):
    for code in ("ar", "ur"):
        tid, sid = _nav_tab(browser, f"{site_server}/{code}/research/", 1440)
        try:
            rtl_probe = browser.send(
                "Runtime.evaluate",
                {
                    "expression": """(() => {
                      const bodyDir = getComputedStyle(document.body).direction;
                      const h1 = document.querySelector('h1');
                      const wrap = h1.closest('.wrap').getBoundingClientRect();
                      const h1r = h1.getBoundingClientRect();
                      const moreAfter = getComputedStyle(document.querySelector('.card a.more'), '::after').content;
                      const svgDir = getComputedStyle(document.querySelector('figure svg')).direction;
                      const paperH3 = document.querySelector('section h3[lang="en"]');
                      const paperDir = paperH3 ? getComputedStyle(paperH3).direction : '';
                      return {
                        bodyDir,
                        rightGap: Math.abs(wrap.right - h1r.right),
                        leftGap: Math.abs(h1r.left - wrap.left),
                        moreAfter,
                        svgDir,
                        paperDir
                      };
                    })()""",
                    "returnByValue": True,
                },
                session=sid,
            )["result"]["value"]
            assert rtl_probe["bodyDir"] == "rtl", (code, rtl_probe)
            assert rtl_probe["rightGap"] <= 36, (code, rtl_probe)
            assert "\u2190" in rtl_probe["moreAfter"], (code, rtl_probe)
            assert rtl_probe["svgDir"] == "ltr", (code, rtl_probe)
            assert rtl_probe["paperDir"] == "ltr", (code, rtl_probe)
        finally:
            browser.send("Target.closeTarget", {"targetId": tid})


def test_browser_language_picker_remembered_no_auto_redirect_no_cookies(browser, site_server):
    tid = browser.send("Target.createTarget", {"url": "about:blank"})["targetId"]
    sid = browser.send("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
    try:
        browser.send("Page.enable", session=sid)
        browser.send("Runtime.enable", session=sid)
        browser.send("Network.enable", session=sid)
        # Simulate a French browser visiting for the first time: MUST stay in English (no automatic redirect)
        browser.send("Network.setExtraHTTPHeaders", {"headers": {"Accept-Language": "fr-FR,fr;q=0.9"}}, session=sid)
        with contextlib.suppress(Exception):
            browser.send("Emulation.setLocaleOverride", {"locale": "fr_FR"}, session=sid)

        mark = browser.event_mark()
        browser.send("Page.navigate", {"url": f"{site_server}/"}, session=sid)
        browser.wait_event(sid, "Page.loadEventFired", since=mark)
        first = browser.send(
            "Runtime.evaluate",
            {
                "expression": "({path: location.pathname, lang: document.documentElement.lang, cookie: document.cookie, saved: localStorage.getItem('df-lang')})",
                "returnByValue": True,
            },
            session=sid,
        )["result"]["value"]
        assert first["path"] == "/" and first["lang"] == "en" and first["cookie"] == "" and first["saved"] is None, first

        # Visitor picks French in the header picker
        mark = browser.event_mark()
        browser.send(
            "Runtime.evaluate",
            {"expression": "document.querySelector('details.lang').open = true; document.querySelector('.lang-list a[data-lang=\"fr\"]').click();"},
            session=sid,
        )
        browser.wait_event(sid, "Page.loadEventFired", since=mark)
        picked = browser.send(
            "Runtime.evaluate",
            {
                "expression": "({path: location.pathname, lang: document.documentElement.lang, cookie: document.cookie, saved: localStorage.getItem('df-lang')})",
                "returnByValue": True,
            },
            session=sid,
        )["result"]["value"]
        assert picked["path"] == "/fr/" and picked["lang"] == "fr" and picked["saved"] == "fr" and picked["cookie"] == "", picked

        # Returning to English root or /company/ remembers the visitor's choice
        for src_path, dst_path in (("/", "/fr/"), ("/company/", "/fr/company/")):
            mark = browser.event_mark()
            browser.send("Page.navigate", {"url": f"{site_server}{src_path}"}, session=sid)
            browser.wait_event(sid, "Page.loadEventFired", since=mark)
            # Wait briefly if JS redirect is still completing load
            for _ in range(20):
                cur = browser.send(
                    "Runtime.evaluate",
                    {"expression": "({path: location.pathname, lang: document.documentElement.lang, ready: document.readyState})", "returnByValue": True},
                    session=sid,
                )["result"]["value"]
                if cur["path"] == dst_path and cur["ready"] == "complete":
                    break
                time.sleep(0.05)
            assert cur["path"] == dst_path and cur["lang"] == "fr", (src_path, cur)

        # Visitor picks English again: remembered as 'en', no redirect back to /fr/
        mark = browser.event_mark()
        browser.send(
            "Runtime.evaluate",
            {"expression": "document.querySelector('details.lang').open = true; document.querySelector('.lang-list a[data-lang=\"en\"]').click();"},
            session=sid,
        )
        browser.wait_event(sid, "Page.loadEventFired", since=mark)
        back_en = browser.send(
            "Runtime.evaluate",
            {
                "expression": "({path: location.pathname, lang: document.documentElement.lang, cookie: document.cookie, saved: localStorage.getItem('df-lang')})",
                "returnByValue": True,
            },
            session=sid,
        )["result"]["value"]
        assert back_en["path"] == "/company/" and back_en["lang"] == "en" and back_en["saved"] == "en" and back_en["cookie"] == "", back_en
    finally:
        browser.send("Target.closeTarget", {"targetId": tid})
