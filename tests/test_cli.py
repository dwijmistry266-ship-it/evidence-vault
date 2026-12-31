from evidence_vault.cli import main


def test_cli_full_flow(tmp_path, capsys):
    case_dir = tmp_path / "case"
    evidence = tmp_path / "chat-export.txt"
    evidence.write_text("hello evidence")

    assert main(["init", str(case_dir), "--case-id", "C-1",
                 "--title", "Demo", "--examiner", "D. Mistry"]) == 0
    assert main(["add", str(case_dir), str(evidence),
                 "--examiner", "D. Mistry", "--note", "exhibit A"]) == 0
    assert main(["note", str(case_dir), "--examiner", "D. Mistry",
                 "--note", "sealed"]) == 0
    assert main(["verify", str(case_dir)]) == 0
    out = capsys.readouterr().out
    assert "SHA-256:" in out
    assert "OK:" in out

    assert main(["list", str(case_dir)]) == 0
    assert main(["search", str(case_dir), "exhibit"]) == 0

    report = tmp_path / "report.md"
    assert main(["report", str(case_dir), "--out", str(report)]) == 0
    assert "Chain of Custody Report" in report.read_text()


def test_cli_verify_fails_after_tamper(tmp_path):
    case_dir = tmp_path / "case"
    evidence = tmp_path / "file.bin"
    evidence.write_bytes(b"original")
    main(["init", str(case_dir), "--case-id", "C-2",
          "--title", "Demo", "--examiner", "D. Mistry"])
    main(["add", str(case_dir), str(evidence), "--examiner", "D. Mistry"])
    evidence.write_bytes(b"changed!")
    assert main(["verify", str(case_dir)]) == 1
    assert main(["verify", str(case_dir), "--ledger-only"]) == 0


def test_cli_missing_case_returns_error(tmp_path):
    assert main(["verify", str(tmp_path / "nope")]) == 2
