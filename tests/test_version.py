import pytest

from scripts import version


def test_library_versions():
    library = version.LIBRARY
    version.check_version(library / "_template")
    for group in ("mockups", "runtime"):
        for component in (library / group).glob("*"):
            if component.is_dir() and not component.name.startswith("."):
                version.check_version(component)


def test_stamp_preserves_notes_and_ignores_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(version, "LIBRARY", tmp_path)
    component = tmp_path / "mockups" / "shop"
    component.mkdir(parents=True)
    code = component / "app.py"
    code.write_text("original")
    stamp = component / "VERSION"
    stamp.write_text("old\nlocal note\n")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(component)
    assert stamp.read_text() == "old\nlocal note\n"

    digest = version.check_version(component, write=True)
    assert stamp.read_text() == f"{digest}\nlocal note\n"
    (component / "CHANGELOG.md").write_text(digest)
    (component / ".pytest_cache").mkdir()
    (component / ".pytest_cache" / "state").touch()
    (component / "app.pyc").touch()
    assert version.check_version(component) == digest

    code.write_text("edited")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(component)
    code.write_text("original")
    code.rename(component / "renamed.py")
    with pytest.raises(ValueError, match="VERSION"):
        version.check_version(component)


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
