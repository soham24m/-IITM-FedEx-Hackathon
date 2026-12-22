import pytest
from causalmind.core import Evidence, ReadOnlyGateway, Hypothesis, diagnose, robust_z_score, validate_citations

def test_write_refused():
    class P:
        def read(self, operation, params): return []
    gateway = ReadOnlyGateway({"demo": P()})
    with pytest.raises(PermissionError): gateway.query("demo", "delete", {})
    assert gateway.audit == []

def test_masking_and_hash():
    e = Evidence.create("logs", "q", "5m", "now", "token=secret me@example.com")
    assert "secret" not in e.content and "me@example.com" not in e.content and len(e.digest) == 64

def test_citations_and_weak_evidence():
    with pytest.raises(ValueError): validate_citations([Hypothesis("h", "x", "y", ["missing"])], [])
    assert diagnose({"component": "payment"}, [])["status"] == "undetermined"

def test_robust_outlier():
    assert robust_z_score([1, 1, 1, 1, 1, 50]) == 10.0
