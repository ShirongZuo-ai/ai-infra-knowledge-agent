import { ElMessage } from 'element-plus';

import { API_BASE_URL } from '@/config/app';

type RequestOptions = RequestInit & {
  silent?: boolean;
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const headers = new Headers(options.headers);

  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const message = await resolveErrorMessage(response);
    if (!options.silent) {
      ElMessage.error(message);
    }
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
}

async function resolveErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    return data.detail || `接口请求失败：${response.status}`;
  } catch {
    return `接口请求失败：${response.status}`;
  }
}
