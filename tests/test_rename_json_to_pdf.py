from rename_json_to_pdf import rename_json_for_pdf


def test_pair_is_renamed_and_moved(tmp_path):
    hot = tmp_path / "hot"
    hot.mkdir()
    (hot / "official_document.pdf").write_bytes(b"%PDF")
    (hot / "export_abc.json").write_text("{}")
    data = tmp_path / "data"

    assert rename_json_for_pdf(hot, data) == data
    assert sorted(p.name for p in data.iterdir()) == ["official_document.json", "official_document.pdf"]
    assert list(hot.iterdir()) == []


def test_waits_until_both_files_are_present(tmp_path):
    (tmp_path / "official_document.pdf").write_bytes(b"%PDF")
    assert rename_json_for_pdf(tmp_path, tmp_path / "data") is None
    assert not (tmp_path / "data").exists()


def test_never_overwrites_existing_pair(tmp_path):
    hot = tmp_path / "hot"
    hot.mkdir()
    (hot / "doc.pdf").write_bytes(b"%PDF")
    (hot / "x.json").write_text("{}")
    data = tmp_path / "data"
    data.mkdir()
    (data / "doc.pdf").write_bytes(b"old")

    assert rename_json_for_pdf(hot, data) is None
    assert (data / "doc.pdf").read_bytes() == b"old"
    assert (hot / "x.json").exists()
