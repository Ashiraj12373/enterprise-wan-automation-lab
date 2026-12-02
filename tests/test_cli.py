from wanlab.cli import main


def test_cli_validate_returns_success(capsys):
    code = main(["--config", "configs/topology.json", "validate"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Result:" in out
    assert "Devices: 7" in out


def test_cli_generate_and_audit(tmp_path, capsys):
    code = main(["--config", "configs/topology.json", "generate", "--out", str(tmp_path)])
    assert code == 0
    capsys.readouterr()
    code = main(["--config", "configs/topology.json", "audit", "--dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 0
    assert "configuration assertions passed" in out
