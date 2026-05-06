import type { RequestItem } from '../types/request';

const now = new Date();
const ago = (minutes: number) =>
  new Date(now.getTime() - minutes * 60 * 1000).toISOString();

/**
 * Mock 데이터 — API 명세 기준 필드명 사용
 *
 * API 응답 필드:
 *   nurseCallId, missionId, patientId, patientName,
 *   bedStationId, roomCode, bedNumber,
 *   priority (EMERGENCY|NORMAL),
 *   nurseCallStatus (PENDING|IN_PROGRESS|RESOLVED|CANCELED),
 *   createdAt, resolvedAt
 *
 * ⚠️ gender, age, admissionDay, requestedText, reasonForStaff,
 *    assignedStaff, fallRisk, assistanceRequired, painScore, notes
 *    → 현재 API 명세에 없음. 백엔드 추가 협의 후 제거 또는 확정 필요.
 */
export const MOCK_REQUESTS: RequestItem[] = [
  // ─── 긴급 호출 (버튼 신호만, 사유 없음) ───────────────────────────
  {
    id: '9001',
    missionId: 5001,
    patientId: 101,
    patientName: '김수현',
    bedStationId: 12,
    roomCode: '501',
    bedNumber: 'A',
    priority: 'EMERGENCY',
    status: 'PENDING',
    createdAt: ago(2),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 55,
    admissionDay: 3,
    fallRisk: true,
    assistanceRequired: true,
  },
  {
    id: '9002',
    missionId: 5002,
    patientId: 102,
    patientName: '박지민',
    bedStationId: 14,
    roomCode: '503',
    bedNumber: 'B',
    priority: 'EMERGENCY',
    status: 'PENDING',
    createdAt: ago(5),
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 72,
    admissionDay: 7,
  },
  {
    id: '9005',
    robotId: 'ROB-001',
    missionId: 5005,
    missionStatus: 'IN_PROGRESS',
    patientId: 105,
    patientName: '강미래',
    bedStationId: 8,
    roomCode: '401',
    bedNumber: 'A',
    priority: 'EMERGENCY',
    status: 'IN_PROGRESS',
    createdAt: ago(4),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 38,
    admissionDay: 2,
    assignedStaff: '김지훈 간호사',
    responseStartedAt: ago(2),
  },

  // ─── 일반 이관 (AI 대화 중 로봇이 못 처리해서 넘긴 것) ────────────
  {
    id: '9003',
    missionId: 5003,
    missionStatus: 'IN_PROGRESS',
    patientId: 103,
    patientName: '이은정',
    bedStationId: 4,
    roomCode: '202',
    bedNumber: 'A',
    priority: 'NORMAL',
    status: 'IN_PROGRESS',
    createdAt: ago(12),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 45,
    admissionDay: 1,
    requestedText: '숨이 좀 답답하고 가슴이 조여드는 느낌이에요',
    reasonForStaff: '호흡 증상 — 의료진 확인 필요',
    assignedStaff: '박민정 간호사',
    responseStartedAt: ago(8),
  },
  {
    id: '9004',
    missionId: 5004,
    missionStatus: 'RECEIVED',
    patientId: 104,
    patientName: '최현우',
    bedStationId: 6,
    roomCode: '305',
    bedNumber: 'A',
    priority: 'NORMAL',
    status: 'PENDING',
    createdAt: ago(9),
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 68,
    admissionDay: 5,
    requestedText: '혈압이 이상한 것 같아요, 머리가 너무 아파요',
    reasonForStaff: '혈압 이상 징후 — 측정 및 확인 필요',
    notes: '고혈압 기저질환 보유',
  },
  {
    id: '9006',
    missionId: 5006,
    patientId: 106,
    patientName: '정민호',
    bedStationId: 2,
    roomCode: '107',
    bedNumber: 'A',
    priority: 'NORMAL',
    status: 'PENDING',
    createdAt: ago(18),
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 58,
    admissionDay: 4,
    requestedText: '약 먹는 시간이 정확히 언제인가요?',
    reasonForStaff: '투약 일정 문의 — 직접 안내 필요',
  },
  {
    id: '9007',
    missionId: 5007,
    patientId: 107,
    patientName: '서지연',
    bedStationId: 5,
    roomCode: '208',
    bedNumber: 'B',
    priority: 'NORMAL',
    status: 'RESOLVED',
    createdAt: ago(95),
    resolvedAt: ago(75),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 62,
    admissionDay: 6,
    requestedText: '몸이 너무 뜨거운 것 같아요, 열이 나는 것 같아요',
    reasonForStaff: '발열 증상 — 체온 확인 및 처치',
    assignedStaff: '박민정 간호사',
    responseStartedAt: ago(90),
    notes: '해열제 투여 후 37.2도로 안정',
  },
  {
    id: '9008',
    missionId: 5008,
    patientId: 108,
    patientName: '윤재원',
    bedStationId: 7,
    roomCode: '312',
    bedNumber: 'A',
    priority: 'NORMAL',
    status: 'RESOLVED',
    createdAt: ago(145),
    resolvedAt: ago(120),
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 50,
    admissionDay: 9,
    requestedText: '상처 부위에서 이상한 게 나오는 것 같아요',
    reasonForStaff: '상처 분비물 확인 필요 — 감염 가능성',
    assignedStaff: '이수빈 간호사',
    responseStartedAt: ago(140),
    notes: '소독 및 드레싱 교체 완료',
  },
];
