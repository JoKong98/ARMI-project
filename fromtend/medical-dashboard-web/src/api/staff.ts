import { apiClient } from './client';
import type { RequestItem, RequestStatus, Priority } from '../types/request';
import type { RoundMemo, InquiryStatus } from '../types/roundMemo';

export type StaffNurseCallDto = {
  nurseCallId?: number;
  robotId?: string;
  nurseCallStatus?: string;
  missionStatus?: string;
  priority?: string;
  patientId?: number;
  patientName?: string;
  roomCode?: string;
  bedNumber?: string;
  requestText?: string;
  createdAt?: string;
  updatedAt?: string;
  missionId?: number;
  requestId?: number;
  sessionId?: number;
  cancelEnabled?: boolean;
};

export interface StaffLoginRequest {
  loginId: string;
  password: string;
}

export interface StaffInfo {
  staffId: number;
  loginId: string;
  name: string;
  role: 'NURSE' | 'ADMIN' | string;
  department?: string | null;
}

export interface StaffLoginResponse {
  accessToken: string;
  refreshToken?: string | null;
  tokenType?: string | null;
  expiresIn?: number | null;
  staff?: StaffInfo | null;
}

export type NurseCallStatus =
  | 'PENDING'
  | 'IN_PROGRESS'
  | 'RESOLVED'
  | 'CANCELED';

export type CancelMissionRequest = {
  cancelReason: string;
};

export type CancelMissionResponse = {
  missionId: number;
  requestId?: number | null;
  sessionId?: number | null;
  tabletId?: string | null;
  previousStatus?: string | null;
  missionStatus: string;
  canceledAt?: string | null;
};

type StaffNurseCallListResponse =
  | StaffNurseCallDto[]
  | {
      content?: StaffNurseCallDto[];
    };

export type StaffInquiryDto = {
  patientInquiryId?: number;
  inquiryId?: number;
  inquiryStatus?: string;
  patientId?: number;
  patientName?: string;
  roomCode?: string;
  bedNumber?: string;
  content?: string;
  requestText?: string;
  memoText?: string;
  staffMemo?: string;
  createdAt?: string;
  updatedAt?: string;
  checkedAt?: string;
  missionId?: number;
  bedStationId?: number;
  category?: string;
  resolvedBy?: number;
  resolvedAt?: string;
};

export type StaffInquiryStatus = 'CHECKED';

type StaffInquiryListResponse =
  | StaffInquiryDto[]
  | {
      content?: StaffInquiryDto[];
    };

function mapNurseCallStatus(status?: string): RequestStatus {
  switch ((status ?? '').toUpperCase()) {
    case 'IN_PROGRESS':
      return 'IN_PROGRESS';
    case 'RESOLVED':
      return 'RESOLVED';
    case 'CANCELED':
      return 'CANCELED';
    case 'PENDING':
    default:
      return 'PENDING';
  }
}

function mapPriority(priority?: string): Priority {
  switch ((priority ?? '').toUpperCase()) {
    case 'EMERGENCY':
      return 'EMERGENCY';
    case 'NORMAL':
    default:
      return 'NORMAL';
  }
}

function mapInquiryStatus(status?: string): InquiryStatus {
  switch ((status ?? '').toUpperCase()) {
    case 'CHECKED':
      return 'CHECKED';
    case 'RESOLVED':
      return 'RESOLVED';
    case 'PENDING':
    default:
      return 'PENDING';
  }
}

export function mapStaffNurseCallToRequest(
  dto: StaffNurseCallDto,
): RequestItem {
  const createdAt = dto.createdAt ?? new Date().toISOString();

  return {
    id: String(dto.nurseCallId ?? crypto.randomUUID()),
    robotId: dto.robotId,
    missionId: dto.missionId ?? null,
    missionStatus: dto.missionStatus ?? null,
    patientId: dto.patientId,
    patientName: dto.patientName ?? '환자 정보 없음',
    roomCode: dto.roomCode ?? '-',
    bedNumber: dto.bedNumber ?? '-',
    priority: mapPriority(dto.priority),
    status: mapNurseCallStatus(dto.nurseCallStatus),
    createdAt,
    requestedText: dto.requestText ?? '요청 내용 없음',
  };
}

export function mapStaffInquiryToRoundMemo(dto: StaffInquiryDto): RoundMemo {
  const fallbackId =
    dto.patientInquiryId ??
    dto.inquiryId ??
    Date.now();

  return {
    id: String(fallbackId),
    missionId: dto.missionId,
    patientId: dto.patientId,
    patientName: dto.patientName ?? '환자 정보 없음',
    bedStationId: dto.bedStationId,
    roomCode: dto.roomCode ?? '-',
    bedNumber: dto.bedNumber ?? '-',
    content: dto.content ?? dto.requestText ?? '문의 내용 없음',
    category: dto.category as RoundMemo['category'] | undefined,
    inquiryStatus: mapInquiryStatus(dto.inquiryStatus),
    createdAt: dto.createdAt ?? new Date().toISOString(),
    resolvedBy: dto.resolvedBy,
    resolvedAt: dto.resolvedAt ?? dto.checkedAt,
    memoText: dto.memoText ?? dto.staffMemo ?? '',
  };
}

export async function getStaffNurseCalls(params?: {
  status?: string;
  signal?: AbortSignal;
}): Promise<StaffNurseCallDto[]> {
  const query = new URLSearchParams();

  if (params?.status) {
    query.set('status', params.status);
  }

  const path = query.size
    ? `/api/v1/staff/nurse-calls?${query.toString()}`
    : '/api/v1/staff/nurse-calls';

  const data = await apiClient.get<StaffNurseCallListResponse>(path, {
    signal: params?.signal,
  });

  if (Array.isArray(data)) {
    return data;
  }

  if (data && typeof data === 'object' && Array.isArray(data.content)) {
    return data.content;
  }

  return [];
}

export async function loginStaff(
  request: StaffLoginRequest,
): Promise<StaffLoginResponse> {
  const data = await apiClient.post<
    StaffLoginResponse & {
      token?: string;
      staffInfo?: StaffInfo | null;
      user?: StaffInfo | null;
    }
  >('/api/v1/staff/auth/login', request, {
    token: null,
  });

  return {
    accessToken: data.accessToken ?? data.token ?? '',
    refreshToken: data.refreshToken ?? null,
    tokenType: data.tokenType ?? null,
    expiresIn: data.expiresIn ?? null,
    staff: data.staff ?? data.staffInfo ?? data.user ?? null,
  };
}

export async function getStaffInquiries(params?: {
  status?: string;
  signal?: AbortSignal;
}): Promise<StaffInquiryDto[]> {
  const query = new URLSearchParams();

  if (params?.status) {
    query.set('status', params.status);
  }

  const path = query.size
    ? `/api/v1/staff/inquiries?${query.toString()}`
    : '/api/v1/staff/inquiries';

  const data = await apiClient.get<StaffInquiryListResponse>(path, {
    signal: params?.signal,
  });

  if (Array.isArray(data)) {
    return data;
  }

  if (data && typeof data === 'object' && Array.isArray(data.content)) {
    return data.content;
  }

  return [];
}

export async function updateStaffNurseCallStatus(
  nurseCallId: number,
  nurseCallStatus: NurseCallStatus,
): Promise<StaffNurseCallDto | null> {
  return apiClient.patch<StaffNurseCallDto | null>(
    `/api/v1/staff/nurse-calls/${nurseCallId}/status`,
    { nurseCallStatus },
  );
}

export async function updateStaffInquiryStatus(
  patientInquiryId: number,
  inquiryStatus: StaffInquiryStatus,
): Promise<StaffInquiryDto | null> {
  return apiClient.patch<StaffInquiryDto | null>(
    `/api/v1/staff/inquiries/${patientInquiryId}/status`,
    { inquiryStatus },
  );
}

export async function cancelMission(
  missionId: number,
  cancelReason = '의료진이 요청을 취소함',
): Promise<CancelMissionResponse | null> {
  return apiClient.post<CancelMissionResponse | null>(
    `/api/v1/missions/${missionId}/cancel`,
    {
      cancelReason,
    } satisfies CancelMissionRequest,
  );
}

export async function emergencyStopRobot(robotId: string): Promise<void> {
  await apiClient.post<void>(
    `/api/v1/robots/${encodeURIComponent(robotId)}/emergency-stop`,
    {},
  );
}
