import json
from pathlib import Path

import pytest

from agent_dev.cli import main


def test_help(capsys):
    with pytest.raises(SystemExit) as result:
        main(["--help"])
    assert result.value.code == 0
    assert "shopping-repair" in capsys.readouterr().out


def test_unknown_task():
    with pytest.raises(SystemExit) as result:
        main(["run", "unknown"])
    assert result.value.code == 2


def test_missing_configuration(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AGENT_DEV_MODEL", raising=False)
    assert main(["--runs-dir", str(tmp_path), "run", "shopping-repair"]) == 2
    output = json.loads(capsys.readouterr().out)
    assert output["reason"] == "configuration_error"
    assert (Path(output["run_dir"]) / "report.json").is_file()


@pytest.mark.parametrize("run_id", ["../outside", "not-a-uuid", "00000000-0000-0000-0000-000000000000"])
def test_verify_invalid_or_missing(tmp_path, run_id):
    assert main(["--runs-dir", str(tmp_path), "verify", run_id]) == 2
