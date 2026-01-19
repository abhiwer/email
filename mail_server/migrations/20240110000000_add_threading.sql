ALTER TABLE emails
    ADD COLUMN IF NOT EXISTS thread_id UUID,
    ADD COLUMN IF NOT EXISTS subject_normalized TEXT;

UPDATE emails
SET subject_normalized = COALESCE(
    TRIM(regexp_replace(subject, '^((re|fw|fwd):\\s*)+', '', 'i')),
    ''
)
WHERE subject_normalized IS NULL;

UPDATE emails
SET thread_id = id
WHERE thread_id IS NULL;

ALTER TABLE emails
    ALTER COLUMN thread_id SET DEFAULT uuid_generate_v4();

CREATE INDEX IF NOT EXISTS idx_emails_thread_id
    ON emails(thread_id);

CREATE INDEX IF NOT EXISTS idx_emails_subject_normalized
    ON emails(subject_normalized);
