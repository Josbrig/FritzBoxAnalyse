"""Basistest: Paket ist importierbar und versioniert."""

import fritzboxanalyse


def test_version_vorhanden() -> None:
    assert fritzboxanalyse.__version__ == "0.1.0"
