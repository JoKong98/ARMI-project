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

let isRefreshing = false;
let refreshSubscribers: ((token: string) => void)[] = [];

function onTokenRefreshed(token: string) {
  refreshSubscribers.forEach((callback) => callback(token));
  refreshSubscribers = [];
}

function addRefreshSubscriber(callback: (token: string) => void) {
  refreshSubscribers.push(callback);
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

    // 401 Unauthorized 처리 (Silent Refresh 시도)
    if (
      response.status === 401 &&
      !path.includes('/auth/login') &&
      !path.includes('/auth/refresh')
    ) {
      const refreshToken = getStoredRefreshToken();

      if (refreshToken) {
        if (!isRefreshing) {
          isRefreshing = true;
          try {
            console.info('[STAFF API] Attempting silent refresh...');
            // fetch를 직접 사용하여 재귀 호출 방지
            const refreshResponse = await fetch(buildUrl('/api/v1/staff/auth/refresh'), {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json; charset=UTF-8',
                Accept: 'application/json',
              },
              body: JSON.stringify({ refreshToken }),
            });

            if (refreshResponse.ok) {
              const refreshData = (await refreshResponse.json()) as {
                success: boolean;
                data: { accessToken: string; refreshToken?: string };
              };
              const newToken = refreshData.data.accessToken;
              const newRefreshToken = refreshData.data.refreshToken;

              console.info('[STAFF API] Token refreshed successfully.');
              setStoredAccessToken(newToken);
              if (newRefreshToken) {
                setStoredRefreshToken(newRefreshToken);
              }

              isRefreshing = false;
              onTokenRefreshed(newToken);

              // 새로운 토큰으로 원래 요청 재시도
              return apiRequest<T>(path, { ...options, token: newToken });
            } else {
              console.warn('[STAFF API] Silent refresh failed.');
              isRefreshing = false;
              // 리프레시 실패 시 로그아웃을 위해 이벤트를 알리거나 에러를 던짐
              window.dispatchEvent(new CustomEvent('armi-unauthorized'));
            }
          } catch (refreshError) {
            console.error('[STAFF API] Error during silent refresh:', refreshError);
            isRefreshing = false;
            window.dispatchEvent(new CustomEvent('armi-unauthorized'));
          }
        } else {
          // 이미 리프레시 중인 경우 대기열에 추가
          return new Promise<T>((resolve, reject) => {
            addRefreshSubscriber((newToken) => {
              apiRequest<T>(path, { ...options, token: newToken })
                .then(resolve)
                .catch(reject);
            });
          });
        }
      } else {
        // 리프레시 토큰이 없는 경우 강제 로그아웃 알림
        window.dispatchEvent(new CustomEvent('armi-unauthorized'));
      }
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
