#!/usr/bin/env python3
"""Writes data/licences.json from a Ragon release, never from memory.

Usage: gen_licences.py --ragon <git checkout of dreamference/ragon> --assets <folder of release assets>

Sources: the repository's lock and pin files and notice files at the release tag, the release's
own assets (plugin catalogue, engine archives, model licence), and the licence field GitHub and
Hugging Face report for software Ragon downloads at set-up. Needs `gh`, `git`, `tar`, `curl`.
"""

import argparse
import json
import pathlib
import re
import subprocess
import tarfile
import urllib.request
import zipfile

TAG = "v0.9.11"
REPO = "https://github.com/dreamference/ragon"
TARGETS = ["aarch64-apple-darwin", "aarch64-unknown-linux-gnu", "x86_64-apple-darwin",
           "x86_64-pc-windows-msvc", "x86_64-unknown-linux-gnu"]
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "licences.json"


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True).stdout


def github_licence(repo):
    d = json.loads(run("gh", "api", f"repos/{repo}/license"))
    return d["license"]["spdx_id"], d["html_url"]


def hf_licence(model):
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{model}") as r:
        tags = json.load(r)["tags"]
    spdx = next(t.split(":", 1)[1] for t in tags if t.startswith("license:"))
    return {"apache-2.0": "Apache-2.0", "mit": "MIT"}[spdx], f"https://huggingface.co/{model}"


def row(name, licence, url):
    return {"name": name, "licence": licence, "url": url}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ragon", required=True)
    ap.add_argument("--assets", required=True)
    args = ap.parse_args()
    assets = pathlib.Path(args.assets)

    def show(path):
        return run("git", "show", f"{TAG}:{path}", cwd=args.ragon).decode()

    def blob(path):
        return f"{REPO}/blob/{TAG}/{path}"

    release = f"{REPO}/releases/download/{TAG}"
    engine_sha = run("git", "ls-tree", TAG, "ragon-engine", cwd=args.ragon).split()[2].decode()

    wheel_licence = show("setup.py")
    assert 'license="AGPL-3.0-or-later"' in wheel_licence or "AGPL" in wheel_licence
    codex = github_licence("openai/codex")[0]
    software = [
        row("Ragon (launchers, node tools, web and desktop apps)", "AGPL-3.0-or-later", blob("LICENSE")),
        row("ragon-engine (the model server)", github_licence("dreamference/ragon-engine")[0],
            f"https://github.com/dreamference/ragon-engine/blob/{engine_sha}/LICENSE"),
        row("The agent: a modified build of OpenAI Codex CLI", codex,
            f"{release}/THIRD-PARTY-LICENSE-codex-cli.txt"),
        row("Notices of the Codex CLI (includes Ratatui, MIT)", codex,
            f"{release}/THIRD-PARTY-NOTICE-codex-cli.txt"),
    ]

    wheels = {}
    for t in TARGETS:
        for name, version, lic in re.findall(r"^([A-Za-z0-9._-]+)==(\S+).*?# license: (.+?)\s*$",
                                             show(f"ragon-rs/desk-env/pins/python-{t}.txt"), re.M):
            wheels[(name, version)] = lic
    desk = [
        row(f"CPython {json.loads(show('ragon-rs/desk-env/pins/cpython.json'))['version']}",
            json.loads(show("ragon-rs/desk-env/pins/cpython.json"))["license"],
            "https://spdx.org/licenses/PSF-2.0.html"),
        row(f"Node.js {json.loads(show('ragon-rs/desk-env/pins/node.json'))['version']} itself; the packages it bundles, such as npm, carry their own licences",
            json.loads(show("ragon-rs/desk-env/pins/node.json"))["license"],
            "https://spdx.org/licenses/MIT.html"),
    ]
    for digest, review in json.loads(show("ragon-rs/desk-env/pins/wheel-bundles.json")).items():
        if review["license"]:
            item = row(f"{review['distribution']}: {review['bundled_component']}", review["license"],
                       blob("ragon-rs/desk-env/pins/THIRD_PARTY_NOTICES.md"))
            if item not in desk:
                desk.append(item)
    python = [row(f"{n} {v}", lic, f"https://pypi.org/project/{n}/{v}/") for (n, v), lic in sorted(wheels.items())]

    lock = json.loads(show("ragon-rs/desk-env/pins/package-lock.json"))["packages"]
    node = [row(f"{k.split('node_modules/')[-1]} {v['version']}", v["license"],
                f"https://www.npmjs.com/package/{k.split('node_modules/')[-1]}/v/{v['version']}")
            for k, v in sorted(lock.items()) if k]

    apps = []
    for folder, names in (("desktop/electron", ["electron", "react", "react-dom", "marked", "bonjour-service", "smol-toml"]),
                          ("desktop/ui", None)):
        names = names or list(json.loads(show(f"{folder}/package.json"))["dependencies"])
        packages = json.loads(show(f"{folder}/package-lock.json"))["packages"]
        for name in names:
            v = packages[f"node_modules/{name}"]
            item = row(f"{name} {v['version']}", v["license"],
                       f"https://www.npmjs.com/package/{name}/v/{v['version']}")
            if item not in apps:
                apps.append(item)
    apps.append(row("Chromium, inside Electron", "several",
                    "https://github.com/electron/electron/blob/main/LICENSE"))
    apps.append(row("Desktop icons", "see text", blob("desktop/ui/src/icons.LICENSE.txt")))
    for name, repo in (("Inter font", "rsms/inter"), ("JetBrains Mono font", "JetBrains/JetBrainsMono"),
                       ("Atkinson Hyperlegible font", "googlefonts/atkinson-hyperlegible")):
        apps.append(row(name, *github_licence(repo)))
    apps.append(row("Common-password list (accounts)", "see text",
                    blob("dreamference/accounts/data/common_passwords.LICENSE.txt")))

    rocm = [row(project, lic, blob("docker/ragon-serve-hip/THIRD_PARTY_LICENSES.md"))
            for project, lic in dict.fromkeys(
                (m[0].strip(), m[1].strip()) for m in re.findall(
                    r"^\| \S*(?:lib|amdgpu)[^|]*\| ([^|]+)\| ([^|]+)\|$",
                    show("docker/ragon-serve-hip/THIRD_PARTY_LICENSES.md"), re.M))]

    listing = run("tar", "-I", "zstd", "-xOf", str(assets / "plugins-mirror.tar.zst"), "catalogue.json")
    plugins = [row(p["display_name"], p["license"], f"{release}/plugins-mirror.tar.zst")
               for p in json.loads(listing)["plugins"]]

    def libraries(names):
        return sorted(pathlib.PurePosixPath(n).name for n in names if n.endswith((".dll", ".dylib")))

    with zipfile.ZipFile(assets / "ragon-engine-0.9.11-windows-gfx1151.zip") as z:
        windows = libraries(z.namelist())
    with tarfile.open(assets / "ragon-engine-macos-arm64-0.9.11.tar.gz") as t:
        mac = libraries(t.getnames())

    def card_licence(name):
        card = (assets / f"{name}.README.md").read_text(encoding="utf-8")
        return {"apache-2.0": "Apache-2.0"}[re.search(r"^license: (\S+)$", card, re.M)[1]]

    model_release = f"{REPO}/releases/download/models-2026-11-01/LICENSE"
    models = [
        row("Default model: RadixArk/Qwen3.8-27B-NVFP4 (quantised Qwen3.8-27B)",
            hf_licence("RadixArk/Qwen3.8-27B-NVFP4")[0],
            "https://huggingface.co/RadixArk/Qwen3.8-27B-NVFP4/blob/main/LICENSE"),
        row("Its base model: Qwen/Qwen3.8-27B", *hf_licence("Qwen/Qwen3.8-27B")),
        row("Drafter served beside the default model", card_licence("qwen3.8-27b-dflash2-nvfp4-scalesearch"), model_release),
        row("Sparse head of the drafter", card_licence("qwen3.8-27b-sparse-head"), model_release),
        row("Speech to text: Systran/faster-whisper-small", *hf_licence("Systran/faster-whisper-small")),
        row("Image search: google/siglip-base-patch16-224", *hf_licence("google/siglip-base-patch16-224")),
    ]
    fetched = [row(n, *github_licence(r)) for n, r in (
        ("SearXNG (web search)", "searxng/searxng"), ("Speaches (speech server)", "speaches-ai/speaches"),
        ("Infinity (image search server)", "michaelfeil/infinity"), ("signal-cli (Signal bridge)", "AsamK/signal-cli"),
        ("OpenHands (optional)", "OpenHands/OpenHands"))]

    OUT.write_text(json.dumps({
        "release": TAG.lstrip("v"), "software": software, "models": models, "desk": desk, "python": python,
        "node": node, "apps": apps, "rocm": rocm, "plugins": plugins, "windows_engine_libraries": windows,
        "mac_engine_libraries": mac, "downloaded": fetched,
    }, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
