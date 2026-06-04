/**
 * API 명세 기준 상태 enum
 * PENDING  → 미확인
 * CHECKED  → 확인됨
 * RESOLVED → 처리 완료
 */
export type InquiryStatus = 'PENDING' | 'CHECKED' | 'RESOLVED';

/**
 * API 명세 기준 카테고리 enum
 */
export type InquiryCategory =
  | 'SYMPTOM_REPORT'   // 증상 보고
  | 'CARE_REQUEST'     // 케어 요청
  | 'QUESTION'         // 질문
  | 'COMPLAINT';       // 불편사항

export interface RoundMemo {
  /** patientInquiryId — 서버는 Long, 프론트는 string으로 처리 */
  id: string;
  missionId?: number;
  patientId?: number;
  patientName: string;
  bedStationId?: number;
  /** 병실 코드 (ex: "501") */
  roomCode: string;
  /** 침상 번호 (ex: "A") */
  bedNumber?: string;
  /** 의료진 화면 표시용 요약 */
  content: string;
  category?: InquiryCategory;
  inquiryStatus: InquiryStatus;
  createdAt: string;      // ISO 8601
  resolvedBy?: number;    // 처리한 의료진 ID
  resolvedAt?: string;    // 처리 완료 시각
  /** 의료진 내부 메모 (환자 태블릿에는 미노출) */
  memoText?: string;

  // ──────────────────────────────────────────────────────────────────
  // ⚠️ 이하 필드는 현재 API 명세에 없음 — 백엔드 추가 협의 필요
  // ──────────────────────────────────────────────────────────────────
  gender?: '남' | '여';
  age?: number;
  admissionDay?: number;
  painScore?: number;     // 0~10
  duration?: string;      // 예: '2일 이상', '3시간'
  question?: string;      // 환자가 AI에게 한 추가 질문
}
