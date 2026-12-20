import pytest

from scripts import version


def test_library_versions():
    library = version.LIBRARY
    version.check_version(library / "_template")
    for group in ("mockups", "runtime"):
        for entry in (library / group).glob("*"):
            if entry.is_dir() and not entry.name.startswith("."):
                version.check_version(entry)


def test_stamp_preserves_notes_and_ignores_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(version, "LIBRARY", tmp_path)
    mockup = tmp_path / "mockups" / "shop"
    mockup.mkdir(parents=True)
    code = mockup / "app.py"
    code.write_text("original")
    stamp = mockup / "VERSION"
    stamp.write_text("old\nlocal note\n")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(mockup)
    assert stamp.read_text() == "old\nlocal note\n"

    digest = version.check_version(mockup, write=True)
    assert stamp.read_text() == f"{digest}\nlocal note\n"
    (mockup / "CHANGELOG.md").write_text(digest)
    (mockup / ".pytest_cache").mkdir()
    (mockup / ".pytest_cache" / "state").touch()
    (mockup / "app.pyc").touch()
    assert version.check_version(mockup) == digest

    code.write_text("edited")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(mockup)
    code.write_text("original")
    code.rename(mockup / "renamed.py")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(mockup)


def test_cannot_stamp_case_copy(tmp_path):
    with pytest.raises(ValueError, match="library"):
        version.check_version(tmp_path, write=True)
    assert not (tmp_path / "VERSION").exists()


def test_annotated_copy_requires_review_even_with_matching_hash(tmp_path):
    stamp = tmp_path / "VERSION"
    original = version.content_hash(tmp_path) + "\nlocal paging change\n"
    stamp.write_text(original)
    with pytest.raises(ValueError, match="local paging change"):
        version.check_version(tmp_path)
    assert stamp.read_text() == original
