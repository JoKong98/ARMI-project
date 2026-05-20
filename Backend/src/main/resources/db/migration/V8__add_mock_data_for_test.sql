DO $$
DECLARE
    r RECORD;
    v_patient_id BIGINT;
    v_bed_station_id BIGINT;
    v_session_id BIGINT;
    v_request_id BIGINT;
    v_mission_id BIGINT;
    v_tablet_id VARCHAR(20);
    v_hardware_id VARCHAR(20);
    v_robot_id VARCHAR(20);
    v_serial_number VARCHAR(50);
BEGIN
    CREATE TEMP TABLE mock_staff (
        login_id VARCHAR(50) PRIMARY KEY,
        name VARCHAR(50) NOT NULL,
        role VARCHAR(20) NOT NULL,
        department VARCHAR(50) NULL,
        password_hash VARCHAR(255) NOT NULL
    ) ON COMMIT DROP;

    INSERT INTO mock_staff (login_id, name, role, department, password_hash)
    VALUES
        ('nurse01', '김간호', 'NURSE', '5병동', '{noop}password'),
        ('nurse02', '이간호', 'NURSE', '5병동', '{noop}password'),
        ('doctor01', '박주치', 'DOCTOR', '재활의학과', '{noop}password');

    FOR r IN SELECT * FROM mock_staff LOOP
        IF EXISTS (
            SELECT 1
            FROM staff s
            WHERE s.login_id = r.login_id
              AND s.role <> r.role
        ) THEN
            RAISE EXCEPTION 'Mock staff % already exists with a different role.', r.login_id;
        END IF;

        INSERT INTO staff (login_id, name, role, department, password_hash, created_at)
        SELECT r.login_id, r.name, r.role, r.department, r.password_hash, CURRENT_TIMESTAMP
        WHERE NOT EXISTS (
            SELECT 1
            FROM staff s
            WHERE s.login_id = r.login_id
        );
    END LOOP;

    CREATE TEMP TABLE mock_patients (
        source_patient_id INT PRIMARY KEY,
        name VARCHAR(50) NOT NULL,
        age SMALLINT NOT NULL,
        sex VARCHAR(10) NOT NULL,
        patient_status VARCHAR(20) NOT NULL,
        room_code VARCHAR(20) NOT NULL,
        bed_number VARCHAR(10) NOT NULL
    ) ON COMMIT DROP;

    INSERT INTO mock_patients (source_patient_id, name, age, sex, patient_status, room_code, bed_number)
    VALUES
        (101, '이선휘', 55, 'FEMALE', 'ADMITTED', '301', '2'),
        (102, '정에진', 68, 'MALE', 'ADMITTED', '301', '3'),
        (103, '조휘람', 47, 'FEMALE', 'ADMITTED', '302', '1'),
        (104, '김준수', 72, 'MALE', 'ADMITTED', '302', '2'),
        (105, '한의표', 61, 'FEMALE', 'ADMITTED', '303', '1'),
        (106, '정유진', 59, 'FEMALE', 'ADMITTED', '303', '2'),
        (107, '김민정', 64, 'FEMALE', 'ADMITTED', '304', '1'),
        (108, '김도형', 70, 'MALE', 'ADMITTED', '304', '2'),
        (109, '성민주', 52, 'FEMALE', 'ADMITTED', '305', '1');

    FOR r IN SELECT * FROM mock_patients LOOP
        v_tablet_id := 'TAB-' || r.room_code || r.bed_number;
        v_hardware_id := 'HW-' || v_tablet_id;
        v_robot_id := 'ROB-' || r.room_code || r.bed_number;
        v_serial_number := 'SN-' || v_robot_id;

        SELECT p.patient_id
        INTO v_patient_id
        FROM patients p
        WHERE p.name = r.name
          AND p.deleted_at IS NULL
        LIMIT 1;

        IF v_patient_id IS NULL THEN
            INSERT INTO patients (
                name,
                age,
                sex,
                patient_status,
                created_at,
                updated_at,
                deleted_at,
                voice_registered
            )
            VALUES (
                r.name,
                r.age,
                r.sex,
                r.patient_status,
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP,
                NULL,
                false
            )
            RETURNING patient_id INTO v_patient_id;
        ELSIF EXISTS (
            SELECT 1
            FROM patients p
            WHERE p.patient_id = v_patient_id
              AND (
                  p.age <> r.age
                  OR p.sex <> r.sex
                  OR p.patient_status <> r.patient_status
              )
        ) THEN
            RAISE EXCEPTION 'Mock patient % already exists with different values.', r.name;
        END IF;

        IF EXISTS (
            SELECT 1
            FROM tablets t
            WHERE t.tablet_id = v_tablet_id
              AND (
                  t.hardware_id <> v_hardware_id
                  OR t.tablet_status <> 'ACTIVE'
                  OR t.deleted_at IS NOT NULL
              )
        ) THEN
            RAISE EXCEPTION 'Mock tablet % already exists with different values.', v_tablet_id;
        END IF;

        INSERT INTO tablets (tablet_id, hardware_id, tablet_status, created_at, deleted_at)
        SELECT v_tablet_id, v_hardware_id, 'ACTIVE', CURRENT_TIMESTAMP, NULL
        WHERE NOT EXISTS (
            SELECT 1
            FROM tablets t
            WHERE t.tablet_id = v_tablet_id
        );

        IF EXISTS (
            SELECT 1
            FROM robots rb
            WHERE rb.robot_id = v_robot_id
              AND (
                  rb.serial_number <> v_serial_number
                  OR rb.robot_status <> 'ACTIVE'
                  OR rb.deleted_at IS NOT NULL
              )
        ) THEN
            RAISE EXCEPTION 'Mock robot % already exists with different values.', v_robot_id;
        END IF;

        INSERT INTO robots (robot_id, serial_number, robot_status, created_at, deleted_at)
        SELECT v_robot_id, v_serial_number, 'ACTIVE', CURRENT_TIMESTAMP, NULL
        WHERE NOT EXISTS (
            SELECT 1
            FROM robots rb
            WHERE rb.robot_id = v_robot_id
        );

        IF EXISTS (
            SELECT 1
            FROM bed_stations b
            WHERE b.patient_id = v_patient_id
              AND (b.room_code <> r.room_code OR b.bed_number <> r.bed_number)
        ) THEN
            RAISE EXCEPTION 'Mock patient % is already assigned to another bed station.', r.name;
        END IF;

        IF EXISTS (
            SELECT 1
            FROM bed_stations b
            WHERE b.tablet_id = v_tablet_id
              AND (b.room_code <> r.room_code OR b.bed_number <> r.bed_number)
        ) THEN
            RAISE EXCEPTION 'Mock tablet % is already assigned to another bed station.', v_tablet_id;
        END IF;

        IF EXISTS (
            SELECT 1
            FROM bed_stations b
            WHERE b.robot_id = v_robot_id
              AND (b.room_code <> r.room_code OR b.bed_number <> r.bed_number)
        ) THEN
            RAISE EXCEPTION 'Mock robot % is already assigned to another bed station.', v_robot_id;
        END IF;

        IF EXISTS (
            SELECT 1
            FROM bed_stations b
            WHERE b.room_code = r.room_code
              AND b.bed_number = r.bed_number
              AND (
                  (b.tablet_id IS NOT NULL AND b.tablet_id <> v_tablet_id)
                  OR (b.robot_id IS NOT NULL AND b.robot_id <> v_robot_id)
                  OR (b.patient_id IS NOT NULL AND b.patient_id <> v_patient_id)
                  OR b.bed_station_status <> 'ACTIVE'
              )
        ) THEN
            RAISE EXCEPTION 'Mock bed station %.% already has a different mapping.', r.room_code, r.bed_number;
        END IF;

        INSERT INTO bed_stations (
            room_code,
            bed_number,
            tablet_id,
            robot_id,
            patient_id,
            bed_station_status,
            updated_at
        )
        VALUES (
            r.room_code,
            r.bed_number,
            v_tablet_id,
            v_robot_id,
            v_patient_id,
            'ACTIVE',
            CURRENT_TIMESTAMP
        )
        ON CONFLICT (room_code, bed_number) DO NOTHING;

        SELECT b.bed_station_id
        INTO v_bed_station_id
        FROM bed_stations b
        WHERE b.room_code = r.room_code
          AND b.bed_number = r.bed_number;

        SELECT s.session_id
        INTO v_session_id
        FROM sessions s
        WHERE s.tablet_id = v_tablet_id
          AND s.ended_at IS NULL
        ORDER BY s.started_at DESC
        LIMIT 1;

        IF v_session_id IS NULL THEN
            INSERT INTO sessions (patient_id, tablet_id, bed_station_id, started_at, ended_at)
            VALUES (v_patient_id, v_tablet_id, v_bed_station_id, CURRENT_TIMESTAMP, NULL)
            RETURNING session_id INTO v_session_id;
        ELSIF EXISTS (
            SELECT 1
            FROM sessions s
            WHERE s.session_id = v_session_id
              AND (
                  s.patient_id <> v_patient_id
                  OR s.bed_station_id IS DISTINCT FROM v_bed_station_id
              )
        ) THEN
            RAISE EXCEPTION 'Mock active session for tablet % already exists with different values.', v_tablet_id;
        END IF;
    END LOOP;

    CREATE TEMP TABLE mock_nurse_calls (
        source_patient_id INT NOT NULL,
        priority VARCHAR(20) NOT NULL,
        nurse_call_status VARCHAR(20) NOT NULL,
        request_text TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        resolved_at TIMESTAMPTZ NULL
    ) ON COMMIT DROP;

    INSERT INTO mock_nurse_calls (
        source_patient_id,
        priority,
        nurse_call_status,
        request_text,
        created_at,
        resolved_at
    )
    VALUES
        (101, 'NORMAL', 'PENDING', '물 한 잔 부탁드려요.', '2026-05-20T09:05:00+09:00', NULL),
        (102, 'NORMAL', 'PENDING', '침대 등받이를 조금 올려주세요.', '2026-05-20T09:07:00+09:00', NULL),
        (103, 'EMERGENCY', 'PENDING', '수술 부위에서 피가 나는 것 같아요.', '2026-05-20T10:16:00+09:00', NULL),
        (104, 'NORMAL', 'PENDING', '안경이 떨어졌는데 주워주세요.', '2026-05-20T09:12:00+09:00', NULL),
        (105, 'EMERGENCY', 'PENDING', '숨이 차고 어지러워요. 빨리 와주세요.', '2026-05-20T10:20:00+09:00', NULL),
        (106, 'NORMAL', 'PENDING', '물병 뚜껑이 안 열려요.', '2026-05-20T09:30:00+09:00', NULL);

    FOR r IN
        SELECT
            n.*,
            p.name,
            p.room_code,
            p.bed_number
        FROM mock_nurse_calls n
        JOIN mock_patients p ON p.source_patient_id = n.source_patient_id
        ORDER BY n.created_at
    LOOP
        v_tablet_id := 'TAB-' || r.room_code || r.bed_number;

        SELECT p.patient_id
        INTO v_patient_id
        FROM patients p
        WHERE p.name = r.name
          AND p.deleted_at IS NULL
        LIMIT 1;

        SELECT s.session_id
        INTO v_session_id
        FROM sessions s
        WHERE s.tablet_id = v_tablet_id
          AND s.ended_at IS NULL
        ORDER BY s.started_at DESC
        LIMIT 1;

        IF v_patient_id IS NULL OR v_session_id IS NULL THEN
            RAISE EXCEPTION 'Missing patient/session for nurse call mock row. patient=%, tablet=%', r.name, v_tablet_id;
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM nurse_calls n
            JOIN missions m ON m.mission_id = n.mission_id
            JOIN requests req ON req.request_id = m.request_id
            JOIN chat_messages c ON c.request_id = req.request_id
            WHERE n.patient_id = v_patient_id
              AND m.task_type = 'NURSE_CALL'
              AND c.user_text = r.request_text
              AND req.created_at = r.created_at
        ) THEN
            INSERT INTO requests (session_id, patient_id, request_status, created_at, updated_at)
            VALUES (v_session_id, v_patient_id, 'COMPLETED', r.created_at, r.created_at)
            RETURNING request_id INTO v_request_id;

            INSERT INTO missions (
                request_id,
                session_id,
                task_type,
                intent,
                input_type,
                mission_status,
                created_at,
                updated_at
            )
            VALUES (
                v_request_id,
                v_session_id,
                'NURSE_CALL',
                'CALL_NURSE',
                'TOUCH',
                'COMPLETED',
                r.created_at,
                r.created_at
            )
            RETURNING mission_id INTO v_mission_id;

            INSERT INTO chat_messages (
                request_id,
                session_id,
                patient_id,
                user_text,
                ai_response_text,
                intent,
                task_type,
                created_at,
                responded_at
            )
            VALUES (
                v_request_id,
                v_session_id,
                v_patient_id,
                r.request_text,
                '간호사 호출을 접수했습니다.',
                'CALL_NURSE',
                'NURSE_CALL',
                r.created_at,
                r.created_at
            );

            INSERT INTO nurse_calls (
                mission_id,
                patient_id,
                priority,
                nurse_call_status,
                created_at,
                resolved_at
            )
            VALUES (
                v_mission_id,
                v_patient_id,
                r.priority,
                r.nurse_call_status,
                r.created_at,
                r.resolved_at
            );
        END IF;
    END LOOP;

    CREATE TEMP TABLE mock_inquiries (
        source_patient_id INT NOT NULL,
        content TEXT NOT NULL,
        raw_text TEXT NOT NULL,
        memo_text TEXT NULL,
        category VARCHAR(30) NOT NULL,
        inquiry_status VARCHAR(20) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        resolved_by BIGINT NULL,
        resolved_at TIMESTAMPTZ NULL
    ) ON COMMIT DROP;

    INSERT INTO mock_inquiries (
        source_patient_id,
        content,
        raw_text,
        memo_text,
        category,
        inquiry_status,
        created_at,
        resolved_by,
        resolved_at
    )
    VALUES
        (101, '오른쪽 무릎 통증 호소', '오른쪽 무릎이 아파서 걸을 때 불편해요.', '회진 시 통증 위치와 보행 가능 여부 확인 필요', 'SYMPTOM_REPORT', 'PENDING', '2026-05-20T09:50:00+09:00', NULL, NULL),
        (101, '진통제 복용 가능 시간 문의', '다음 진통제는 언제 먹을 수 있는지 궁금해요.', '처방 간격 및 통증 조절 계획 설명 필요', 'PATIENT_QUESTION', 'PENDING', '2026-05-20T10:05:00+09:00', NULL, NULL),
        (102, '어지럼 증상 반복 호소', '앉았다가 일어나면 머리가 핑 도는 느낌이 있어요.', '기립성 어지럼 여부와 혈압 확인 필요', 'SYMPTOM_REPORT', 'PENDING', '2026-05-20T09:53:00+09:00', NULL, NULL),
        (102, '퇴원 가능 시점 문의', '제가 언제쯤 퇴원할 수 있는지 알고 싶습니다.', '회복 경과와 퇴원 기준 설명 필요', 'PATIENT_QUESTION', 'PENDING', '2026-05-20T10:07:00+09:00', NULL, NULL),
        (103, '수술 부위 당김 증상 호소', '수술한 부위가 당기고 움직일 때 불편해요.', '상처 부위 상태와 움직임 제한 확인 필요', 'SYMPTOM_REPORT', 'PENDING', '2026-05-20T09:56:00+09:00', NULL, NULL),
        (103, '침상 이동 시 보조 요청', '혼자 일어나기 불안해서 이동할 때 도와주셨으면 해요.', '낙상 위험 안내 및 이동 보조 필요', 'CARE_REQUEST', 'PENDING', '2026-05-20T10:31:00+09:00', NULL, NULL),
        (104, '왼쪽 어깨 통증 호소', '왼쪽 어깨가 뻐근하고 팔을 들기 어렵습니다.', '통증 범위와 운동 제한 확인 필요', 'SYMPTOM_REPORT', 'PENDING', '2026-05-20T09:59:00+09:00', NULL, NULL),
        (104, '약 복용 후 졸림 문의', '약을 먹고 나면 너무 졸린데 괜찮은 건가요?', '복용 약물 부작용 가능성 설명 필요', 'PATIENT_QUESTION', 'PENDING', '2026-05-20T10:13:00+09:00', NULL, NULL),
        (105, '목과 어깨 결림 호소', '목이랑 어깨가 계속 뻐근해서 불편해요.', '자세, 베개 높이, 통증 지속 여부 확인 필요', 'DISCOMFORT_REPORT', 'PENDING', '2026-05-20T10:02:00+09:00', NULL, NULL),
        (106, '식욕 저하와 메스꺼움 호소', '입맛이 없고 조금 메스꺼워서 식사를 다 못 하겠어요.', '오심 정도와 식사량 변화 확인 필요', 'SYMPTOM_REPORT', 'PENDING', '2026-05-20T10:37:00+09:00', NULL, NULL),
        (106, '재활 운동 시작 시점 문의', '재활 운동은 언제부터 시작하면 되는지 궁금합니다.', '재활 시작 기준과 금기 동작 안내 필요', 'PATIENT_QUESTION', 'PENDING', '2026-05-20T10:17:00+09:00', NULL, NULL),
        (107, '침상 주변 정리 요청', '침대 주변 물건이 많아서 일어나기 불편합니다.', '낙상 위험 물품 정리 및 이동 동선 확보 필요', 'CARE_REQUEST', 'PENDING', '2026-05-20T11:22:00+09:00', NULL, NULL),
        (107, '소음으로 인한 불편 호소', '복도 소리가 커서 쉬기가 어렵습니다.', '환경 조정 가능 여부 확인 필요', 'DISCOMFORT_REPORT', 'PENDING', '2026-05-20T11:40:00+09:00', NULL, NULL),
        (108, '물리치료 일정 문의', '오늘 물리치료는 몇 시에 가는지 알고 싶습니다.', '물리치료 예약 시간 확인 필요', 'PATIENT_QUESTION', 'PENDING', '2026-05-20T11:08:00+09:00', NULL, NULL),
        (109, '보호자 상담 요청', '보호자가 오면 상태 설명을 같이 듣고 싶어요.', '보호자 상담 가능 시간 조율 필요', 'CARE_REQUEST', 'PENDING', '2026-05-20T11:28:00+09:00', NULL, NULL);

    FOR r IN
        SELECT
            i.*,
            p.name,
            p.room_code,
            p.bed_number
        FROM mock_inquiries i
        JOIN mock_patients p ON p.source_patient_id = i.source_patient_id
        ORDER BY i.created_at
    LOOP
        v_tablet_id := 'TAB-' || r.room_code || r.bed_number;

        SELECT p.patient_id
        INTO v_patient_id
        FROM patients p
        WHERE p.name = r.name
          AND p.deleted_at IS NULL
        LIMIT 1;

        SELECT s.session_id
        INTO v_session_id
        FROM sessions s
        WHERE s.tablet_id = v_tablet_id
          AND s.ended_at IS NULL
        ORDER BY s.started_at DESC
        LIMIT 1;

        IF v_patient_id IS NULL OR v_session_id IS NULL THEN
            RAISE EXCEPTION 'Missing patient/session for inquiry mock row. patient=%, tablet=%', r.name, v_tablet_id;
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM patient_inquiries i
            WHERE i.patient_id = v_patient_id
              AND i.raw_text = r.raw_text
              AND i.content = r.content
              AND i.created_at = r.created_at
        ) THEN
            INSERT INTO requests (session_id, patient_id, request_status, created_at, updated_at)
            VALUES (v_session_id, v_patient_id, 'COMPLETED', r.created_at, r.created_at)
            RETURNING request_id INTO v_request_id;

            INSERT INTO missions (
                request_id,
                session_id,
                task_type,
                intent,
                input_type,
                mission_status,
                created_at,
                updated_at
            )
            VALUES (
                v_request_id,
                v_session_id,
                'INFO_REQUEST',
                'INFO_REQUEST',
                'VOICE',
                'COMPLETED',
                r.created_at,
                r.created_at
            )
            RETURNING mission_id INTO v_mission_id;

            INSERT INTO chat_messages (
                request_id,
                session_id,
                patient_id,
                user_text,
                ai_response_text,
                intent,
                task_type,
                created_at,
                responded_at
            )
            VALUES (
                v_request_id,
                v_session_id,
                v_patient_id,
                r.raw_text,
                r.content,
                'INFO_REQUEST',
                'INFO_REQUEST',
                r.created_at,
                r.created_at
            );

            INSERT INTO patient_inquiries (
                mission_id,
                patient_id,
                raw_text,
                content,
                category,
                inquiry_status,
                memo_text,
                resolved_by,
                resolved_at,
                created_at
            )
            VALUES (
                v_mission_id,
                v_patient_id,
                r.raw_text,
                r.content,
                r.category,
                r.inquiry_status,
                r.memo_text,
                r.resolved_by,
                r.resolved_at,
                r.created_at
            );
        END IF;
    END LOOP;
END;
$$;
