from app.tests_catalog.catalog import AUDIT_TEST_CATALOG


def test_catalog_contains_26_audit_tests() -> None:
    assert len(AUDIT_TEST_CATALOG) == 26
    assert {item["code"] for item in AUDIT_TEST_CATALOG} >= {"C-16", "C-30"}
