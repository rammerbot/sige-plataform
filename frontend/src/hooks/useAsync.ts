"use client";

import { useCallback, useEffect, useState } from "react";
import { getErrorMessage } from "@/lib/errors";

export function useAsyncList<T>(
  loader: () => Promise<T[]>,
  deps: unknown[] = [],
  enabled = true
) {
  const [data, setData] = useState<T[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => {
    if (!enabled) {
      setData([]);
      setError(null);
      return;
    }
    setLoading(true);
    setError(null);
    loader()
      .then((rows) => setData(Array.isArray(rows) ? rows : []))
      .catch((e) => {
        setData([]);
        setError(getErrorMessage(e));
      })
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps.concat([enabled]));

  useEffect(() => {
    reload();
  }, [reload]);

  return { data, loading, error, reload, setData };
}
