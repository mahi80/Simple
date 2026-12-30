from app.models import EnterpriseRecord

def can_access(record: EnterpriseRecord, tenant_id: str, user_id: str, group_ids: set[str]) -> bool:
    """Fail-closed source ACL check; call before any record is added to model context."""
    if record.tenant_id != tenant_id or record.is_deleted:
        return False
    acl = record.permissions
    if acl.tenant_id != tenant_id:
        return False
    if acl.visibility == "tenant":
        return True
    if acl.visibility == "user":
        return user_id in acl.allowed_user_ids
    return bool(group_ids.intersection(acl.allowed_group_ids))
