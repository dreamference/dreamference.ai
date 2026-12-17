import pathlib, re, subprocess, sys
from html.parser import HTMLParser
ROOT = pathlib.Path(__file__).resolve().parent.parent
subprocess.run([sys.executable, str(ROOT / "build.py")], check=True, capture_output=True)
DIST = ROOT / "dist"
PAGES = sorted(DIST.rglob("*.html"))
FORBID = ["anthr" + "opic", "cla" + "ude"]

class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.h1 = 0; s.title = ""; s.in_t = False; s.refs = []; s.ids = set(); s.stack = []; s.imgs = []; s.lm = set()
    VOID = {"meta", "link", "img", "br", "hr", "input"}
    def handle_starttag(s, t, a):
        a = dict(a)
        if t == "h1": s.h1 += 1
        if t == "title": s.in_t = True
        for k in ("href", "src"):
            if k in a: s.refs.append(a[k])
        if "id" in a: s.ids.add(a["id"])
        if t in ("main", "nav", "header", "footer"): s.lm.add(t)
        if t == "img": s.imgs.append(a.get("src", ""))
        if t not in s.VOID: s.stack.append(t)
    def handle_endtag(s, t):
        if t == "title": s.in_t = False
        if t in s.VOID: return
        assert s.stack and s.stack[-1] == t, f"unbalanced </{t}> stack={s.stack[-3:]}"
        s.stack.pop()
    def handle_data(s, d):
        if s.in_t: s.title += d

def parse(f):
    p = P(); p.feed(f.read_text()); assert not p.stack, f"{f}: unclosed {p.stack}"; return p

def test_pages_exist():
    names = {str(f.relative_to(DIST)) for f in PAGES}
    for n in ["index.html", "ragon/index.html", "research/index.html", "company/index.html", "news/index.html",
              "careers/index.html", "legal/imprint/index.html",
              "legal/privacy/index.html", "404.html"]:
        assert n in names, n

def test_one_h1_title_landmarks_lang():
    for f in PAGES:
        p = parse(f); t = f.read_text()
        assert p.h1 == 1, f; assert p.title.strip(), f
        assert {"main", "nav", "header", "footer"} <= p.lm, f
        assert '<html lang="en">' in t, f

def test_links_resolve():
    for f in PAGES:
        p = parse(f)
        for r in p.refs:
            if r.startswith(("http://", "https://", "mailto:")): continue
            if r.startswith("#"): assert r[1:] in p.ids, (f, r); continue
            path = DIST / r.lstrip("/") if r.startswith("/") else (f.parent / r.split("#")[0]).resolve()
            if path.is_dir(): path = path / "index.html"
            assert path.exists(), (f, r)

def test_no_external_runtime_requests():
    for f in PAGES:
        t = f.read_text()
        assert not re.search(r'<(script|link|img|iframe)[^>]+(src|href)="https?://[^"]*"[^>]*(rel="stylesheet"|src=)', t), f
        assert not re.search(r'<script[^>]+src="https?:', t), f
    css = (DIST / "style.css").read_text()
    assert "http" not in css

def test_no_images_except_svg_and_fonts():
    for f in DIST.rglob("*"):
        if f.is_file(): assert f.suffix in {".html", ".css", ".js", ".svg", ".woff2", ".txt", ".pdf", ""}, f
    for f in PAGES: assert not parse(f).imgs, f

def test_no_reference_name():
    for f in list(ROOT.rglob("*")):
        if f.is_file() and ".git" not in f.parts and f.suffix not in {".png", ".woff2", ".pyc"} and "__pycache__" not in f.parts and ".pytest_cache" not in f.parts and f.name != "test_site.py" and "dist" not in f.parts:
            t = f.read_text(errors="ignore").lower()
            for w in FORBID: assert w not in t, (f, w)
    for f in PAGES:
        for w in FORBID: assert w not in f.read_text().lower(), f

def test_no_placeholder_markers():
    for f in PAGES:
        t = f.read_text()
        assert "OWNER" not in t and "data-owner" not in t and "Placeholder" not in t, f
        assert "TODO" not in t and "lorem" not in t.lower(), f

def test_css_has_both_themes_and_focus():
    css = (DIST / "style.css").read_text()
    assert "[data-theme=dark]" in css and "prefers-color-scheme" not in css and "focus-visible" in css and "prefers-reduced-motion" in css

def test_page_weight_budget():
    for f in PAGES: assert f.stat().st_size < 30_000, f
    assert (DIST / "style.css").stat().st_size < 12_000

def test_candidate_paper_is_the_approved_hash_and_anonymous():
    import hashlib
    sha = hashlib.sha256((DIST / "papers" / "ragon.pdf").read_bytes()).hexdigest()
    assert sha == "8c07b5d9e3c2a0713ffe7060132bdb6a010ac61ed7a0bf074b65cc10aeefcecb"
    raw = (DIST / "papers" / "ragon.pdf").read_bytes().lower()
    for w in (b"klad" + b"ko", b"ideas" + b"inai", b"gmail" + b".com", b"/ho" + b"me/"): assert w not in raw

def test_mailboxes():
    allt = "".join(f.read_text() for f in PAGES)
    assert "careers@dreamference.ai" in allt and "hello@dreamference.ai" in allt

def test_light_is_the_default():
    js = (DIST / "theme.js").read_text()
    assert "matchMedia" not in js and 'localStorage.getItem' in js and 's==="dark"' in js
    for f in PAGES:
        t = f.read_text()
        assert '<meta name="color-scheme" content="light">' in t and "data-theme=" not in t and 'aria-pressed="false"' in t, f
