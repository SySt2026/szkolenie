"""Proste testy dla scripts/check.py (uruchom: pytest)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"

spec = importlib.util.spec_from_file_location("check", SCRIPT)
check = importlib.util.module_from_spec(spec)
sys.modules["check"] = check
spec.loader.exec_module(check)


def test_build_steps_check_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=False)}
    assert "--check" in steps["ruff format"]
    assert "--fix" not in steps["ruff check"]
    assert "-check" in steps["terraform fmt"]


def test_build_steps_fix_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=True)}
    assert "--fix" in steps["ruff check"]
    assert "--check" not in steps["ruff format"]
    assert "-check" not in steps["terraform fmt"]


def test_run_skips_missing_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "narzedzie-ktorego-nie-ma-xyz")
    assert check.run(step) is True
    assert "SKIP" in capsys.readouterr().out


def test_help_exits_zero():
    result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "--fix" in result.stdout


def _fake_run(returncode):
    def fake(*args, **kwargs):
        return subprocess.CompletedProcess(args, returncode, stdout="out", stderr="err")

    return fake


def test_run_reports_ok_and_fail(monkeypatch, capsys):
    monkeypatch.setattr(check.shutil, "which", lambda _tool: "/usr/bin/x")
    step = check.Step("fake", "ruff", ["x"], "x")

    monkeypatch.setattr(check.subprocess, "run", _fake_run(0))
    assert check.run(step) is True
    assert "OK" in capsys.readouterr().out

    monkeypatch.setattr(check.subprocess, "run", _fake_run(1))
    assert check.run(step) is False
    assert "FAIL" in capsys.readouterr().out


def test_main_exit_codes(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["check.py", "--skip", "terraform"])

    monkeypatch.setattr(check, "run", lambda _step: True)
    assert check.main() == 0
    assert "Wszystko OK" in capsys.readouterr().out

    monkeypatch.setattr(check, "run", lambda _step: False)
    assert check.main() == 1
    assert "Niepowodzenia" in capsys.readouterr().out


def test_build_steps_adds_validate_when_initialized(monkeypatch, tmp_path):
    (tmp_path / ".terraform").mkdir()
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert "terraform validate" in [s.name for s in check.build_steps(fix=False)]
