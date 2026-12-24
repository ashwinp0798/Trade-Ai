#!/usr/bin/env python3
"""Validate actual archives and run every packaged skill in an isolated extraction."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import zipfile
from build_skills import ROOT, MODULES, NAMES, BUILD, VERSIONED_SUFFIX, versioned_skill_text
from plugin_metadata import validate_openai_interface

def validate_archive(path, expected, platform=None, versioned=False):
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert z.testzip() is None, path
        assert len(names) == len(set(names)), path
        for n in names:
            p = PurePosixPath(n)
            assert not p.is_absolute() and ".." not in p.parts and "\\" not in n, n
        # Model an installed, immutable package with a separate writable state sibling.
        root = Path(tmp) / "installed"
        root.mkdir()
        z.extractall(root)
        if platform:
            manifest = root / (".codex-plugin" if platform=="openai" else ".claude-plugin") / "plugin.json"
            obj = json.loads(manifest.read_text(encoding="utf-8"))
            assert obj["version"] == BUILD
            assert obj["name"] == ("india-trader-ai" if len(expected)>1 else expected[0])
            if platform=="openai":
                assert obj["skills"]=="./skills/"
                validate_openai_interface(obj.get("interface"))
                assert obj["interface"]["displayName"].endswith("v"+BUILD), path
            root = root/"skills"
        assert sorted(p.name for p in root.iterdir() if p.is_dir()) == sorted(s+VERSIONED_SUFFIX if versioned else s for s in expected)
        for skill in expected:
            local = root/(skill+VERSIONED_SUFFIX if versioned else skill)
            source = ROOT/"skills"/skill
            for f in source.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                    expected_bytes=versioned_skill_text(skill).encode("utf-8") if versioned and f.name=="SKILL.md" else f.read_bytes()
                    assert (local/f.relative_to(source)).read_bytes()==expected_bytes,f
            for script, args in [(local/"scripts"/skill/MODULES[skill],["--help"]),
                                 (local/"scripts"/"india-common"/"diagnose.py",[]),
                                 (local/"scripts"/"india-common"/"fyers_adapter.py",["--help"])]:
                r=subprocess.run([sys.executable,str(script),*args], cwd=tmp,
                                 env=dict(os.environ,TRADER_DIR=str(Path(tmp)/"state")),
                                 capture_output=True,text=True,timeout=30)
                assert r.returncode==0,(path,r.stdout,r.stderr)
                if script.name=="diagnose.py":
                    assert "Build: "+BUILD in r.stdout
        print("PASS",path.name,":",len(expected),"skill(s), integrity and extracted CLI execution")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    d=p.parse_args().directory
    for name in MODULES: validate_archive(d/(name+".zip"),[name])
    for name in MODULES: validate_archive(d/(name+VERSIONED_SUFFIX+".zip"),[name],versioned=True)
    with zipfile.ZipFile(d/("India-Trader-AI-Versioned-Skills-v"+BUILD+".zip")) as z:
        assert z.testzip() is None
        for name in MODULES:
            filename=name+VERSIONED_SUFFIX+".zip"
            assert z.read(filename)==(d/filename).read_bytes()
    for platform in ("openai","claude"):
        marketplace=ROOT/(".agents/plugins/marketplace.json" if platform=="openai" else ".claude-plugin/marketplace.json")
        entries=json.loads(marketplace.read_text(encoding="utf-8"))["plugins"]
        assert set(e["name"] for e in entries)==set(NAMES)
        for e in entries:
            src=e["source"]["path"] if platform=="openai" else e["source"]
            assert src.startswith("./") and ".." not in PurePosixPath(src).parts
            plugin_root=ROOT/src
            archive=d/("%s-%s-v%s.zip"%(platform,e["name"],BUILD))
            validate_archive(archive,list(MODULES) if e["name"]=="india-trader-ai" else [e["name"]],platform)
            assert plugin_root.is_dir()
            with zipfile.ZipFile(archive) as z:
                for name in z.namelist():
                    assert z.read(name)==(plugin_root/name).read_bytes()
    with zipfile.ZipFile(d/("India-Trader-AI-Individual-Skills-v"+BUILD+".zip")) as z:
        assert z.testzip() is None
        for name in MODULES:
            assert z.read(name+".zip") == (d/(name+".zip")).read_bytes()
    print("PASS collection archive and both marketplace source catalogs")
if __name__=="__main__":
    main()
