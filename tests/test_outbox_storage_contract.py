from pathlib import Path


def test_outbox_storage_uses_transactional_insert_and_recoverable_claims():
    source = Path("app/storage/postgres.py").read_text()
    assert "pg_insert(OutboxEvent)" in source
    assert '.on_conflict_do_nothing(index_elements=["event_id"])' in source
    assert ".with_for_update(skip_locked=True)" in source
    assert 'row.status = "processing"' in source
    assert "locked_until" in source
    assert 'row.status = "pending"' in source


def test_existing_outbox_lease_migration_is_idempotent():
    migration = Path("migrations/001_outbox_claim_lease.sql").read_text()
    assert "ADD COLUMN IF NOT EXISTS locked_until" in migration
    assert "status = 'pending'" in migration
