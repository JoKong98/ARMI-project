import { ApiError, type ApiFailureResponse, type ApiRequestOptions } from './types';

const DEFAULT_API_BASE_URL = '';

const API_BASE_URL =
  import.meta.env.VITE_ARMI_API_BASE_URL ?? DEFAULT_API_BASE_URL;

const ACCESS_TOKEN_STORAGE_KEY = 'armi_staff_access_token';
const ACCESS_TOKEN_STORAGE_KEYS = [
  ACCESS_TOKEN_STORAGE_KEY,
  'staffAccessToken',
  'accessToken',
  'token',
  'armiStaffToken',
  'staff_token',
] as const;
const REFRESH_TOKEN_STORAGE_KEY = 'armi_staff_refresh_token';
const STAFF_USER_STORAGE_KEY = 'armi_staff_user';

type StoredStaffUser = {
  staffId: number;
  loginId: string;
  name: string;
  role: string;
  department?: string | null;
};

type RefreshTokenResponse = {
  accessToken: string;
  refreshToken: string;
};

function normalizeStoredToken(token: string | null): string | null {
  if (!token) {
    return null;
  }

  const trimmed = token.trim().replace(/^['"]|['"]$/g, '');

  if (!trimmed) {
    return null;
  }

  return trimmed.startsWith('Bearer ')
    ? trimmed.slice('Bearer '.length).trim()
    : trimmed;
}

function readTokenFromStorage(storage: Storage | undefined): string | null {
  if (!storage) {
    return null;
  }

  for (const key of ACCESS_TOKEN_STORAGE_KEYS) {
    const token = normalizeStoredToken(storage.getItem(key));
    if (token) {
      return token;
    }
  }

  return null;
}

export function getStoredAccessToken(): string | null {
  return (
    readTokenFromStorage(localStorage) ??
    readTokenFromStorage(sessionStorage)
  );
}

export function setStoredAccessToken(token: string): void {
  localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token);
}

export function clearStoredAccessToken(): void {
  for (const key of ACCESS_TOKEN_STORAGE_KEYS) {
    localStorage.removeItem(key);
    sessionStorage.removeItem(key);
  }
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

let refreshPromise: Promise<string> | null = null;

function dispatchUnauthorized(): void {
  clearStoredAccessToken();
  clearStoredRefreshToken();
  clearStoredStaffUser();
  window.dispatchEvent(new CustomEvent('armi-unauthorized'));
}

function isRefreshableUnauthorized(
  path: string,
  options: ApiRequestOptions,
  status: number,
): boolean {
  return (
    status === 401 &&
    !options.skipAuthRefresh &&
    options.token !== null &&
    !path.includes('/auth/login') &&
    !path.includes('/auth/refresh')
  );
}

function isValidRefreshData(value: unknown): value is RefreshTokenResponse {
  return (
    !!value &&
    typeof value === 'object' &&
    typeof (value as RefreshTokenResponse).accessToken === 'string' &&
    (value as RefreshTokenResponse).accessToken.trim().length > 0 &&
    typeof (value as RefreshTokenResponse).refreshToken === 'string' &&
    (value as RefreshTokenResponse).refreshToken.trim().length > 0
  );
}

async function refreshAccessToken(): Promise<string> {
  const refreshToken = getStoredRefreshToken();

  if (!refreshToken) {
    throw new ApiError({
      status: 401,
      message: 'Refresh token is missing.',
    });
  }

  console.info('[STAFF API] Attempting silent refresh...');

  const response = await fetch(buildUrl('/api/v1/staff/auth/refresh'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json; charset=UTF-8',
      Accept: 'application/json',
    },
    body: JSON.stringify({ refreshToken }),
  });

  const responseText = await response.text();
  const parsed = parseJsonSafely(responseText);

  if (!response.ok) {
    const failure = asFailureResponse(parsed);

    throw new ApiError({
      status: failure?.status ?? response.status,
      code: failure?.code,
      path: failure?.path,
      message:
        failure?.message ?? (response.statusText || 'Token refresh failed.'),
      raw: parsed,
    });
  }

  const data = extractData<unknown>(parsed);

  if (!isValidRefreshData(data)) {
    throw new ApiError({
      status: 401,
      message: 'Token refresh response is invalid.',
      raw: parsed,
    });
  }

  const newAccessToken = data.accessToken.trim();
  setStoredAccessToken(newAccessToken);
  setStoredRefreshToken(data.refreshToken.trim());

  console.info('[STAFF API] Token refreshed successfully.');
  return newAccessToken;
}

function getRefreshPromise(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = refreshAccessToken().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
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

  if (path.startsWith('/api/v1/staff')) {
    console.log(`[STAFF API] ${path} auth=${Boolean(resolvedToken)}`);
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

    if (isRefreshableUnauthorized(path, options, response.status)) {
      try {
        const newAccessToken = await getRefreshPromise();

        return apiRequest<T>(path, {
          ...options,
          token: newAccessToken,
          skipAuthRefresh: true,
        });
      } catch (refreshError) {
        console.warn('[STAFF API] Silent refresh failed.', refreshError);
        dispatchUnauthorized();
      }
    }

    if (
      response.status === 401 &&
      options.skipAuthRefresh &&
      !path.includes('/auth/login') &&
      !path.includes('/auth/refresh')
    ) {
      dispatchUnauthorized();
    }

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
