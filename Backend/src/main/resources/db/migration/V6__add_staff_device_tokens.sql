CREATE TABLE staff_device_tokens (
    staff_device_token_id BIGSERIAL PRIMARY KEY,
    staff_id BIGINT NOT NULL,
    device_type VARCHAR(30) NOT NULL,
    fcm_token TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_staff_device_tokens_staff
        FOREIGN KEY (staff_id)
            REFERENCES staff(staff_id),

    CONSTRAINT uq_staff_device_tokens_staff_device_token
        UNIQUE (staff_id, device_type, fcm_token)
);

CREATE INDEX idx_staff_device_tokens_device_active
    ON staff_device_tokens(device_type, active);

CREATE INDEX idx_staff_device_tokens_staff_id
    ON staff_device_tokens(staff_id);
