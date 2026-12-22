"""Modulele pornite singure (worker-ul generatorului, demo-ul) se importă fără cicluri: în teste,
app.main e deja încărcat și ascunde ordinea greșită, deci verificarea se face într-un proces nou."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("modul", ["app.generator.worker", "app.tutoriate.worker", "app.tutoriate.date"])
def test_modulul_se_importa_singur(modul):
    r = subprocess.run([sys.executable, "-c", f"import {modul}"], cwd=BACKEND, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
