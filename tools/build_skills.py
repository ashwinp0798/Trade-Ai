#!/usr/bin/env python3
"""Generate standalone skills, marketplace packages and installable ZIPs from canonical source."""
import argparse
import json
from pathlib import Path
import shutil
import zipfile
import hashlib
from plugin_metadata import validate_openai_interface

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.3.0"
BUILD = "1.3.0-rc5"
VERSIONED_SUFFIX = "-v130-rc5"
MODULES = {"india-scanner": "scan.py", "india-news": "news.py",
           "india-options": "options.py", "india-plan": "plan.py",
           "india-timemachine": "timemachine.py"}
NAMES = ["india-trader-ai", *MODULES]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")
DESC = {
    "india-trader-ai": "Indian market analysis, risk planning, historical option replay and simulation. No order placement.",
    "india-scanner": "Indian market chart scanner, daily strategies and validated opening-range breakout.",
    "india-news": "Market RSS and saved-news snapshots with timestamp validation.",
    "india-options": "Option-chain snapshots, strikes, calculated Greeks and historical as-of tools.",
    "india-plan": "Long-option risk planning, cost estimates and position-size restrictions.",
    "india-timemachine": "Historical option-candle replay and separate theoretical simulations."
}

# Keep stable plugin IDs but make the candidate visible everywhere users install it.
DISPLAY_NAMES = {
    "india-trader-ai": "India Trader AI",
    "india-scanner": "India Scanner",
    "india-news": "India News",
    "india-options": "India Options",
    "india-plan": "India Plan",
    "india-timemachine": "India Time Machine",
}
SHORT_DESC = {
    "india-trader-ai": "Market analysis and planning",
    "india-scanner": "Indian market scanner",
    "india-news": "Market news and snapshots",
    "india-options": "Options analysis and Greeks",
    "india-plan": "Options risk planning",
    "india-timemachine": "Historical replay and testing",
}
CAPABILITIES = {
    "india-trader-ai": ["Market scanning", "News analysis", "Options analysis",
                        "Risk planning", "Historical replay and simulation"],
    "india-scanner": ["Market scanning", "Multi-timeframe chart analysis"],
    "india-news": ["Market news", "Timestamped news snapshots"],
    "india-options": ["Option-chain analysis", "Calculated Greeks"],
    "india-plan": ["Risk planning", "Position sizing"],
    "india-timemachine": ["Historical option replay", "Theoretical simulation"],
}
LONG_DESC = dict(DESC)
LONG_DESC["india-trader-ai"] = (
    "Indian market analysis toolkit featuring market scanning, news analysis, options "
    "analysis, risk planning and multi-timeframe historical backtesting. Supports paper "
    "trading and simulation without placing real-money orders."
)
for _name in MODULES:
    LONG_DESC[_name] += " Analysis and paper workflows only; no real-money order placement."

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

def sync():
    for name, filename in MODULES.items():
        target = ROOT / "skills" / name / "scripts"
        target.mkdir(exist_ok=True)
        for folder in ("india-common", name):
            dest = target / folder
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(ROOT / "scripts" / folder, dest, ignore=IGNORE)
        assert (target / name / filename).is_file()
        shutil.copyfile(ROOT / "LICENSE", ROOT / "skills" / name / "LICENSE")

def manifest(name, platform):
    common = dict(name=name, version=BUILD, description=DESC[name],
                  author={"name":"Ashwin","url":"https://github.com/ashwinp0798"},
                  homepage="https://github.com/ashwinp0798/Trade-Ai",
                  repository="https://github.com/ashwinp0798/Trade-Ai", license="MIT")
    if platform == "openai":
        interface = {
            "displayName": DISPLAY_NAMES[name] + " v" + BUILD,
            "shortDescription": SHORT_DESC[name],
            "longDescription": LONG_DESC[name],
            "developerName": common["author"]["name"],
            "category": "Finance",
            "capabilities": CAPABILITIES[name],
            "websiteURL": common["homepage"],
            "supportURL": common["repository"] + "/issues",
        }
        validate_openai_interface(interface)
        common.update(skills="./skills/", interface=interface)
    return common

def marketplace():
    for platform in ("claude", "openai"):
        entries = []
        for name in NAMES:
            root = ROOT / "plugins" / platform / name
            if root.exists():
                shutil.rmtree(root)
            root.mkdir(parents=True)
            for skill in (MODULES if name == "india-trader-ai" else [name]):
                shutil.copytree(ROOT/"skills"/skill, root/"skills"/skill, ignore=IGNORE)
            dirname = ".claude-plugin" if platform == "claude" else ".codex-plugin"
            write_json(root/dirname/"plugin.json", manifest(name,platform))
            shutil.copyfile(ROOT/"LICENSE",root/"LICENSE")
            source = "./plugins/%s/%s" % (platform,name)
            if platform == "claude":
                entries.append(dict(name=name,source=source,description=DESC[name],category="finance"))
            else:
                entries.append(dict(name=name,source={"source":"local","path":source},
                                    policy={"installation":"AVAILABLE","authentication":"ON_INSTALL"},
                                    category="Finance"))
        if platform == "claude":
            write_json(ROOT/".claude-plugin"/"marketplace.json",
                       dict(name="india-trader-marketplace",owner={"name":"Ashwin"},plugins=entries))
            # Keep root standalone Claude manifest for existing direct-source users.
            write_json(ROOT/".claude-plugin"/"plugin.json",manifest("india-trader-ai","claude"))
        else:
            write_json(ROOT/".agents"/"plugins"/"marketplace.json",
                       dict(name="india-trader-openai",interface={"displayName":"India Trader AI v"+BUILD},plugins=entries))

def archive(folder, output, parent_prefix):
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                z.write(f, f.relative_to(folder.parent if parent_prefix else folder).as_posix())

def versioned_skill_text(name):
    text = (ROOT/"skills"/name/"SKILL.md").read_text(encoding="utf-8")
    text = text.replace("name: "+name+"\n", "name: "+name+VERSIONED_SUFFIX+"\n", 1)
    for other in MODULES:
        text = text.replace("/india-trader-ai:"+other, other+VERSIONED_SUFFIX)
    heading = "## v1.3.0 RC5 identity check\n\n"
    note = ("This standalone skill is named "+name+VERSIONED_SUFFIX+". Use only this installed "
            "skill folder; do not fall back to unversioned skills or the earlier scanner check. "
            "Diagnostic must report engine 1.3.0 and build 1.3.0-rc5. For handoff use the five "
            "skills with the -v130-rc5 identity suffix, and confirm each reports the same build.\n\n")
    return text.replace("## How to run it",heading+note+"## How to run it",1)


def versioned_zips(out):
    with zipfile.ZipFile(out/("India-Trader-AI-Versioned-Skills-v"+BUILD+".zip"),"w",zipfile.ZIP_DEFLATED) as collection:
        for name in MODULES:
            folder=ROOT/"skills"/name
            alias=name+VERSIONED_SUFFIX
            path=out/(alias+".zip")
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
                for f in sorted(folder.rglob("*")):
                    if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                        rel=f.relative_to(folder).as_posix()
                        if rel=="SKILL.md":
                            z.writestr(alias+"/"+rel,versioned_skill_text(name))
                        else:
                            z.write(f,alias+"/"+rel)
            collection.write(path,path.name)
        collection.writestr("INSTALL.txt","Extract this outer collection. Upload all five inner -v130-rc5 ZIPs separately. Expected engine 1.3.0, build 1.3.0-rc5. Disable unversioned skills and the prior scanner check during testing. Scripts retain canonical relative paths. No order placement.\n")


def zips(out):
    out.mkdir(parents=True, exist_ok=True)
    for name in MODULES:
        archive(ROOT/"skills"/name, out/(name+".zip"), True)
    with zipfile.ZipFile(out/("India-Trader-AI-Individual-Skills-v"+BUILD+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
        for name in MODULES:
            z.write(out/(name+".zip"),name+".zip")
        z.writestr("INSTALL.txt", "Extract this collection first. Upload each inner skill ZIP separately. Python 3.8+; standard library only. No order placement. See repository INSTALL.md.\n")
    for platform in ("openai","claude"):
        for name in NAMES:
            archive(ROOT/"plugins"/platform/name, out/("%s-%s-v%s.zip" % (platform,name,BUILD)), False)
    versioned_zips(out)
    files = sorted(out.glob("*.zip"))
    (out/"SHA256SUMS.txt").write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in files),encoding="utf-8")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip-dir",type=Path)
    a=p.parse_args()
    sync()
    marketplace()
    if a.zip_dir:
        zips(a.zip_dir)
