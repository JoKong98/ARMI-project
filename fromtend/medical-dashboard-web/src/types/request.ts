/**
 * API 명세 기준 enum (서버 전송 값 그대로 사용)
 * EMERGENCY: 환자가 긴급 호출 버튼을 직접 누른 경우
 * NORMAL:    AI 대화 중 이관된 일반 요청
 */
export type Priority = 'EMERGENCY' | 'HIGH' | 'NORMAL';

/**
 * API 명세 기준 상태 enum
 * PENDING     → 미응답
 * IN_PROGRESS → 응답 중
 * RESOLVED    → 완료
 * CANCELED    → 취소
 */
export type RequestStatus = 'PENDING' | 'IN_PROGRESS' | 'RESOLVED' | 'CANCELED';

export interface RequestItem {
  /** nurseCallId — 서버는 Long, 프론트는 string으로 처리 */
  id: string;
  robotId?: string;
  missionId?: number | null;
  missionStatus?: string | null;
  patientId?: number;
  patientName: string;
  bedStationId?: number;
  /** 병실 코드 (ex: "501") */
  roomCode: string;
  /** 침상 번호 (ex: "A") */
  bedNumber?: string;
  priority: Priority;
  status: RequestStatus;
  createdAt: string;    // ISO 8601
  resolvedAt?: string;  // 완료 시각 (RESOLVED 상태)

  // ──────────────────────────────────────────────────────────────────
  // ⚠️ 이하 필드는 현재 API 명세에 없음 — 백엔드 추가 협의 필요
  // ──────────────────────────────────────────────────────────────────
  gender?: '남' | '여';
  age?: number;
  admissionDay?: number;
  /** 긴급 호출(EMERGENCY)은 텍스트 없음 — 버튼 신호만 전달 */
  requestedText?: string;
  /** 일반 이관 요청에서만 존재. 긴급 호출은 사유 없음 */
  reasonForStaff?: string;
  assignedStaff?: string;
  responseStartedAt?: string;
  notes?: string;
  fallRisk?: boolean;
  assistanceRequired?: boolean;
  painScore?: number;   // 0~10
}

export type FilterType = 'all' | 'EMERGENCY' | 'PENDING' | 'IN_PROGRESS' | 'RESOLVED';
