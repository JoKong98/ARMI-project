export type ApiSuccessResponse<T> = {
  success: true;
  data: T;
};

export type ApiFailureResponse = {
  success?: false;
  status?: number;
  code?: string;
  message?: string;
  path?: string;
  timestamp?: string;
};

export type ApiResponse<T> = ApiSuccessResponse<T> | ApiFailureResponse;

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly path?: string;
  readonly raw?: unknown;

  constructor(params: {
    status: number;
    message: string;
    code?: string;
    path?: string;
    raw?: unknown;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.path = params.path;
    this.raw = params.raw;
  }
}

export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export type ApiRequestOptions = {
  method?: HttpMethod;
  body?: unknown;
  token?: string | null;
  signal?: AbortSignal;
  skipAuthRefresh?: boolean;
};
