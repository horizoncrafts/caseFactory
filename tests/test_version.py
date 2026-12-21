from scripts.version import content_hash


def test_content_hash_ignores_metadata_and_tracks_changes(tmp_path):
    code = tmp_path / "app.py"
    code.write_text("original")
    digest = content_hash(tmp_path)

    (tmp_path / "VERSION").write_text("anything\n")
    (tmp_path / "CHANGELOG.md").write_text(digest)
    (tmp_path / ".pytest_cache").mkdir()
    (tmp_path / ".pytest_cache" / "state").touch()
    (tmp_path / "app.pyc").touch()
    assert content_hash(tmp_path) == digest

    code.write_text("edited")
    assert content_hash(tmp_path) != digest

    code.write_text("original")
    code.rename(tmp_path / "renamed.py")
    assert content_hash(tmp_path) != digest
