INSERT INTO patients (
    name,
    patient_status,
    created_at,
    updated_at,
    deleted_at,
    voice_registered
)
SELECT
    '김범석',
    'ADMITTED',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP,
    NULL,
    false
WHERE NOT EXISTS (
    SELECT 1
    FROM patients
    WHERE name = '김범석'
);

INSERT INTO tablets (
    tablet_id,
    hardware_id,
    tablet_status,
    created_at,
    deleted_at
)
VALUES (
           'TAB-001',
           'HW-TAB-001',
           'ACTIVE',
           CURRENT_TIMESTAMP,
           NULL
       )
ON CONFLICT (tablet_id) DO NOTHING;

INSERT INTO robots (
    robot_id,
    serial_number,
    robot_status,
    created_at,
    deleted_at
)
VALUES (
           'ROB-001',
           'SN-ROB-001',
           'ACTIVE',
           CURRENT_TIMESTAMP,
           NULL
       )
ON CONFLICT (robot_id) DO NOTHING;

INSERT INTO staff (
    login_id,
    name,
    role,
    department,
    password_hash,
    created_at
)
VALUES
    (
        'nurse01',
        '김간호',
        'NURSE',
        '3병동',
        '{noop}password',
        CURRENT_TIMESTAMP
    ),
    (
        'admin01',
        '정예진',
        'ADMIN',
        '시스템관리',
        '{noop}password',
        CURRENT_TIMESTAMP
    )
ON CONFLICT (login_id) DO NOTHING;

INSERT INTO bed_stations (
    room_code,
    bed_number,
    tablet_id,
    robot_id,
    patient_id,
    bed_station_status,
    updated_at
)
SELECT
    '301',
    '1',
    'TAB-001',
    'ROB-001',
    p.patient_id,
    'ACTIVE',
    CURRENT_TIMESTAMP
FROM patients p
WHERE p.name = '김범석'
ON CONFLICT (room_code, bed_number) DO NOTHING;

INSERT INTO prohibited_items (
    item_name,
    category,
    reason,
    prohibited_item_status,
    created_at,
    updated_at
)
VALUES
    (
        '가위',
        'SHARP_OBJECT',
        '날카로운 물품은 환자 안전상 로봇 전달 대상에서 제외됩니다.',
        'ACTIVE',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '유리컵',
        'GLASS',
        '파손 위험이 있어 로봇 전달 대상에서 제외됩니다.',
        'ACTIVE',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '약',
        'DRUG',
        '의약품은 의료진 확인 없이 전달할 수 없습니다.',
        'ACTIVE',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '뜨거운 음식',
        'FOOD',
        '화상 위험이 있어 로봇 전달 대상에서 제외됩니다.',
        'ACTIVE',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '주사기',
        'MEDICAL_DEVICE',
        '의료기기는 의료진 확인 없이 전달할 수 없습니다.',
        'ACTIVE',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    )
ON CONFLICT (item_name) DO NOTHING;