/**
 * API base URL helper.
 *
 * The app can be served either at the site root (local dev / standalone) or
 * under a sub-path (e.g. https://121.4.18.225/v2/ when reverse-proxied by
 * Caddy with `handle_path /v2/*`). Vite exposes the build-time base through
 * `import.meta.env.BASE_URL` (always ends with '/'), so building with
 * `EASEIT_BASE_PATH=/v2/` automatically makes every API call hit
 * `/v2/api/...`.
 */
export const API_BASE = import.meta.env.BASE_URL || '/';

export function apiUrl(path: string): string {
  const suffix = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE.replace(/\/+$/, '')}${suffix}`;
}

/**
 * Reads a fetch response as JSON without ever throwing on a non-JSON body.
 *
 * A reverse proxy that is down (or misrouted) answers with an HTML error page
 * or an empty body. Calling `res.json()` on that raises
 * "Unexpected end of JSON input" / "Unexpected token '<'" — an error the user
 * sees as a blank screen instead of a readable message.
 *
 * Returns `{ ok, status, data }` where `data` is `null` when the body is not
 * JSON, so callers can surface the HTTP status instead.
 */
export async function readJson(
  res: Response
): Promise<{ ok: boolean; status: number; data: any }> {
  const status = res.status;
  let data: any = null;
  try {
    const text = await res.text();
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  return { ok: res.ok, status, data };
}

/**
 * Human-readable message for a failed API call, covering the cases we actually
 * hit in production: proxy 502 (backend down), 504 (LLM timeout), and a JSON
 * error body from the server itself.
 */
export function apiErrorMessage(status: number, data: any, fallback: string): string {
  if (data && typeof data.error === 'string' && data.error.trim()) {
    return data.error;
  }
  if (status === 502 || status === 503) {
    return '服务暂时无法连接，请稍后重试。';
  }
  if (status === 504) {
    return '模型响应超时，请稍后重试。';
  }
  return fallback;
}

/**
 * Opaque per-device identifier.
 *
 * The server namespaces records by this id, so the history follows the
 * *browser* rather than the person — there is no account system in this
 * product, and the id carries no name, no email, nothing personal.
 *
 * It is a random 128-bit value generated once and kept in localStorage. If
 * the user clears site data a new id is minted and the old rows simply
 * become unreachable — which is the intended behaviour for a privacy-first
 * local-first product.
 */
const DEVICE_ID_KEY = 'easeit_device_id';

export function getDeviceId(): string {
  try {
    const existing = localStorage.getItem(DEVICE_ID_KEY);
    if (existing && /^[A-Za-z0-9_-]{8,64}$/.test(existing)) return existing;
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    const id = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    localStorage.setItem(DEVICE_ID_KEY, id);
    return id;
  } catch {
    // Private-mode browsers can refuse localStorage. A per-session id is
    // still better than none: it keeps this tab's uploads together.
    return 'ephemeral-' + Math.random().toString(36).slice(2, 18);
  }
}

