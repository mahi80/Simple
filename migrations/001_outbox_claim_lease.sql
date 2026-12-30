-- Add lease recovery to transactional outbox dispatch.
-- Safe to run after the application has created outbox_events.
ALTER TABLE outbox_events
    ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ NULL;

-- Recover any rows left in processing by an older dispatcher version.
UPDATE outbox_events
SET status = 'pending'
WHERE status = 'processing' AND locked_until IS NULL;
