"""Prints the CHANGELOG section of one version."""
import re
import sys
from pathlib import Path

text = (Path(__file__).parent.parent / "CHANGELOG.md").read_text(encoding="utf-8")
m = re.search(rf"^## {re.escape(sys.argv[1])}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
if not m:
    sys.exit(f"CHANGELOG.md has no section for {sys.argv[1]}")
sys.stdout.reconfigure(encoding="utf-8")
print(m.group(1).strip())
