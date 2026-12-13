import { useCallback, useEffect, useState } from "react";

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { cache: "no-store", ...init });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(body.error ?? `Request failed (${res.status})`);
  return body as T;
}

export const api = {
  get: <T,>(path: string) => request<T>(path),
  send: <T,>(method: "POST" | "PATCH", path: string, body: unknown) =>
    request<T>(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
};

const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** Fetch JSON on mount and whenever `path` changes; `reload` refetches after a mutation. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(path !== null);

  useEffect(() => {
    if (path === null) return;
    let live = true;
    api
      .get<T>(path)
      .then((d) => live && (setData(d), setError(null)))
      .catch((e) => live && setError(message(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [path]);

  const reload = useCallback(async () => {
    if (path === null) return;
    try {
      setData(await api.get<T>(path));
      setError(null);
    } catch (e) {
      setError(message(e));
    }
  }, [path]);

  return { data, error, loading, reload, setData };
}
