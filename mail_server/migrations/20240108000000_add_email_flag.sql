ALTER TABLE emails
    ADD COLUMN IF NOT EXISTS is_flagged BOOLEAN DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS idx_emails_flagged
    ON emails(is_flagged);
