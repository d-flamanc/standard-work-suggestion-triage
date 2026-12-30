"""Smoke test: the package imports and reports a version."""

import standard_work


def test_package_has_a_version():
    assert standard_work.__version__
