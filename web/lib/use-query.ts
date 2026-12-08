"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "./api";

interface Settled<T> {
  key: string;
  data: T | null;
  error: ApiError | null;
}

export interface Query<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
}

/**
 * Minimal data hook. `key` identifies the request (null = do not fetch); a new key
 * refetches, and `reload()` refetches the same key. Data from the previous key is
 * dropped, data from a reload is kept until the new answer lands (no flicker).
 */
export function useQuery<T>(key: string | null, fetcher: () => Promise<T>): Query<T> {
  const [version, setVersion] = useState(0);
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const request = key === null ? null : `${key}#${version}`;

  useEffect(() => {
    if (request === null) return;
    let cancelled = false;
    fetcher().then(
      (data) => !cancelled && setSettled({ key: request, data, error: null }),
      (error: unknown) =>
        !cancelled &&
        setSettled({
          key: request,
          data: null,
          error: error instanceof ApiError ? error : new ApiError(0, String(error)),
        }),
    );
    return () => {
      cancelled = true;
    };
    // `fetcher` is a closure over `key`; keying on the key string is the contract.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [request]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const sameKey = settled !== null && key !== null && settled.key.startsWith(`${key}#`);
  return {
    data: sameKey ? settled.data : null,
    error: sameKey ? settled.error : null,
    loading: request === null || settled?.key !== request,
    reload,
  };
}
