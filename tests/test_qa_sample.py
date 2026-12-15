import qa_sample
from qa_sample import parse_messages

MESSAGES = """
SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES has been randomly picked for QA.
BotsId: 6513270e-269e-4d37-b2a7-4de452e6b438
SessionId: d23f0824-128b-4f33-8c5c-7fd0a6a3a450
File #1: 9531985d-5d9d-49f8-9818-e811892f902b (application/pdf)
File #2: 36f675cc-81e7-4ef5-a8e2-5d940ed90475 (application/json)
BDE_CIRBE has been randomly picked for QA.
BotsId: 6b0d549b-6f03-475a-9600-a35a099950d8
SessionId: 8d116ece-1738-47d9-bd9c-172411e20b8f
"""


def test_parses_each_message_with_its_files():
    first, second = parse_messages(MESSAGES)
    assert first.doc_type == "SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES"
    assert first.session_id == "d23f0824-128b-4f33-8c5c-7fd0a6a3a450"
    assert [(f.index, f.mime) for f in first.files] == [(1, "application/pdf"), (2, "application/json")]
    assert second.doc_type == "BDE_CIRBE"
    assert second.files == []


def test_ignores_text_without_qa_header():
    assert parse_messages("hello") == []


def test_local_names_pair_pdf_and_json_and_number_duplicates():
    from qa_sample import local_name
    single = parse_messages(MESSAGES)[0]
    assert local_name(single, 3, single.files[0]) == "03_SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES_d23f0824.pdf"
    assert local_name(single, 3, single.files[1]) == "03_SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES_d23f0824.json"
    two_pdfs = parse_messages(
        "BDE_CIRBE has been randomly picked for QA.\nSessionId: 90c192cf-d3ac-44af-8f21-ddb66cad4a26\n"
        "File #1: a170b338-3926-4059-b28c-105d1fb17c23 (application/pdf)\n"
        "File #2: 0fd630f1-f29d-4da9-953f-48f1a09f76b5 (application/pdf)\n"
        "File #3: 0cb1e29c-658c-4a14-95e6-0af593bd04cf (application/json)"
    )[0]
    assert [local_name(two_pdfs, 1, f) for f in two_pdfs.files] == [
        "01_BDE_CIRBE_90c192cf_f1.pdf", "01_BDE_CIRBE_90c192cf_f2.pdf", "01_BDE_CIRBE_90c192cf.json"]


def _touch(path, age_days=0):
    import os
    import time

    path.write_text("report", encoding="utf-8")
    stamp = time.time() - age_days * 86400
    os.utime(path, (stamp, stamp))
    return path


def test_clean_reports_deletes_only_audit_reports_in_folder(tmp_path):
    from qa_sample import clean_reports

    reports = tmp_path / "reports" / "qa_samples"
    reports.mkdir(parents=True)
    a = _touch(reports / "audit_report_20990101_000000.md")
    b = _touch(reports / "audit_report_20990102_000000.md")
    other = _touch(reports / "notes.md")
    nested_dir = reports / "sub"
    nested_dir.mkdir()
    nested = _touch(nested_dir / "audit_report_20990103_000000.md")
    outside = _touch(tmp_path / "audit_report_20990104_000000.md")
    link = reports / "audit_report_link.md"
    link.symlink_to(outside)

    deleted = clean_reports(reports)

    assert deleted == [a, b]
    assert not a.exists() and not b.exists()
    assert other.exists() and nested.exists() and outside.exists() and link.is_symlink()


def test_clean_reports_older_than_keeps_recent(tmp_path):
    from qa_sample import clean_reports

    old = _touch(tmp_path / "audit_report_old.md", age_days=40)
    recent = _touch(tmp_path / "audit_report_recent.md", age_days=2)

    assert clean_reports(tmp_path, older_than_days=30) == [old]
    assert recent.exists()


def test_clean_reports_missing_folder_is_noop(tmp_path):
    from qa_sample import clean_reports

    assert clean_reports(tmp_path / "does-not-exist") == []


def test_cli_clean_reports_combined_with_clean(tmp_path, monkeypatch, capsys):
    import sys

    import qa_sample

    downloads = tmp_path / "data" / "qa_samples"
    (downloads / "run").mkdir(parents=True)
    reports = tmp_path / "reports" / "qa_samples"
    reports.mkdir(parents=True)
    _touch(reports / "audit_report_20990101_000000.md")
    monkeypatch.setattr(qa_sample, "DOWNLOAD_ROOT", downloads)
    monkeypatch.setattr(qa_sample, "REPORTS_ROOT", reports)
    monkeypatch.setattr(sys, "argv", ["qa_sample.py", "--clean", "--clean-reports"])

    qa_sample.main()

    out = capsys.readouterr().out
    assert not downloads.exists()
    assert not list(reports.glob("*.md"))
    assert "1 report(s) deleted" in out


def test_cli_older_than_requires_clean_reports(monkeypatch):
    import sys

    import pytest

    import qa_sample

    monkeypatch.setattr(sys, "argv", ["qa_sample.py", "--older-than", "5"])
    with pytest.raises(SystemExit):
        qa_sample.main()


def test_normalize_bucket_adds_scheme_and_strips_slash():
    assert qa_sample.normalize_bucket("my-bucket") == "gs://my-bucket"
    assert qa_sample.normalize_bucket("gs://my-bucket/") == "gs://my-bucket"
    assert qa_sample.normalize_bucket(" gs://my-bucket ") == "gs://my-bucket"
    assert qa_sample.normalize_bucket(None) is None
