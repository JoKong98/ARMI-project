CREATE TABLE patients (
                          patient_id BIGSERIAL PRIMARY KEY,
                          name VARCHAR(50) NOT NULL,
                          patient_status VARCHAR(20) NOT NULL DEFAULT 'ADMITTED',
                          created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                          updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                          deleted_at TIMESTAMPTZ NULL,
                          voice_registered BOOLEAN NOT NULL DEFAULT false
);

CREATE TABLE tablets (
                         tablet_id VARCHAR(20) PRIMARY KEY,
                         hardware_id VARCHAR(20) NOT NULL UNIQUE,
                         tablet_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                         created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                         deleted_at TIMESTAMPTZ NULL
);

CREATE TABLE robots (
                        robot_id VARCHAR(20) PRIMARY KEY,
                        serial_number VARCHAR(50) NOT NULL UNIQUE,
                        robot_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        deleted_at TIMESTAMPTZ NULL
);

CREATE TABLE staff (
                       staff_id BIGSERIAL PRIMARY KEY,
                       login_id VARCHAR(50) NOT NULL UNIQUE,
                       name VARCHAR(50) NOT NULL,
                       role VARCHAR(20) NOT NULL,
                       department VARCHAR(50) NULL,
                       password_hash VARCHAR(255) NOT NULL,
                       created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE bed_stations (
                              bed_station_id BIGSERIAL PRIMARY KEY,
                              room_code VARCHAR(20) NOT NULL,
                              bed_number VARCHAR(10) NOT NULL,
                              tablet_id VARCHAR(20) UNIQUE NULL,
                              robot_id VARCHAR(20) UNIQUE NULL,
                              patient_id BIGINT UNIQUE NULL,
                              bed_station_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                              updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                              CONSTRAINT uq_bed_stations_room_bed UNIQUE (room_code, bed_number),

                              CONSTRAINT fk_bed_stations_tablet
                                  FOREIGN KEY (tablet_id)
                                      REFERENCES tablets(tablet_id),

                              CONSTRAINT fk_bed_stations_robot
                                  FOREIGN KEY (robot_id)
                                      REFERENCES robots(robot_id),

                              CONSTRAINT fk_bed_stations_patient
                                  FOREIGN KEY (patient_id)
                                      REFERENCES patients(patient_id)
);

CREATE TABLE sessions (
                          session_id BIGSERIAL PRIMARY KEY,
                          patient_id BIGINT NOT NULL,
                          tablet_id VARCHAR(20) NOT NULL,
                          bed_station_id BIGINT NULL,
                          started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                          ended_at TIMESTAMPTZ NULL,

                          CONSTRAINT fk_sessions_patient
                              FOREIGN KEY (patient_id)
                                  REFERENCES patients(patient_id),

                          CONSTRAINT fk_sessions_tablet
                              FOREIGN KEY (tablet_id)
                                  REFERENCES tablets(tablet_id),

                          CONSTRAINT fk_sessions_bed_station
                              FOREIGN KEY (bed_station_id)
                                  REFERENCES bed_stations(bed_station_id)
);

CREATE TABLE requests (
                          request_id BIGSERIAL PRIMARY KEY,
                          session_id BIGINT NOT NULL,
                          patient_id BIGINT NOT NULL,
                          request_status VARCHAR(20) NOT NULL DEFAULT 'RECEIVED',
                          created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                          updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                          CONSTRAINT fk_requests_session
                              FOREIGN KEY (session_id)
                                  REFERENCES sessions(session_id),

                          CONSTRAINT fk_requests_patient
                              FOREIGN KEY (patient_id)
                                  REFERENCES patients(patient_id)
);

CREATE TABLE missions (
                          mission_id BIGSERIAL PRIMARY KEY,
                          request_id BIGINT NOT NULL,
                          session_id BIGINT NOT NULL,
                          task_type VARCHAR(30) NOT NULL,
                          intent VARCHAR(50) NOT NULL,
                          input_type VARCHAR(20) NOT NULL,
                          mission_status VARCHAR(20) NOT NULL DEFAULT 'RECEIVED',
                          fail_reason VARCHAR(255) NULL,
                          created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                          updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                          CONSTRAINT fk_missions_request
                              FOREIGN KEY (request_id)
                                  REFERENCES requests(request_id),

                          CONSTRAINT fk_missions_session
                              FOREIGN KEY (session_id)
                                  REFERENCES sessions(session_id)
);

CREATE TABLE chat_messages (
                               chat_message_id BIGSERIAL PRIMARY KEY,
                               request_id BIGINT NOT NULL UNIQUE,
                               session_id BIGINT NOT NULL,
                               patient_id BIGINT NOT NULL,
                               user_text TEXT NOT NULL,
                               ai_response_text TEXT NULL,
                               intent VARCHAR(50) NULL,
                               task_type VARCHAR(30) NULL,
                               created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                               responded_at TIMESTAMPTZ NULL,

                               CONSTRAINT fk_chat_messages_request
                                   FOREIGN KEY (request_id)
                                       REFERENCES requests(request_id),

                               CONSTRAINT fk_chat_messages_session
                                   FOREIGN KEY (session_id)
                                       REFERENCES sessions(session_id),

                               CONSTRAINT fk_chat_messages_patient
                                   FOREIGN KEY (patient_id)
                                       REFERENCES patients(patient_id)
);

CREATE TABLE nurse_calls (
                             nurse_call_id BIGSERIAL PRIMARY KEY,
                             mission_id BIGINT NOT NULL,
                             patient_id BIGINT NOT NULL,
                             priority VARCHAR(20) NOT NULL DEFAULT 'EMERGENCY',
                             nurse_call_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                             resolved_by BIGINT NULL,
                             created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                             resolved_at TIMESTAMPTZ NULL,

                             CONSTRAINT fk_nurse_calls_mission
                                 FOREIGN KEY (mission_id)
                                     REFERENCES missions(mission_id),

                             CONSTRAINT fk_nurse_calls_patient
                                 FOREIGN KEY (patient_id)
                                     REFERENCES patients(patient_id),

                             CONSTRAINT fk_nurse_calls_resolved_by
                                 FOREIGN KEY (resolved_by)
                                     REFERENCES staff(staff_id)
);

CREATE TABLE patient_inquiries (
                                   patient_inquiry_id BIGSERIAL PRIMARY KEY,
                                   mission_id BIGINT NOT NULL,
                                   patient_id BIGINT NOT NULL,
                                   raw_text TEXT NOT NULL,
                                   content TEXT NOT NULL,
                                   category VARCHAR(30) NOT NULL,
                                   inquiry_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                                   memo_text TEXT NULL,
                                   resolved_by BIGINT NULL,
                                   resolved_at TIMESTAMPTZ NULL,
                                   created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                                   CONSTRAINT fk_patient_inquiries_mission
                                       FOREIGN KEY (mission_id)
                                           REFERENCES missions(mission_id),

                                   CONSTRAINT fk_patient_inquiries_patient
                                       FOREIGN KEY (patient_id)
                                           REFERENCES patients(patient_id),

                                   CONSTRAINT fk_patient_inquiries_resolved_by
                                       FOREIGN KEY (resolved_by)
                                           REFERENCES staff(staff_id)
);

CREATE TABLE robot_action_logs (
                                   robot_action_log_id BIGSERIAL PRIMARY KEY,
                                   mission_id BIGINT NOT NULL,
                                   robot_id VARCHAR(20) NOT NULL,
                                   action_type VARCHAR(50) NOT NULL,
                                   result VARCHAR(20) NULL,
                                   task_status VARCHAR(30) NULL,
                                   error_code VARCHAR(50) NULL,
                                   error_details TEXT NULL,
                                   message TEXT NULL,
                                   retry_count INT NULL,
                                   execution_time_ms BIGINT NULL,
                                   control_request_id VARCHAR(64) NULL,
                                   created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                                   CONSTRAINT fk_robot_action_logs_mission
                                       FOREIGN KEY (mission_id)
                                           REFERENCES missions(mission_id),

                                   CONSTRAINT fk_robot_action_logs_robot
                                       FOREIGN KEY (robot_id)
                                           REFERENCES robots(robot_id)
);

CREATE TABLE prohibited_items (
                                  prohibited_item_id BIGSERIAL PRIMARY KEY,
                                  item_name VARCHAR(100) NOT NULL UNIQUE,
                                  category VARCHAR(50) NOT NULL,
                                  reason TEXT NOT NULL,
                                  prohibited_item_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                                  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                                  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_sessions_patient_id ON sessions(patient_id);
CREATE INDEX idx_sessions_tablet_id ON sessions(tablet_id);
CREATE INDEX idx_sessions_bed_station_id ON sessions(bed_station_id);

CREATE INDEX idx_requests_session_id ON requests(session_id);
CREATE INDEX idx_requests_patient_id ON requests(patient_id);
CREATE INDEX idx_requests_status ON requests(request_status);

CREATE INDEX idx_missions_request_id ON missions(request_id);
CREATE INDEX idx_missions_session_id ON missions(session_id);
CREATE INDEX idx_missions_status ON missions(mission_status);

CREATE INDEX idx_chat_messages_session_id ON chat_messages(session_id);
CREATE INDEX idx_chat_messages_patient_id ON chat_messages(patient_id);

CREATE INDEX idx_nurse_calls_mission_id ON nurse_calls(mission_id);
CREATE INDEX idx_nurse_calls_patient_id ON nurse_calls(patient_id);
CREATE INDEX idx_nurse_calls_status ON nurse_calls(nurse_call_status);

CREATE INDEX idx_patient_inquiries_mission_id ON patient_inquiries(mission_id);
CREATE INDEX idx_patient_inquiries_patient_id ON patient_inquiries(patient_id);
CREATE INDEX idx_patient_inquiries_status ON patient_inquiries(inquiry_status);

CREATE INDEX idx_robot_action_logs_mission_id ON robot_action_logs(mission_id);
CREATE INDEX idx_robot_action_logs_robot_id ON robot_action_logs(robot_id);
CREATE INDEX idx_robot_action_logs_control_request_id ON robot_action_logs(control_request_id);

CREATE INDEX idx_prohibited_items_status ON prohibited_items(prohibited_item_status);