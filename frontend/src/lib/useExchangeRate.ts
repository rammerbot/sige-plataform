"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchBcvRate } from "./api";

export function useExchangeRate() {
  const [rate, setRate] = useState(0);
  const [mode, setMode] = useState<"bcv" | "manual">("bcv");
  const [loading, setLoading] = useState(false);
  const [meta, setMeta] = useState("");

  const loadBcv = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchBcvRate();
      if (data.rate) {
        setRate(parseFloat(data.rate));
        setMeta(data.live ? "BCV en vivo" : data.source || "BCV");
      } else {
        setMeta(data.warning || "Sin tasa BCV");
      }
    } catch {
      setMeta("Error al obtener tasa BCV");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (mode === "bcv") loadBcv();
  }, [mode, loadBcv]);

  const toBs = (usd: number) => (rate > 0 ? usd * rate : 0);
  const toUsd = (bs: number) => (rate > 0 ? bs / rate : 0);

  return { rate, setRate, mode, setMode, loading, meta, loadBcv, toBs, toUsd };
}
