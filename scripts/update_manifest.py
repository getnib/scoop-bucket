#!/usr/bin/env python3
"""Raise bucket/nib.json to the newest release that has Windows files.

Usage: update_manifest.py [REPOSITORY]     default: getnib/nib

Both files (x86_64 and ARM) and their checksums must be there; else the release before is taken. Drafts, test releases
and anything newer than the release marked "latest" are left out. It never goes back to an older version.
"""
import json, os, pathlib, re, sys, urllib.request

MANIFEST = pathlib.Path(__file__).resolve().parent.parent / "bucket/nib.json"
TARGETS = {"64bit": "x86_64-pc-windows-msvc", "arm64": "aarch64-pc-windows-msvc"}


def fetch(url):
    head = {"User-Agent": "scoop-bucket"}
    if os.environ.get("GH_TOKEN") and url.startswith("https://api.github.com/"):
        head["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=60) as r:
        return r.read().decode()


def number(tag):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag)
    return tuple(map(int, m.groups())) if m else None


def newest(repo):
    """(version, {architecture: {"url", "hash"}})"""
    api = f"https://api.github.com/repos/{repo}/releases"
    latest = number(json.loads(fetch(api + "/latest"))["tag_name"])
    releases = [r for r in json.loads(fetch(api + "?per_page=100"))
                if not r["draft"] and not r["prerelease"] and number(r["tag_name"]) and number(r["tag_name"]) <= latest]
    for r in sorted(releases, key=lambda r: number(r["tag_name"]), reverse=True):
        ver = ".".join(map(str, number(r["tag_name"])))
        files = {a["name"]: a["browser_download_url"] for a in r["assets"]}
        names = {arch: f"nib-v{ver}-{t}.zip" for arch, t in TARGETS.items()}
        if not all(n in files for n in [*names.values(), "SHA256SUMS.txt"]):
            continue
        sums = dict(reversed(l.split()) for l in fetch(files["SHA256SUMS.txt"]).splitlines() if len(l.split()) == 2)
        if all(re.fullmatch(r"[0-9a-f]{64}", sums.get(n, "")) for n in names.values()):
            return ver, {arch: {"url": files[n], "hash": sums[n]} for arch, n in names.items()}
    sys.exit("no release has both Windows files with their checksums")


def main():
    ver, arch = newest(sys.argv[1] if len(sys.argv) > 1 else "getnib/nib")
    before = MANIFEST.read_text()
    m = json.loads(before)
    if number(ver) < number(m["version"]):
        sys.exit(f"would go back from {m['version']} to {ver}, nothing changed")
    m["version"], m["architecture"] = ver, arch
    after = json.dumps(m, indent=2, ensure_ascii=False) + "\n"
    if json.loads(after) == json.loads(before):
        print("nothing new")
        return
    MANIFEST.write_text(after)
    print(f"nib {ver}")


if __name__ == "__main__":
    main()
