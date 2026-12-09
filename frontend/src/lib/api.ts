function getCookie(name: string): string {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) {
    return decodeURIComponent(parts.pop()?.split(';').shift() ?? '');
  }
  return '';
}

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function extrairMensagemErro(data: unknown, fallback: string): string {
  if (!data || typeof data !== 'object') return fallback;
  const obj = data as Record<string, unknown>;
  if (typeof obj.erro === 'string' && obj.erro.trim()) return obj.erro;
  if (typeof obj.detail === 'string' && obj.detail.trim()) return obj.detail;

  const partes: string[] = [];
  for (const [campo, val] of Object.entries(obj)) {
    if (Array.isArray(val)) {
      partes.push(`${campo}: ${val.map(String).join(', ')}`);
    } else if (typeof val === 'string') {
      partes.push(`${campo}: ${val}`);
    }
  }
  return partes.length > 0 ? partes.join(' | ') : fallback;
}

export async function apiRequest<T>(
  url: string,
  options: {
    method?: string;
    body?: unknown;
    isFormData?: boolean;
    signal?: AbortSignal;
  } = {}
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers: Record<string, string> = {};

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('csrftoken');
    if (csrf) {
      headers['X-CSRFToken'] = csrf;
    }
  }

  let body: BodyInit | undefined;
  if (options.isFormData && options.body instanceof FormData) {
    body = options.body;
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }

  const resp = await fetch(url, {
    method,
    headers,
    body,
    signal: options.signal,
    credentials: 'include',
  });

  if (resp.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  const contentType = resp.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      data = await resp.json();
    } catch {
      data = null;
    }
  }

  if (!resp.ok) {
    const msg = extrairMensagemErro(data, `Erro HTTP ${resp.status}`);
    throw new ApiError(msg, resp.status, data);
  }

  return data as T;
}
