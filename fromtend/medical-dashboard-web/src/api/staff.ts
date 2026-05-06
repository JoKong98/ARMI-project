import { apiClient } from './client';
import type { RequestItem, RequestStatus, Priority } from '../types/request';

export type StaffNurseCallDto = {
  nurseCallId?: number;
  nurseCallStatus?: string;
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

export type NurseCallStatus =
  | 'PENDING'
  | 'IN_PROGRESS'
  | 'RESOLVED'
  | 'CANCELED';

type StaffNurseCallListResponse =
  | StaffNurseCallDto[]
  | {
      content?: StaffNurseCallDto[];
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

export function mapStaffNurseCallToRequest(
  dto: StaffNurseCallDto,
): RequestItem {
  const createdAt = dto.createdAt ?? new Date().toISOString();

  return {
    id: String(dto.nurseCallId ?? crypto.randomUUID()),
    missionId: dto.missionId,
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

export async function updateStaffNurseCallStatus(
  nurseCallId: number,
  nurseCallStatus: NurseCallStatus,
): Promise<StaffNurseCallDto | null> {
  return apiClient.patch<StaffNurseCallDto | null>(
    `/api/v1/staff/nurse-calls/${nurseCallId}/status`,
    { nurseCallStatus },
  );
}
