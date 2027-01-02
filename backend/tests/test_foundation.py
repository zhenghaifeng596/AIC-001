import sys
from importlib.metadata import version

import ai_company


def test_package_can_be_imported() -> None:
    assert ai_company.__version__ == "0.1.0"


def test_package_metadata_matches_source() -> None:
    assert version("ai-company") == ai_company.__version__


def test_backend_tests_use_python_3_13() -> None:
    assert sys.version_info[:2] == (3, 13)
