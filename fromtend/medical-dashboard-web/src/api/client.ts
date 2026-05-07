import { ApiError, type ApiFailureResponse, type ApiRequestOptions } from './types';

const DEFAULT_API_BASE_URL = 'https://k14a208.p.ssafy.io';

const API_BASE_URL =
  import.meta.env.VITE_ARMI_API_BASE_URL ?? DEFAULT_API_BASE_URL;

const ACCESS_TOKEN_STORAGE_KEY = 'armi_staff_access_token';
const REFRESH_TOKEN_STORAGE_KEY = 'armi_staff_refresh_token';
const STAFF_USER_STORAGE_KEY = 'armi_staff_user';

type StoredStaffUser = {
  staffId: number;
  loginId: string;
  name: string;
  role: string;
  department?: string | null;
};

export function getStoredAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY);
}

export function setStoredAccessToken(token: string): void {
  localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token);
}

export function clearStoredAccessToken(): void {
  localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY);
}

export function getStoredRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
}

export function setStoredRefreshToken(token: string): void {
  localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, token);
}

export function clearStoredRefreshToken(): void {
  localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
}

export function getStoredStaffUser(): StoredStaffUser | null {
  const raw = localStorage.getItem(STAFF_USER_STORAGE_KEY);

  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw) as StoredStaffUser;

    if (
      typeof parsed.staffId !== 'number' ||
      typeof parsed.loginId !== 'string' ||
      typeof parsed.name !== 'string' ||
      typeof parsed.role !== 'string'
    ) {
      return null;
    }

    return parsed;
  } catch {
    return null;
  }
}

export function setStoredStaffUser(staff: StoredStaffUser): void {
  localStorage.setItem(STAFF_USER_STORAGE_KEY, JSON.stringify(staff));
}

export function clearStoredStaffUser(): void {
  localStorage.removeItem(STAFF_USER_STORAGE_KEY);
}

function buildUrl(path: string): string {
  const normalizedBase = API_BASE_URL.replace(/\/+$/, '');
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${normalizedBase}${normalizedPath}`;
}

function parseJsonSafely(text: string): unknown {
  if (!text.trim()) {
    return undefined;
  }

  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function asFailureResponse(value: unknown): ApiFailureResponse | null {
  if (!value || typeof value !== 'object') {
    return null;
  }

  const candidate = value as Record<string, unknown>;
  const hasKnownFailureField =
    'status' in candidate ||
    'code' in candidate ||
    'message' in candidate ||
    candidate.success === false;

  if (!hasKnownFailureField) {
    return null;
  }

  return {
    success: candidate.success === false ? false : undefined,
    status: typeof candidate.status === 'number' ? candidate.status : undefined,
    code: typeof candidate.code === 'string' ? candidate.code : undefined,
    message:
      typeof candidate.message === 'string' ? candidate.message : undefined,
    path: typeof candidate.path === 'string' ? candidate.path : undefined,
    timestamp:
      typeof candidate.timestamp === 'string' ? candidate.timestamp : undefined,
  };
}

function extractData<T>(parsed: unknown): T {
  if (
    parsed &&
    typeof parsed === 'object' &&
    'success' in parsed &&
    (parsed as { success?: unknown }).success === true &&
    'data' in parsed
  ) {
    return (parsed as { data: T }).data;
  }

  return parsed as T;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { method = 'GET', body, token, signal } = options;
  const resolvedToken = token === undefined ? getStoredAccessToken() : token;

  const headers: HeadersInit = {
    Accept: 'application/json',
  };

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json; charset=UTF-8';
  }

  if (resolvedToken) {
    headers.Authorization = `Bearer ${resolvedToken}`;
  }

  const response = await fetch(buildUrl(path), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });

  const responseText = await response.text();
  const parsed = parseJsonSafely(responseText);

  if (!response.ok) {
    const failure = asFailureResponse(parsed);

    throw new ApiError({
      status: failure?.status ?? response.status,
      code: failure?.code,
      path: failure?.path,
      message: failure?.message ?? (response.statusText || 'Request failed.'),
      raw: parsed,
    });
  }

  if (response.status === 204 || responseText.trim() === '') {
    return undefined as T;
  }

  const failure = asFailureResponse(parsed);
  if (failure) {
    throw new ApiError({
      status: failure.status ?? response.status,
      code: failure.code,
      path: failure.path,
      message: failure.message ?? (response.statusText || 'Request failed.'),
      raw: parsed,
    });
  }

  return extractData<T>(parsed);
}

export const apiClient = {
  get<T>(
    path: string,
    options?: Omit<ApiRequestOptions, 'method' | 'body'>,
  ) {
    return apiRequest<T>(path, { ...options, method: 'GET' });
  },

  post<T>(
    path: string,
    body?: unknown,
    options?: Omit<ApiRequestOptions, 'method' | 'body'>,
  ) {
    return apiRequest<T>(path, { ...options, method: 'POST', body });
  },

  patch<T>(
    path: string,
    body?: unknown,
    options?: Omit<ApiRequestOptions, 'method' | 'body'>,
  ) {
    return apiRequest<T>(path, { ...options, method: 'PATCH', body });
  },

  delete<T>(
    path: string,
    options?: Omit<ApiRequestOptions, 'method' | 'body'>,
  ) {
    return apiRequest<T>(path, { ...options, method: 'DELETE' });
  },
};
