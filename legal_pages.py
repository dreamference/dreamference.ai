"""The company papers under /legal/, in English only: the English text is the binding one.

Every sentence here must be true today or a promise the company can keep. The price, the
address and the other ruled figures come from data/support.json; the licence tables come from
data/licences.json, written by tools/gen_licences.py.
"""

import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).parent
VERSION = "1.0"
DATE = "2026-12-24T16:17Z"
REPO = "https://github.com/dreamference/ragon"
SECURITY = REPO + "/blob/main/SECURITY.md"
PRIVACY_REF = "https://ragon.dreamference.ai/docs/reference/privacy/"
SUPPORT = json.loads((ROOT / "data" / "support.json").read_text(encoding="utf-8"))
MAIL = f'<a href="mailto:{SUPPORT["email"]}">{SUPPORT["email"]}</a>'
PRICE = (f'{SUPPORT["business_usd_month"]:,} USD a month, billed {SUPPORT["business_billing"]} '
         f'({SUPPORT["business_usd_year"]:,} USD a year)')
NODES = f'Up to {SUPPORT["business_nodes_included"]} nodes'
ENTERPRISE_PRICE = (f'From {SUPPORT["enterprise_from_usd_month"]:,} USD a month, billed {SUPPORT["business_billing"]} '
                    f'(from {SUPPORT["enterprise_from_usd_year"]:,} USD a year)')


def p(text):
    return f"<p>{text}</p>"


def ul(*items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def table(head, rows):
    return ('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
            + "</tbody></table></div>")


def document(intro, sections, changes=()):
    """Numbered sections; the changes section is always the last one.

    changes: (version, date, what changed) for every version after the first, oldest first.
    """
    version, date = changes[-1][:2] if changes else (VERSION, DATE)
    lines = [f"Version {VERSION}, {DATE}: first version."] + [f"Version {v}, {d}: {what}" for v, d, what in changes]
    sections = sections + [("Changes", ul(*lines))]
    return (p(f"Version {version} &middot; {date}") + intro
            + "".join(f"<h2>{n}. {title}</h2>{body}" for n, (title, body) in enumerate(sections, 1)))


def support_terms():
    start = SUPPORT["available_from"]
    return document(
        p(f'These terms describe the support that {SUPPORT["seller"]} (&ldquo;we&rdquo;) gives for Ragon. '
          f"Paid support is available from the {start} release. Ragon itself is free software; you do not need to buy anything to use it."),
        [
            ("Plans", table(["Plan", "Price", "What you get"], [
                ["Community", "Free", f'The <a href="{REPO}/issues">public issue tracker</a> for questions and bug reports. No reply time is promised.'],
                ["Business", f"{PRICE}. {NODES}. Introductory price.",
                 "Support by email in business hours, a first reply within four business hours, security notices by email, and long-term support once it starts with the 1.0 release."
                 + (" A video call for serious problems." if SUPPORT["business_video_call"] else "")],
                ["Enterprise", f"{ENTERPRISE_PRICE}. Larger clusters and your own terms, agreed in writing.",
                 f"A first reply within one business hour when nobody can use the node, and within four business hours for other requests. A named engineer, and help with roll-out and company sign-in, as agreed. Available from the {start} release. Talk to us: {MAIL}."],
            ]) + ul(
                "A node is a machine that serves the Ragon model for your installation, including a standby. Client computers and users are not counted.",
                "The price does not include taxes.",
                "Introductory means that the price for a later term may differ. It does not change during a term you have ordered.",
            )),
            ("Term", ul(f"A term is {SUPPORT['term']}.",
                        "Every paid plan is ordered on a signed order form (a signed support agreement).",
                        "The signed order states the plan, the number of nodes and the start date. If the order and this page differ, the order applies.",
                        "The order renews for one year at the then-published price unless either side writes to the other at least 60 days before the end of the term.",
                        "We send one invoice a year, in advance. It is payable within 30 days by bank transfer in USD.",
                        f"Business covers up to {SUPPORT['business_nodes_included']} nodes. For more than that, talk to us: Enterprise is for larger clusters, on terms agreed in writing.")),
            ("Hours and language", ul(
                "Business hours are 09:00 to 17:00 UTC on working days.",
                "Working days are Monday to Friday, without the public holidays of Portugal and of the United States.",
                "We answer in English.")),
            ("Severity levels", table(["Level", "Meaning"], [
                ["1", "The product is down, or data is being lost, for the whole site."],
                ["2", "A main function is broken and there is no workaround."],
                ["3", "There is a fault and there is a workaround."],
                ["4", "A question or a request."],
            ]) + p("You propose the level. If we change it, we tell you why.")),
            ("First reply", ul(
                "Business: a first reply by email within four business hours at every level. The time counts only business hours. It starts when your email arrives; for an email that arrives outside business hours, it starts when business hours next begin.",
                "Enterprise: a first reply by email within one business hour for a serious problem, when nobody can use the node, and within four business hours for other requests. The time counts in the same way as for Business.",
                "A first reply is an answer from a person. It is not a fix.",
                "We do not promise a time for a fix or a workaround.")),
            ("Video call for serious problems", ul(
                f"A serious problem means that {SUPPORT['serious_problem']}.",
                "For a serious problem we offer a video call with an engineer in business hours, on the same or the next working day.",
                "Other problems are handled by email.",
                "Business includes this. Enterprise includes it too.")),
            ("How to open a request", p(f"Send an email to {MAIL}. Put the severity level and a short description in the subject. Send later messages about the same problem as replies.")),
            ("What you must provide", ul(
                "The name of your company and your order.",
                "The output of <code>ragon --version</code> and <code>ragon-admin status</code>, and the machine and operating system.",
                "What you did, what you expected, what happened, and the exact error text.",
                "Anything else we ask for that you are able to share. You decide what to send.",
                "A person who can try a workaround or a newer release. A fix comes in a new release, so you need to update to get it.")),
            ("What is not covered", ul(
                "Hardware faults.",
                "Builds of Ragon that you or others have modified.",
                'Versions that the <a href="../lifecycle/">lifecycle page</a> does not list as supported.',
                "Faults inside third-party tools and services: plugins, MCP servers, chat networks, sign-in providers, operating systems, drivers and models we do not ship.",
                "Whether an answer of the model, or a change the agent makes, is correct.",
                "Writing or changing your own code or systems.")),
            ("Security reports", p(f'Report a vulnerability as the <a href="{SECURITY}">security policy</a> says, not as a support request. Anyone can do this, with or without a support order.')),
            ("Changes to these terms", p("We publish a new version on this page with its date. A change does not reduce what you have ordered for a term that is running.")),
        ], changes=[("1.1", "2026-12-24T22:09Z", "the Business price is now counted by node instead of by person. It changed before any order was taken."),
                 ("1.2", "2026-12-24T22:12Z", "the Enterprise price is now public."),
                 ("1.3", "2026-12-24T23:32Z", "the Business and Enterprise prices per node changed. They changed before any order was taken."),
                 ("1.4", "2026-12-24T23:50Z", "the form of the price changed: one price a year, with a number of nodes for Business, instead of a price per node. It changed before any order was taken."),
                 ("1.5", "2026-12-24T23:50Z", "the form of the price changed: Business is stated as a price a month, billed yearly. It changed before any order was taken."),
                 ("1.6", "2026-12-24T23:55Z", "the Business and Enterprise prices changed, and Enterprise is stated as a price a month, billed yearly. They changed before any order was taken."),
                 ("1.7", "2026-12-25T00:02Z", "Business and Enterprise include a video call for serious problems."),
                 ("1.8", "2026-12-25T11:58Z", "Business: the first reply is now due within four business hours. This is faster than before, and it changed before any order was taken."),
                 ("1.9", "2026-12-25T12:03Z", "Enterprise: the first reply is now due within one business hour for serious problems and within four business hours for other requests. It was set before any order was taken."),
                 ("1.10", "2026-12-25T13:51Z", "every paid plan is ordered on a signed order form; the order renews yearly unless either side writes 60 days before the end; one invoice a year in advance, payable within 30 days. It was set before any order was taken.")])


def data_processing():
    months = SUPPORT["case_retention_months"]
    net = [
        ["Installing or starting services", "Downloads of container images, Python packages and the speech-to-text model", "Docker registries, PyPI, Hugging Face"],
        ["Downloading a model", "Requests for the model&rsquo;s files", "Hugging Face; GitHub for the drafter files"],
        ["Building <code>ragon</code> for the first time", "Downloads of the Rust toolchain, build dependencies and a prebuilt V8 engine (checked against pinned checksums)", "rustup, crates.io, GitHub"],
        ["The agent searches the web", "The search query", "Public search engines, through the SearXNG instance on your machine"],
        ["The agent fetches a page", "A request for that URL", "The website"],
        ["Gmail, Drive or Calendar, if you connect an account", "Read-only requests for your mail, files or events", "Google"],
        ["Image search, if you use it", "The image query, then downloads of the matching images", "Public search engines through SearXNG, then the sites hosting the images"],
        ["<code>ragon update</code>", "A check for, and download of, the latest Ragon release", "GitHub"],
        ["Signal, only after <code>ragon signal setup</code>", "Your Note to Self messages and Ragon&rsquo;s replies, end-to-end encrypted; setup itself downloads signal-cli and a Java runtime", "Signal&rsquo;s servers; GitHub for the downloads"],
        ["Telegram, only after <code>ragon chat telegram setup</code>", "What you send the bot and its answers, unencrypted", "Telegram&rsquo;s servers"],
        ["Discord, only after <code>ragon chat discord setup</code>", "What you send the bot and its answers, unencrypted", "Discord&rsquo;s servers"],
        ["KakaoTalk, only after <code>ragon chat kakao setup</code>", "What you send the bot and its answers, unencrypted", "Kakao&rsquo;s servers"],
        ["WeChat, only after <code>ragon chat wechat setup</code>", "What you send the bot and its answers, unencrypted", "Tencent&rsquo;s servers"],
        ["Matrix, only after <code>ragon-admin matrix start</code>", "Your chat with the homeserver on the node, over the remote-access overlay (or your tailnet); with push on, push notifications (no text)", "Your phone through the overlay or Tailscale; with push on, the push gateway"],
    ]
    return document(
        p(f'This statement says what the Ragon software and the support service of {SUPPORT["seller"]} do with data. '
          f'For this website, see the <a href="../privacy/">website privacy notice</a>.'),
        [
            ("What Ragon stores, and where", ul(
                "The model runs on your machines. Your code, prompts and conversations are processed and stored there.",
                "The <code>ragon</code> program keeps its settings and sessions in <code>~/.ragon</code>. A node keeps its data on the node.",
                "Accounts are stored on your own primary node. Passwords and API keys are stored there only as hashes.")),
            ("What Ragon sends to us", p("Ragon&rsquo;s own programs have no telemetry, no analytics and no crash reports. Ragon does not send us your code, prompts or chats. Some downloads are files that we publish on GitHub or on our website, which GitHub hosts. GitHub receives those requests.")),
            ("What can leave your machines", p(f'These connections are made by the product. The table follows the <a href="{PRIVACY_REF}">privacy reference</a>.')
             + table(["When", "What is sent", "To"], net)
             + ul(
                 "Third-party software that Ragon runs can have its own usage reporting. The Infinity server used for image search on Linux has anonymous usage statistics that are on by default, and Ragon 0.9.11 does not switch them off.",
                 "Commands that the agent runs can use the network unless you turn on <code>/airgapped on</code>. That includes package installs and <code>git fetch</code>.",
                 "Connections that you configure yourself, such as plugins, MCP servers or company sign-in, go where you point them.",
                 "On your local network, a client can look for your node and connect to it.",
                 "You can trace a session yourself with <code>ragon-admin audit egress</code>.")),
            ("Support requests", ul(
                "We receive only what you choose to send: your email, its attachments and the address it came from. We cannot reach into your machines.",
                "Before you attach logs or a support bundle, check them and remove what we do not need. The bundle is made to remove keys, tokens, passwords and prompt contents.",
                "We use what you send only to answer you and to fix the fault.",
                "We do not put your name or your data in a public bug report without your written permission.",
                f"We keep a case for {months} months after it closes, and then delete it.")),
            ("Sub-processors", p("For support email: Google (Google Workspace), which runs our mail. We name no other sub-processor today. If we add one, we list it here before it receives support data.")),
            ("Your requests and contact", p(f"To ask what we hold from your support requests, or to have it corrected or deleted, write to {MAIL}.")),
        ])


def lifecycle():
    return document(
        p("This page says which versions of Ragon are supported."),
        [
            ("Supported version", p(f'The newest release is the supported one. See the <a href="{REPO}/releases/latest">latest release</a>.')),
            ("Fixes", ul("Fixes ship in a new release.", "We do not promise fixes for older releases.", "To update, run <code>ragon update</code>.")),
            ("Long-term support", p("Long-term support starts with the 1.0 release. Each long-term support line is supported for 15 months, and a new line starts every 12 months, so the old line and the new one are both supported for 3 months. Long-term support lines get fixes only (security, data loss, serious faults), no features. We give no date for 1.0 here.")),
            ("Paid support", p(f'Paid support is available from the {SUPPORT["available_from"]} release. See the <a href="../support-terms/">support terms</a>.')),
        ])


def spdx(expression):
    parts = re.split(r"( OR | AND | WITH |[()])", expression)
    return "".join(
        f'<a href="https://spdx.org/licenses/{x}.html">{x}</a>'
        if re.fullmatch(r"[A-Za-z0-9.+-]+", x) and re.search(r"-\d|^(MIT|ISC|Zlib|0BSD|NCSA)", x) else html.escape(x)
        for x in parts)


def licence_table(rows):
    return table(["Component", "Licence"], [
        [f'<a href="{html.escape(r["url"])}">{html.escape(r["name"])}</a>', spdx(r["licence"])] for r in rows])


def licences():
    d = json.loads((ROOT / "data" / "licences.json").read_text(encoding="utf-8"))
    release = d["release"]
    return document(
        p(f"This page lists licences for Ragon {release}. A component name links to the licence text, to the notice file that records it, to the package page or to the archive that contains it. A licence name links to the standard text.")
        + p("The tables are generated by a script from the lock files, pin files and notice files of that release, the files attached to it, and the licence that GitHub or Hugging Face reports for downloaded software."),
        [
            ("Ragon&rsquo;s own software and the agent", licence_table(d["software"])),
            ("Models", licence_table(d["models"])),
            ("Desk environment: runtimes and exceptions", licence_table(d["desk"])),
            ("Desk environment: Python packages", p("All platforms together.") + licence_table(d["python"])),
            ("Desk environment: Node packages", licence_table(d["node"])),
            ("Desktop apps", p("Direct components. Their own dependencies are not listed here.") + licence_table(d["apps"])),
            ("AMD runtime libraries in the Linux AMD engine image", licence_table(d["rocm"])),
            ("Plugins in the plugin mirror", p("Each licence is the one the plugin&rsquo;s entry in the mirror&rsquo;s catalogue declares.") + licence_table(d["plugins"])),
            ("Software downloaded at set-up", p("The main items. Ragon does not ship them; you get them from their publishers, under their licences.") + licence_table(d["downloaded"])),
            ("Not listed yet", ul(
                "The Rust libraries compiled into the Ragon programs.",
                "Libraries in the Windows engine archive: " + ", ".join(f"<code>{html.escape(n)}</code>" for n in d["windows_engine_libraries"]) + ".",
                "Libraries in the Mac engine archive: " + ", ".join(f"<code>{html.escape(n)}</code>" for n in d["mac_engine_libraries"]) + ".",
                "The contents of the container images, including NVIDIA&rsquo;s CUDA base image of the Linux engine image, which has NVIDIA&rsquo;s own terms.",
                f"Questions about a licence: {MAIL}.")),
        ])


def index():
    return (p("Papers for companies that use Ragon. The English text is the binding one.")
            + ul('<a href="support-terms/">Support terms</a>',
                 '<a href="data-processing/">Data-processing statement</a>',
                 '<a href="licences/">Licences</a>',
                 '<a href="lifecycle/">Support lifecycle</a>',
                 f'<a href="{SECURITY}">Security policy</a>',
                 '<a href="privacy/">Website privacy notice</a>',
                 '<a href="imprint/">Imprint</a>')
            + p(f"Version {VERSION} &middot; {DATE}")
            + "<h2>Changes</h2>" + ul(f"Version {VERSION}, {DATE}: first version."))


# slug, heading, description, body
PAGES = [
    ("legal/", "Legal", "Support terms, data processing, licences and lifecycle for Ragon.", index),
    ("legal/support-terms/", "Support terms", "Support plans, hours, severity levels and reply times for Ragon.", support_terms),
    ("legal/data-processing/", "Data-processing statement", "What Ragon stores, what leaves your machines, and what we do with support requests.", data_processing),
    ("legal/licences/", "Licences", "Licences of Ragon, its bundled components and its default model.", licences),
    ("legal/lifecycle/", "Support lifecycle", "Which versions of Ragon are supported.", lifecycle),
]
