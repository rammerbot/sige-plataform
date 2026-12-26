"use client";

import { useCallback, useMemo, useState } from "react";

export type PayMode = "full" | "partial" | "credit";

export type PayLine = {
  id: string;
  payment_method: string;
  currency: "USD" | "VES";
  amount: string;
  reference: string;
};

type Options = {
  totalUsd: number;
  rate: number;
};

export function usePaymentLogic({ totalUsd, rate }: Options) {
  const [payMode, setPayMode] = useState<PayMode>("full");
  const [payLines, setPayLines] = useState<PayLine[]>([
    { id: "1", payment_method: "", currency: "USD", amount: "", reference: "" },
  ]);

  const lineUsd = useCallback(
    (line: PayLine) => {
      const amt = parseFloat(line.amount) || 0;
      if (line.currency === "VES") return rate > 0 ? amt / rate : 0;
      return amt;
    },
    [rate]
  );

  const payLinesUsdTotal = useMemo(
    () => payLines.reduce((acc, line) => acc + lineUsd(line), 0),
    [payLines, lineUsd]
  );

  const paymentCeiling = useCallback(() => {
    if (payMode === "partial") return totalUsd;
    return totalUsd * 20;
  }, [payMode, totalUsd]);

  const redistribute = useCallback(
    (lines: PayLine[], changedId: string | null, ceiling: number): PayLine[] => {
      if (lines.length === 0) return lines;
      const next = lines.map((l) => ({ ...l }));
      let sumBefore = 0;
      for (let i = 0; i < next.length - 1; i++) {
        if (changedId && next[i].id === changedId) continue;
        sumBefore += lineUsd(next[i]);
      }
      const rest = Math.max(ceiling - sumBefore, 0);
      const last = next[next.length - 1];
      if (!changedId || last.id !== changedId) {
        if (last.currency === "VES" && rate > 0) {
          last.amount = String(Number((rest * rate).toFixed(2)));
        } else {
          last.amount = String(Number(rest.toFixed(2)));
        }
      }
      return next;
    },
    [lineUsd, rate]
  );

  const updateLine = useCallback(
    (id: string, patch: Partial<PayLine>) => {
      setPayLines((prev) => {
        let next = prev.map((l) => (l.id === id ? { ...l, ...patch } : l));
        next = redistribute(next, id, paymentCeiling());
        return next;
      });
    },
    [redistribute, paymentCeiling]
  );

  const addLine = useCallback(() => {
    setPayLines((prev) => {
      const next = [
        ...prev,
        { id: String(Date.now()), payment_method: "", currency: "USD" as const, amount: "", reference: "" },
      ];
      return redistribute(next, null, paymentCeiling());
    });
  }, [redistribute, paymentCeiling]);

  const removeLine = useCallback(
    (id: string) => {
      setPayLines((prev) => {
        const next = prev.filter((l) => l.id !== id);
        if (next.length === 0) return prev;
        return redistribute(next, null, paymentCeiling());
      });
    },
    [redistribute, paymentCeiling]
  );

  const resetLines = useCallback(() => {
    setPayLines([{ id: "1", payment_method: "", currency: "USD", amount: "", reference: "" }]);
  }, []);

  return {
    payMode,
    setPayMode,
    payLines,
    setPayLines,
    payLinesUsdTotal,
    lineUsd,
    updateLine,
    addLine,
    removeLine,
    resetLines,
    paymentCeiling,
  };
}
