import pytest

from tt_referee import download


def test_fetch_skips_files_already_present(tmp_path, monkeypatch):
    (tmp_path / "markup" / "test_1").mkdir(parents=True)
    (tmp_path / "markup" / "test_1" / "events_markup.json").write_text("{}")
    (tmp_path / "extended").mkdir()
    (tmp_path / "extended" / "test_1.json").write_text("{}")

    def no_network(*a, **k):
        raise AssertionError("should not download")

    monkeypatch.setattr(download.urllib.request, "urlopen", no_network)
    download.fetch(["test_1"], videos=False, root=tmp_path)


def test_fetch_rejects_unknown_name(tmp_path):
    with pytest.raises(ValueError):
        download.fetch(["game_9"], videos=False, root=tmp_path)
