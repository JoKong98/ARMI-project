DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM staff_device_tokens
        GROUP BY staff_id, device_type
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'staff_device_tokens contains duplicate staff_id/device_type rows. Resolve duplicates before applying unique constraint.';
    END IF;
END
$$;

ALTER TABLE staff_device_tokens
    DROP CONSTRAINT IF EXISTS uq_staff_device_tokens_staff_device_token;

ALTER TABLE staff_device_tokens
    DROP CONSTRAINT IF EXISTS uq_staff_device_tokens_staff_device;

ALTER TABLE staff_device_tokens
    ADD CONSTRAINT uq_staff_device_tokens_staff_device
        UNIQUE (staff_id, device_type);