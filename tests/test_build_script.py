"""Runs the real build script, with chmod refused for the project folder like on some Windows drives."""
import os
import subprocess
import sys

import pytest

from xstudio.runner import BUILD_SCRIPT

pytestmark = pytest.mark.skipif(sys.platform.startswith("win"), reason="runs a Linux script")


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "win" / "My App"
    (folder / "Sources").mkdir(parents=True)
    (folder / ".build").mkdir()
    (folder / ".build" / "big").write_text("x")
    (folder / "Package.swift").write_text("let package = 1\n")
    (folder / "Sources" / "a.swift").write_text("one")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "chmod").write_text('#!/bin/sh\n[ -n "$REFUSE" ] && { echo "Operation not permitted" >&2; exit 1; }\nexec /bin/chmod "$@"\n')
    (bin_ / "xtool").write_text("""#!/bin/sh
[ -n "$FAIL" ] && exit 3
echo "in $PWD"; echo "args $*"; cat Sources/*
mkdir -p xtool .build; echo pinned > Package.resolved; [ -f .build/kept ] && echo quick; touch .build/kept
echo "ipa $(cat Sources/a.swift)" > "xtool/My App.ipa"
""")
    for f in bin_.iterdir():
        f.chmod(0o755)

    def run(**env):
        return subprocess.run(["bash", str(BUILD_SCRIPT), "xtool", "dev", "build", "--ipa"], cwd=folder, text=True, capture_output=True,
                              env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"), "XDG_CACHE_HOME": "", **env})
    return folder, run


def test_normal_drives_build_in_place(project):
    folder, run = project
    r = run()
    assert r.returncode == 0 and f"in {folder}" in r.stdout and "Linux folder" not in r.stdout
    assert not list(folder.glob(".xstudio-*"))


def test_refused_permissions_build_in_linux(project):
    folder, run = project
    r = run(REFUSE="1")
    assert r.returncode == 0, r.stderr
    assert "/home/.cache/xstudio/" in r.stdout and "args dev build --ipa" in r.stdout and "quick" not in r.stdout
    assert (folder / "xtool" / "My App.ipa").read_text() == "ipa one\n"
    assert (folder / "Package.resolved").read_text() == "pinned\n"
    assert not list(folder.glob("**/*.part")) and not list(folder.glob(".xstudio-*"))
    # a second build sees changes, and forgets removed files
    (folder / "Sources" / "a.swift").write_text("two")
    (folder / "Sources" / "b.swift").write_text("extra")
    assert "extra" in run(REFUSE="1").stdout
    (folder / "Sources" / "b.swift").unlink()
    r = run(REFUSE="1")
    assert "extra" not in r.stdout and "quick" in r.stdout
    assert (folder / "xtool" / "My App.ipa").read_text() == "ipa two\n"


def test_a_failed_build_stays_failed(project):
    folder, run = project
    assert run(REFUSE="1", FAIL="1").returncode == 3 and run(FAIL="1").returncode == 3
    assert not (folder / "xtool").exists()


def test_folders_outside_the_project_are_explained(project):
    folder, run = project
    (folder / "Package.swift").write_text('.package(path: "../Shared")\n')
    r = run(REFUSE="1")
    assert r.returncode == 1 and "outside the project" in r.stderr
    assert run().returncode == 0
