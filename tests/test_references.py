import pytest

from scripts.check_references import check_references


@pytest.fixture
def case(tmp_path):
    for service in ("shop", "crm"):
        mockup = tmp_path / "mockups" / service
        mockup.mkdir(parents=True)
        (mockup / "mockup.yaml").write_text("entities: {users: {}}")
        (tmp_path / "data" / service).mkdir(parents=True)
    (tmp_path / "case.yaml").write_text(
        "cross_references:\n- from: shop.users.owners.ids\n  to: crm.users.id\n"
    )
    (tmp_path / "data/shop/users.json").write_text('[{"owners":[{"ids":["a","b"]},{"ids":null}]}]')
    (tmp_path / "data/crm/users.json").write_text('[{"id":"a"},{"id":"b"},{"id":"c"}]')
    return tmp_path


def test_nested_source_is_a_subset_of_target(case):
    check_references(case)
    (case / "data/crm/users.json").write_text('[{"id":"a"}]')
    with pytest.raises(ValueError, match="shop.users.owners.ids -> crm.users.id.*'b'"):
        check_references(case)


def test_missing_files_and_empty_sources_do_not_pass(case):
    (case / "data/crm/users.json").unlink()
    with pytest.raises(FileNotFoundError):
        check_references(case)
    (case / "data/shop/users.json").write_text('[{"owner": "typo"}]')
    with pytest.raises(ValueError, match="no source values"):
        check_references(case)


def test_undeclared_entity(case):
    (case / "mockups/crm/mockup.yaml").write_text("entities: {}")
    with pytest.raises(ValueError, match="unknown entity crm.users"):
        check_references(case)
