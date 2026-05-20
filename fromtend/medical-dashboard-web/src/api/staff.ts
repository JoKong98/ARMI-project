import { apiClient } from './client';
import type { RequestItem, RequestStatus, Priority } from '../types/request';
import type { RoundMemo, InquiryStatus } from '../types/roundMemo';
import type { PatientItem } from '../types/patient';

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

export type NurseCallPriority = 'NORMAL' | 'HIGH' | 'EMERGENCY';

export interface NurseCallSummary {
  all: number;
  pending: number;
  inProgress: number;
  resolved: number;
}

export interface StaffNurseCallListResult {
  items: StaffNurseCallDto[];
  summary: NurseCallSummary;
}

type StaffNurseCallListResponse =
  | StaffNurseCallDto[]
  | {
      content?: StaffNurseCallDto[];
      items?: StaffNurseCallDto[];
      nurseCalls?: StaffNurseCallDto[];
      summary?: Partial<NurseCallSummary>;
      data?: {
        content?: StaffNurseCallDto[];
        items?: StaffNurseCallDto[];
        nurseCalls?: StaffNurseCallDto[];
        summary?: Partial<NurseCallSummary>;
      };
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

export type StaffInquiryStatus = 'CHECKED' | 'RESOLVED';

type StaffInquiryListResponse =
  | StaffInquiryDto[]
  | {
      content?: StaffInquiryDto[];
      items?: StaffInquiryDto[];
      data?: {
        content?: StaffInquiryDto[];
        items?: StaffInquiryDto[];
      };
    };

type StaffPatientListResponse =
  | PatientItem[]
  | {
      content?: PatientItem[];
      patients?: PatientItem[];
      items?: PatientItem[];
      data?:
        | PatientItem[]
        | {
            content?: PatientItem[];
            patients?: PatientItem[];
            items?: PatientItem[];
          };
    };

function buildEmptySummary(): NurseCallSummary {
  return {
    all: 0,
    pending: 0,
    inProgress: 0,
    resolved: 0,
  };
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object'
    ? (value as Record<string, unknown>)
    : null;
}

function readString(value: unknown): string | undefined {
  return typeof value === 'string' && value.trim() ? value : undefined;
}

function readNumber(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isFinite(value)
    ? value
    : undefined;
}

function pickFirstString(...values: unknown[]): string | undefined {
  for (const value of values) {
    const next = readString(value);
    if (next) {
      return next;
    }
  }

  return undefined;
}

function pickFirstNumber(...values: unknown[]): number | undefined {
  for (const value of values) {
    const next = readNumber(value);
    if (next !== undefined) {
      return next;
    }
  }

  return undefined;
}

function extractPatientFields(dto: StaffNurseCallDto | StaffInquiryDto) {
  const raw = dto as Record<string, unknown>;
  const patient = asRecord(raw.patient);
  const room = asRecord(raw.room);
  const bed = asRecord(raw.bed);
  const bedStation = asRecord(raw.bedStation);

  return {
    patientId: pickFirstNumber(dto.patientId, patient?.patientId, patient?.id),
    patientName: pickFirstString(
      dto.patientName,
      raw.name,
      patient?.patientName,
      patient?.name,
    ),
    roomCode: pickFirstString(
      dto.roomCode,
      raw.roomNumber,
      room?.roomCode,
      room?.code,
      room?.roomNumber,
      patient?.roomCode,
      bedStation?.roomCode,
    ),
    bedNumber: pickFirstString(
      dto.bedNumber,
      raw.bedNo,
      bed?.bedNumber,
      bed?.number,
      patient?.bedNumber,
      bedStation?.bedNumber,
    ),
    bedStationId: pickFirstNumber(
      'bedStationId' in dto ? dto.bedStationId : undefined,
      bedStation?.bedStationId,
      bedStation?.id,
    ),
  };
}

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
    case 'HIGH':
      return 'HIGH';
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

function mapSummaryFromItems(items: StaffNurseCallDto[]): NurseCallSummary {
  return items.reduce<NurseCallSummary>((summary, item) => {
    summary.all += 1;
    const status = (item.nurseCallStatus ?? '').toUpperCase();

    if (status === 'PENDING') {
      summary.pending += 1;
    } else if (status === 'IN_PROGRESS') {
      summary.inProgress += 1;
    } else if (status === 'RESOLVED') {
      summary.resolved += 1;
    }

    return summary;
  }, buildEmptySummary());
}

function normalizeNurseCallListResponse(
  raw: StaffNurseCallListResponse,
): StaffNurseCallListResult {
  if (Array.isArray(raw)) {
    return {
      items: raw,
      summary: mapSummaryFromItems(raw),
    };
  }

  const payload = raw?.data ?? raw;
  const items = Array.isArray(payload?.items)
    ? payload.items
    : Array.isArray(payload?.content)
      ? payload.content
      : Array.isArray(payload?.nurseCalls)
        ? payload.nurseCalls
        : [];

  return {
    items,
    summary: {
      all: payload?.summary?.all ?? items.length,
      pending: payload?.summary?.pending ?? 0,
      inProgress: payload?.summary?.inProgress ?? 0,
      resolved: payload?.summary?.resolved ?? 0,
    },
  };
}

export function mapStaffNurseCallToRequest(
  dto: StaffNurseCallDto,
): RequestItem {
  const createdAt = dto.createdAt ?? new Date().toISOString();
  const patient = extractPatientFields(dto);
  return {
    id: String(dto.nurseCallId ?? crypto.randomUUID()),
    robotId: dto.robotId,
    missionId: dto.missionId ?? null,
    missionStatus: dto.missionStatus ?? null,
    patientId: patient.patientId,
    patientName: patient.patientName ?? 'Unknown patient',
    roomCode: patient.roomCode ?? '-',
    bedNumber: patient.bedNumber ?? '-',
    priority: mapPriority(dto.priority),
    status: mapNurseCallStatus(dto.nurseCallStatus),
    createdAt,
    requestedText: dto.requestText ?? 'No request text',
  };
}
export function mapStaffInquiryToRoundMemo(dto: StaffInquiryDto): RoundMemo {
  const fallbackId =
    dto.patientInquiryId ??
    dto.inquiryId ??
    Date.now();
  const patient = extractPatientFields(dto);
  return {
    id: String(fallbackId),
    missionId: dto.missionId,
    patientId: patient.patientId,
    patientName: patient.patientName ?? 'Unknown patient',
    bedStationId: patient.bedStationId,
    roomCode: patient.roomCode ?? '-',
    bedNumber: patient.bedNumber ?? '-',
    content: dto.content ?? dto.requestText ?? 'No inquiry content',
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
  priority?: NurseCallPriority;
  patientId?: number;
  signal?: AbortSignal;
}): Promise<StaffNurseCallListResult> {
  const query = new URLSearchParams();

  if (params?.status) {
    query.set('status', params.status);
  }

  if (params?.priority) {
    query.set('priority', params.priority);
  }

  if (params?.patientId != null) {
    query.set('patientId', String(params.patientId));
  }

  const path = query.size
    ? `/api/v1/staff/nurse-calls?${query.toString()}`
    : '/api/v1/staff/nurse-calls';

  const raw = await apiClient.get<StaffNurseCallListResponse>(path, {
    signal: params?.signal,
  });

  return normalizeNurseCallListResponse(raw);
}

export async function getAdmittedPatients(
  name?: string,
  options?: {
    signal?: AbortSignal;
  },
): Promise<PatientItem[]> {
  const query = new URLSearchParams();

  if (name && name.trim()) {
    query.set('name', name.trim());
  }

  const path = query.size
    ? `/api/v1/staff/patients?${query.toString()}`
    : '/api/v1/staff/patients';

  const data = await apiClient.get<StaffPatientListResponse>(path, {
    signal: options?.signal,
  });
  const payload =
    data && typeof data === 'object' && !Array.isArray(data)
      ? (data.data ?? data)
      : data;

  const items = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.items)
      ? payload.items
      : Array.isArray(payload.content)
        ? payload.content
        : Array.isArray(payload.patients)
          ? payload.patients
          : [];

  return items.filter((item) => item.patientStatus === 'ADMITTED');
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

  if (data && typeof data === 'object') {
    const payload = data.data ?? data;

    if (Array.isArray(payload.content)) {
      return payload.content;
    }

    if (Array.isArray(payload.items)) {
      return payload.items;
    }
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

export async function updateStaffInquiryMemo(
  patientInquiryId: number,
  memoText: string,
): Promise<StaffInquiryDto | null> {
  return apiClient.patch<StaffInquiryDto | null>(
    `/api/v1/staff/inquiries/${patientInquiryId}/memo`,
    { memoText },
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
