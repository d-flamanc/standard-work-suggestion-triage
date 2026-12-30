"""Wiring check: the project resolves and imports the shared standard-work package."""

import standard_work


def test_standard_work_is_importable():
    assert standard_work.__version__
