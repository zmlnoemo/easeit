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
