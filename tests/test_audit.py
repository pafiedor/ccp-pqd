"""The publication audit must fail on the things it exists to catch."""
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "audit_public.sh"
pytestmark = pytest.mark.skipif(shutil.which("git") is None or shutil.which("sh") is None, reason="needs git and sh")


def _audit(tmp_path, files: dict[str, str]):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "tools").mkdir()
    shutil.copy(SCRIPT, tmp_path / "tools" / "audit_public.sh")
    for name, text in {"README.md": "clean\n", **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return subprocess.run(["sh", "tools/audit_public.sh"], cwd=tmp_path, capture_output=True, text=True)


def test_clean_repository_passes(tmp_path):
    assert _audit(tmp_path, {"manifest/files.csv": "a,b\n", "src/ccp_pqd/data/universe.csv": "a\n"}).returncode == 0


@pytest.mark.parametrize("name,text", [
    ("notes.md", "contact someone@example.org\n"),
    ("a.py", "path = 'raw/ice_irm/x'\n"),
    ("a.py", "# risk-array files\n"),
    ("a.py", "TTF_curve = 1\n"),
    ("a.py", "ua = 'Mozilla/5.0'\n"),
    ("work/data/panel_im_total.csv", "ccp_id,im\nx,1\n"),
    ("data.xlsm", "x"),
    ("a.py", "p = '/Users/someone/x'\n"),
])
def test_audit_fails_on(tmp_path, name, text):
    result = _audit(tmp_path, {name: text})
    assert result.returncode != 0 and "AUDIT" in result.stdout


def test_audit_fails_when_nothing_is_tracked(tmp_path):
    (tmp_path / "tools").mkdir()
    shutil.copy(SCRIPT, tmp_path / "tools" / "audit_public.sh")
    assert subprocess.run(["sh", "tools/audit_public.sh"], cwd=tmp_path, capture_output=True, text=True).returncode != 0
