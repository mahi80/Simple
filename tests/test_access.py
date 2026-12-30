from app.models import EnterpriseRecord, Permission
from app.security.access import can_access

def record(visibility="group"):
    return EnterpriseRecord(id="r1",source="mock",source_id="1",tenant_id="t1",
        record_type="document",title="Secret",permissions=Permission(
            tenant_id="t1",visibility=visibility,allowed_group_ids=["g1"],allowed_user_ids=["u1"]))

def test_tenant_isolation_is_fail_closed():
    assert not can_access(record(), "other-tenant", "u1", {"g1"})

def test_group_acl():
    assert can_access(record(), "t1", "u2", {"g1"})
    assert not can_access(record(), "t1", "u2", {"g2"})

def test_user_acl():
    assert can_access(record("user"), "t1", "u1", set())
    assert not can_access(record("user"), "t1", "u2", set())
