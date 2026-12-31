import json

import pytest

from evidence_vault.core import Case, CaseError, entry_hash, hash_file


@pytest.fixture()
def case(tmp_path):
    return Case.init(tmp_path / "case1", "CASE-001", "Demo case", "D. Mistry")


@pytest.fixture()
def sample(tmp_path):
    path = tmp_path / "screenshot.png"
    path.write_bytes(b"\x89PNG fake image bytes")
    return path


def test_init_creates_case_and_genesis_entry(case):
    assert case.meta["case_id"] == "CASE-001"
    entries = case.entries()
    assert len(entries) == 1
    assert entries[0]["type"] == "case_opened"
    assert entries[0]["prev_hash"] == "0" * 64


def test_init_refuses_existing_case(case, tmp_path):
    with pytest.raises(CaseError):
        Case.init(tmp_path / "case1", "CASE-002", "Again", "D. Mistry")


def test_open_missing_case_raises(tmp_path):
    with pytest.raises(CaseError):
        Case.open(tmp_path / "nope")


def test_add_file_records_hash_size_examiner(case, sample):
    entry = case.add_file(sample, "D. Mistry", note="received via email")
    assert entry["sha256"] == hash_file(sample)
    assert entry["size_bytes"] == sample.stat().st_size
    assert entry["examiner"] == "D. Mistry"
    assert entry["note"] == "received via email"
    assert entry["seq"] == 2


def test_add_missing_file_raises(case, tmp_path):
    with pytest.raises(CaseError):
        case.add_file(tmp_path / "ghost.txt", "D. Mistry")


def test_hash_chaining_links_entries(case, sample):
    first = case.add_file(sample, "D. Mistry")
    second = case.add_note("D. Mistry", "handed to lab")
    assert second["prev_hash"] == first["entry_hash"]
    assert entry_hash(second) == second["entry_hash"]


def test_verify_ok_on_clean_case(case, sample):
    case.add_file(sample, "D. Mistry")
    result = case.verify()
    assert result["ok"] is True
    assert result["problems"] == []
    assert result["entries"] == 2


def test_verify_detects_file_tampering(case, sample):
    case.add_file(sample, "D. Mistry")
    sample.write_bytes(b"tampered contents")
    result = case.verify()
    assert result["ok"] is False
    assert any("changed" in p for p in result["problems"])


def test_verify_detects_missing_file(case, sample):
    case.add_file(sample, "D. Mistry")
    sample.unlink()
    result = case.verify()
    assert result["ok"] is False
    assert any("missing" in p for p in result["problems"])


def test_verify_detects_ledger_edit(case, sample):
    case.add_file(sample, "D. Mistry", note="original note")
    lines = case.ledger_path.read_text().splitlines()
    edited = json.loads(lines[1])
    edited["note"] = "rewritten history"
    lines[1] = json.dumps(edited, sort_keys=True)
    case.ledger_path.write_text("\n".join(lines) + "\n")
    result = case.verify(rehash_files=False)
    assert result["ok"] is False
    assert any("modified" in p for p in result["problems"])


def test_verify_detects_deleted_entry(case, sample):
    case.add_file(sample, "D. Mistry")
    case.add_note("D. Mistry", "second")
    lines = case.ledger_path.read_text().splitlines()
    case.ledger_path.write_text("\n".join([lines[0], lines[2]]) + "\n")
    result = case.verify(rehash_files=False)
    assert result["ok"] is False


def test_search_finds_entries(case, sample):
    case.add_file(sample, "D. Mistry", note="bank statement scan")
    case.add_note("D. Mistry", "sealed in envelope")
    assert len(case.search("bank")) == 1
    assert len(case.search("ENVELOPE")) == 1
    assert len(case.search("nothing-matches-this")) == 0


def test_report_markdown_contains_case_and_items(case, sample):
    case.add_file(sample, "D. Mistry", note="exhibit A")
    report = case.report_markdown()
    assert "CASE-001" in report
    assert "screenshot.png" in report
    assert "Ledger integrity:** OK" in report
