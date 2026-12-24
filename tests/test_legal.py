"""The company papers under /legal/: dated, linked, and quoting one set of figures."""

import json
import os
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SUPPORT = json.loads((ROOT / "data" / "support.json").read_text(encoding="utf-8"))
PAGES = ["legal/support-terms", "legal/data-processing", "legal/licences", "legal/lifecycle"]


def page(slug):
    return (DIST / slug / "index.html").read_text(encoding="utf-8")


def main_of(slug):
    return re.search(r'<main id="main">(.*?)</main>', page(slug), re.S).group(1)


@pytest.mark.parametrize("slug", PAGES)
def test_each_paper_has_version_date_and_numbered_changes(slug):
    body = main_of(slug)
    version = "1.2 &middot; 2026-12-24T22:12Z" if slug == "legal/support-terms" else "1.0 &middot; 2026-12-24T16:17Z"
    assert f"Version {version}" in body
    numbers = [int(n) for n in re.findall(r"<h2>(\d+)\. ", body)]
    assert numbers == list(range(1, len(numbers) + 1))
    assert re.search(r"<h2>\d+\. Changes</h2><ul><li>Version 1\.0, 2026-12-24T16:17Z", body)


def test_index_links_the_papers_and_the_security_policy():
    body = main_of("legal")
    for slug in PAGES:
        assert f'href="{slug.split("/")[1]}/"' in body
    assert "/SECURITY.md" in body


def test_footer_of_every_language_links_the_index():
    for f in DIST.rglob("*.html"):
        footer = f.read_text(encoding="utf-8").split('<footer class="site">')[1]
        hrefs = re.findall(r'href="([^"]*legal/)"', footer)
        assert len(hrefs) == 1, f
        base, href = (DIST, hrefs[0].lstrip("/")) if hrefs[0].startswith("/") else (f.parent, hrefs[0])
        assert (base / href).resolve() == (DIST / "legal").resolve(), (f, hrefs[0])


def test_price_address_and_start_are_the_ruled_ones():
    terms = main_of("legal/support-terms")
    assert "2,400 USD per node per year (200 USD per node per month), billed yearly. Minimum 15,000 USD a year. Introductory price." in terms
    assert "From 4,800 USD per node per year. Minimum 50,000 USD a year. Terms agreed in writing." in terms
    assert "Contact us" not in terms
    assert "mailto:enterprise@dreamference.ai" in terms
    assert "from the 0.9.13 release" in terms
    assert "A node is a machine that serves the Ragon model for your installation, including a standby." in terms
    assert "the number of nodes and the start date" in terms
    assert "per user" not in terms and "10,000" not in terms and "15 USD" not in terms
    for slug in PAGES:
        for address in re.findall(r"mailto:([^\"]+)", main_of(slug)):
            assert address == SUPPORT["email"], slug


@pytest.mark.skipif(not os.environ.get("RAGON_SITE_CHECKOUT"), reason="set RAGON_SITE_CHECKOUT to a ragon checkout that has the companies band")
def test_figures_equal_the_ragon_site():
    site = pathlib.Path(os.environ["RAGON_SITE_CHECKOUT"]) / "website"
    band = json.loads((site / "i18n" / "next" / "companies" / "en.json").read_text(encoding="utf-8"))
    builder = (site / "src" / "website_builder.py").read_text(encoding="utf-8")
    # The site's strings write [[companies_price]] and the like; the builder holds the figures.
    def shown(key):
        text = band[f"companies.{key}"]
        for name, figure in re.findall(r"^COMPANIES_(\w+)_USD[^=]*= ([\d_]+)", builder, re.M):
            text = text.replace(f"[[companies_{name.lower()}]]", f"{int(figure):,}")
        return text

    assert shown("business_price") == f"{SUPPORT['price_usd_per_node_year']:,} USD per node per year"
    assert f"Minimum {SUPPORT['minimum_usd_year']:,} USD a year." in shown("business_terms")
    assert shown("enterprise_price") == f"From {SUPPORT['enterprise_from_usd_per_node_year']:,} USD per node per year"
    assert f"Minimum {SUPPORT['enterprise_minimum_usd_year']:,} USD a year." in shown("enterprise_terms")
    assert re.search(r'COMPANIES_EMAIL[^=]*= "([^"]+)"', builder).group(1) == SUPPORT["email"]


def test_licence_table_covers_every_group():
    data = json.loads((ROOT / "data" / "licences.json").read_text(encoding="utf-8"))
    body = main_of("legal/licences")
    for group in ("software", "models", "desk", "python", "node", "apps", "rocm", "plugins", "downloaded"):
        assert data[group], group
        for row in data[group]:
            assert row["licence"] and row["url"].startswith("https://"), row
    assert body.count("<tr><td>") == sum(len(data[g]) for g in ("software", "models", "desk", "python", "node", "apps", "rocm", "plugins", "downloaded"))


def test_lifecycle_states_the_ruled_long_term_support_length():
    text = main_of("legal/lifecycle")
    assert "supported for 15 months" in text
    assert "a new line starts every 12 months" in text
    assert "both supported for 3 months" in text
    assert "not set its length" not in text
