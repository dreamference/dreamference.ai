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
    version = "1.10 &middot; 2026-12-25T13:51Z" if slug == "legal/support-terms" else "1.0 &middot; 2026-12-24T16:17Z"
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
    assert "5,000 USD a month, billed yearly (60,000 USD a year). Up to 40 nodes. Introductory price." in terms
    assert "From 10,000 USD a month, billed yearly (from 120,000 USD a year). Larger clusters and your own terms, agreed in writing." in terms
    assert "talk to us" in terms
    for gone in ("per node per year", "600 USD", "1,200", "2,400", "4,800", "15,000", "25,000", "2,000 USD", "24,000", "50,000", "Minimum"):
        assert gone not in terms, gone
    assert "Contact us" not in terms
    assert "mailto:enterprise@dreamference.ai" in terms
    assert "from the 0.9.13 release" in terms
    assert "A node is a machine that serves the Ragon model for your installation, including a standby." in terms
    assert "the number of nodes and the start date" in terms
    assert "per user" not in terms and "15 USD" not in terms
    for slug in PAGES:
        for address in re.findall(r"mailto:([^\"]+)", main_of(slug)):
            assert address == SUPPORT["email"], slug


@pytest.mark.skipif(not os.environ.get("RAGON_SITE_CHECKOUT"), reason="set RAGON_SITE_CHECKOUT to a ragon checkout that has the companies band")
def test_figures_equal_the_ragon_site():
    site = pathlib.Path(os.environ["RAGON_SITE_CHECKOUT"]) / "website"
    band = json.loads((site / "i18n" / "next" / "companies" / "en.json").read_text(encoding="utf-8"))
    builder = (site / "src" / "website_builder.py").read_text(encoding="utf-8")
    # The site's strings write [[companies_price]] and the like; the builder holds the figures.
    figures = {name: int(value) for name, value in
               re.findall(r"^COMPANIES_(\w+?)(?:_USD)?: Final\[int\] = (\d[\d_]*)$", builder, re.M)}
    for name, months, of in re.findall(r"^COMPANIES_(\w+?)_USD: Final\[int\] = (\d+) \* COMPANIES_(\w+?)_USD$",
                                       builder, re.M):
        figures[name] = int(months) * figures[of]

    def shown(key):
        text = band[f"companies.{key}"]
        for name, figure in figures.items():
            text = text.replace(f"[[companies_{name.lower()}]]", f"{figure:,}")
        return text

    assert shown("business_price") == f"{SUPPORT['business_usd_month']:,} USD a month"
    assert shown("business_terms").startswith(
        f"Billed {SUPPORT['business_billing']} ({SUPPORT['business_usd_year']:,} USD a year). "
        f"Up to {SUPPORT['business_nodes_included']} nodes.")
    assert shown("enterprise_price") == f"From {SUPPORT['enterprise_from_usd_month']:,} USD a month"
    assert shown("enterprise_terms").startswith(
        f"Billed {SUPPORT['business_billing']} (from {SUPPORT['enterprise_from_usd_year']:,} USD a year). ")
    assert re.search(r'COMPANIES_EMAIL[^=]*= "([^"]+)"', builder).group(1) == SUPPORT["email"]


def test_business_includes_a_video_call_for_serious_problems():
    assert SUPPORT["business_video_call"] is True
    text = main_of("legal/support-terms")
    assert "A video call for serious problems." in text
    assert f"A serious problem means that {SUPPORT['serious_problem']}." in text
    assert "on the same or the next working day" in text
    assert "Other problems are handled by email." in text
    site = os.environ.get("RAGON_SITE_CHECKOUT")
    if site:
        band = json.loads((pathlib.Path(site) / "website" / "i18n" / "next" / "companies" / "en.json").read_text(encoding="utf-8"))
        assert band["companies.business_video"] == "A video call for serious problems."
        assert SUPPORT["serious_problem"] in band["companies.page_a_serious"].lower()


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


def test_business_first_reply_is_within_four_business_hours():
    terms = main_of("legal/support-terms")
    assert "a first reply within four business hours" in terms
    assert "a first reply by email within four business hours at every level" in terms
    assert "Enterprise: a first reply by email within one business hour for a serious problem" in terms
    assert "Enterprise: as agreed in writing" not in terms
    assert "Business hours are 09:00 to 17:00 UTC on working days." in terms
    assert "one working day" not in terms


def test_every_paid_plan_is_ordered_on_a_signed_order_form():
    terms = main_of("legal/support-terms")
    assert "Every paid plan is ordered on a signed order form (a signed support agreement)." in terms
    assert "renews for one year at the then-published price unless either side writes to the other at least 60 days before the end" in terms
    assert "We send one invoice a year, in advance. It is payable within 30 days by bank transfer in USD." in terms
    assert "written order states" not in terms
