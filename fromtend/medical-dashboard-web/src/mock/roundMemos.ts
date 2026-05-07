import type { RoundMemo } from '../types/roundMemo';

const now = new Date();
const ago = (minutes: number) =>
  new Date(now.getTime() - minutes * 60 * 1000).toISOString();

/**
 * Mock 데이터 — API 명세 기준 필드명 사용
 *
 * API 응답 필드:
 *   patientInquiryId, missionId, patientId, patientName,
 *   bedStationId, roomCode, bedNumber,
 *   content, category (SYMPTOM_REPORT|CARE_REQUEST|QUESTION|COMPLAINT),
 *   inquiryStatus (PENDING|CHECKED|RESOLVED),
 *   createdAt, resolvedBy, resolvedAt, memoText
 *
 * ⚠️ gender, age, admissionDay, painScore, duration, question
 *    → 현재 API 명세에 없음. 백엔드 추가 협의 후 제거 또는 확정 필요.
 */
export const MOCK_ROUND_MEMOS: RoundMemo[] = [
  {
    id: '3001',
    missionId: 5101,
    patientId: 101,
    patientName: '김수현',
    bedStationId: 12,
    roomCode: '501',
    bedNumber: 'A',
    content: '오른쪽 어깨 통증',
    category: 'SYMPTOM_REPORT',
    inquiryStatus: 'PENDING',
    createdAt: ago(40),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 55,
    admissionDay: 3,
    painScore: 7,
    duration: '2일 이상',
    question: '팔을 들 때마다 통증이 심해지는데 정밀 검사가 필요한가요?',
  },
  {
    id: '3002',
    missionId: 5102,
    patientId: 109,
    patientName: '오민준',
    bedStationId: 3,
    roomCode: '203',
    bedNumber: 'B',
    content: '식후 복부 팽만감, 오른쪽 옆구리 통증',
    category: 'SYMPTOM_REPORT',
    inquiryStatus: 'PENDING',
    createdAt: ago(110),
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 49,
    admissionDay: 2,
    painScore: 5,
    duration: '3일째',
    question: '소화제 먹어도 나아지지 않는데 내시경 검사를 받아야 할까요?',
  },
  {
    id: '3003',
    missionId: 5103,
    patientId: 110,
    patientName: '한소희',
    bedStationId: 9,
    roomCode: '302',
    bedNumber: 'A',
    content: '수면 장애, 밤마다 새벽 2~3시에 깨는 증상',
    category: 'COMPLAINT',
    inquiryStatus: 'PENDING',
    createdAt: ago(200),
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 61,
    admissionDay: 8,
    duration: '입원 이후 계속',
    question: '수면제를 처방받을 수 있는지 여쭤보고 싶어요',
  },
  {
    id: '3004',
    missionId: 5104,
    patientId: 106,
    patientName: '정민호',
    bedStationId: 2,
    roomCode: '107',
    bedNumber: 'A',
    content: '왼쪽 무릎 관절 통증 — 계단 오를 때 악화',
    category: 'QUESTION',
    inquiryStatus: 'CHECKED',
    createdAt: ago(300),
    memoText: '정형외과 협진 의뢰 예정. 다음 회진 시 MRI 결과 설명.',
    // ⚠️ API 미포함 필드
    gender: '남',
    age: 58,
    admissionDay: 4,
    painScore: 6,
    duration: '6개월 이상',
    question: '무릎 수술 말고 다른 치료 방법이 있을까요?',
  },
  {
    id: '3005',
    missionId: 5105,
    patientId: 105,
    patientName: '강미래',
    bedStationId: 8,
    roomCode: '401',
    bedNumber: 'A',
    content: '두통, 구역질 증상',
    category: 'SYMPTOM_REPORT',
    inquiryStatus: 'CHECKED',
    createdAt: ago(180),
    memoText: '진통제 추가 처방 검토. 혈압 확인 필요.',
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 38,
    admissionDay: 2,
    painScore: 4,
    duration: '오늘 오전부터',
    question: '두통약을 더 먹어도 되나요?',
  },
  {
    id: '3006',
    missionId: 5106,
    patientId: 107,
    patientName: '서지연',
    bedStationId: 5,
    roomCode: '208',
    bedNumber: 'B',
    content: '발열 및 오한 증상',
    category: 'SYMPTOM_REPORT',
    inquiryStatus: 'RESOLVED',
    createdAt: ago(500),
    resolvedBy: 201,
    resolvedAt: ago(420),
    memoText: '해열제 투여 완료. 체온 정상 범위 복귀 확인.',
    // ⚠️ API 미포함 필드
    gender: '여',
    age: 62,
    admissionDay: 6,
    painScore: 3,
    duration: '어제 저녁부터',
  },
];
