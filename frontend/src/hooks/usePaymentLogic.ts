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

function roundMoney(n: number, currency: "USD" | "VES") {
  // Bs suele ir a 2 decimales; USD hasta 4 por compatibilidad con el backend
  if (currency === "VES") return Math.round(n * 100) / 100;
  return Math.round(n * 10000) / 10000;
}

function formatAmt(n: number, currency: "USD" | "VES") {
  if (n <= 0) return "0";
  const r = roundMoney(n, currency);
  if (currency === "VES") return String(Number(r.toFixed(2)));
  // Evitar notación rara; quitar ceros finales innecesarios
  const s = r.toFixed(4).replace(/\.?0+$/, "");
  return s || "0";
}

export function usePaymentLogic({
  totalUsd,
  rate,
}: {
  totalUsd: number;
  rate: number;
}) {
  const [payMode, setPayMode] = useState<PayMode>("full");
  const [payLines, setPayLines] = useState<PayLine[]>([
    { id: "1", payment_method: "", currency: "USD", amount: "", reference: "" },
  ]);

  const toUsd = useCallback(
    (amount: number, currency: "USD" | "VES") => {
      if (!amount || amount <= 0) return 0;
      if (currency === "USD") return amount;
      if (rate <= 0) return 0;
      return amount / rate;
    },
    [rate]
  );

  const fromUsd = useCallback(
    (usd: number, currency: "USD" | "VES") => {
      if (usd <= 0) return 0;
      if (currency === "USD") return usd;
      if (rate <= 0) return 0;
      return usd * rate;
    },
    [rate]
  );

  const lineUsd = useCallback(
    (line: PayLine) => toUsd(parseFloat(line.amount) || 0, line.currency),
    [toUsd]
  );

  const payLinesUsdTotal = useMemo(
    () => payLines.reduce((acc, line) => acc + lineUsd(line), 0),
    [payLines, lineUsd]
  );

  const isLockedSingleFull = payMode === "full" && payLines.length === 1;

  /**
   * Contado con N≥2 líneas:
   * - La línea editada se respeta (con tope al restante disponible).
   * - Las demás se reparten el resto: por defecto TODO el resto va a la última
   *   línea distinta de la editada (o a la última si se editó una intermedia).
   */
  const redistributeFull = useCallback(
    (lines: PayLine[], editedId: string): PayLine[] => {
      const ceiling = Math.max(totalUsd, 0);
      const next = lines.map((l) => ({ ...l }));
      const editedIdx = next.findIndex((l) => l.id === editedId);
      if (editedIdx < 0) return next;

      const edited = next[editedIdx];
      const othersUsd = next.reduce((acc, l, i) => {
        if (i === editedIdx) return acc;
        return acc + toUsd(parseFloat(l.amount) || 0, l.currency);
      }, 0);

      // Tope de la línea editada = total - 0 (permitimos que otras bajen)
      // En contado: suma debe ser total; al editar A, B = total - A
      let editedUsd = toUsd(parseFloat(edited.amount) || 0, edited.currency);
      if (editedUsd > ceiling) {
        editedUsd = ceiling;
        next[editedIdx] = {
          ...edited,
          amount: formatAmt(fromUsd(editedUsd, edited.currency), edited.currency),
        };
      }

      const rest = Math.max(ceiling - editedUsd, 0);

      // Poner el resto en la "otra" línea principal:
      // si hay exactamente 2 → la que no se editó
      // si hay más → la última que no sea la editada; el resto de líneas a 0
      if (next.length === 2) {
        const otherIdx = editedIdx === 0 ? 1 : 0;
        const other = next[otherIdx];
        next[otherIdx] = {
          ...other,
          amount: formatAmt(fromUsd(rest, other.currency), other.currency),
        };
      } else {
        // N > 2: cero en no-editadas excepto la última no editada
        let targetIdx = next.length - 1;
        if (targetIdx === editedIdx) targetIdx = next.length - 2;
        for (let i = 0; i < next.length; i++) {
          if (i === editedIdx) continue;
          if (i === targetIdx) {
            next[i] = {
              ...next[i],
              amount: formatAmt(fromUsd(rest, next[i].currency), next[i].currency),
            };
          } else {
            next[i] = { ...next[i], amount: "0" };
          }
        }
      }
      return next;
    },
    [totalUsd, toUsd, fromUsd]
  );

  /**
   * Escritura libre: no reformatea el string mientras el usuario tipea.
   * Solo aplica tope + redistribuye la OTRA casilla cuando el valor es numérico válido.
   * Acepta "" y terminaciones con "." para no bloquear el primer dígito.
   */
  const setAmountCapped = useCallback(
    (id: string, raw: string) => {
      const cleaned = raw.replace(/,/g, ".");
      // Permitir vacío, dígitos, un punto decimal
      if (cleaned !== "" && !/^\d*\.?\d*$/.test(cleaned)) return;

      setPayLines((prev) => {
        // 1) Escribir el texto tal cual en la línea (no perder "1." ni el segundo dígito)
        let next = prev.map((l) =>
          l.id === id ? { ...l, amount: cleaned } : l
        );

        if (payMode === "credit") return next;

        // Valor incompleto ("" o termina en ".") → no tocar otras líneas aún
        if (cleaned === "" || cleaned.endsWith(".")) {
          return next;
        }

        const parsed = parseFloat(cleaned);
        if (Number.isNaN(parsed)) return next;

        if (payMode === "full") {
          if (next.length === 1) {
            // Forzar total (aunque el input esté locked en UI)
            const only = next[0];
            next[0] = {
              ...only,
              amount: formatAmt(fromUsd(Math.max(totalUsd, 0), only.currency), only.currency),
            };
            return next;
          }
          return redistributeFull(next, id);
        }

        // Parcial: tope por línea = total - suma de las otras (no redistribuye obligatoriamente)
        if (payMode === "partial") {
          const idx = next.findIndex((l) => l.id === id);
          if (idx < 0) return next;
          const others = next.reduce((acc, l, i) => {
            if (i === idx) return acc;
            return acc + toUsd(parseFloat(l.amount) || 0, l.currency);
          }, 0);
          const maxUsd = Math.max(totalUsd - others, 0);
          let usd = toUsd(parsed, next[idx].currency);
          if (usd > maxUsd + 1e-9) {
            next[idx] = {
              ...next[idx],
              amount: formatAmt(fromUsd(maxUsd, next[idx].currency), next[idx].currency),
            };
          }
          return next;
        }

        return next;
      });
    },
    [payMode, totalUsd, fromUsd, toUsd, redistributeFull]
  );

  /** Al salir del campo: normalizar formato y recalcular resto. */
  const commitAmount = useCallback(
    (id: string) => {
      setPayLines((prev) => {
        const line = prev.find((l) => l.id === id);
        if (!line) return prev;
        const n = parseFloat(line.amount);
        if (line.amount === "" || Number.isNaN(n)) {
          // vacío → 0 y redistribuir en full
          const next = prev.map((l) =>
            l.id === id ? { ...l, amount: "0" } : l
          );
          if (payMode === "full" && next.length >= 2) {
            return redistributeFull(next, id);
          }
          return next;
        }
        // Re-aplicar con string limpio
        const normalized = formatAmt(n, line.currency);
        let next = prev.map((l) =>
          l.id === id ? { ...l, amount: normalized } : l
        );
        if (payMode === "full" && next.length >= 2) {
          next = redistributeFull(next, id);
        } else if (payMode === "full" && next.length === 1) {
          const only = next[0];
          next[0] = {
            ...only,
            amount: formatAmt(fromUsd(Math.max(totalUsd, 0), only.currency), only.currency),
          };
        } else if (payMode === "partial") {
          // cap
          const idx = next.findIndex((l) => l.id === id);
          const others = next.reduce((acc, l, i) => {
            if (i === idx) return acc;
            return acc + toUsd(parseFloat(l.amount) || 0, l.currency);
          }, 0);
          const maxUsd = Math.max(totalUsd - others, 0);
          let usd = toUsd(parseFloat(next[idx].amount) || 0, next[idx].currency);
          if (usd > maxUsd) {
            next[idx] = {
              ...next[idx],
              amount: formatAmt(fromUsd(maxUsd, next[idx].currency), next[idx].currency),
            };
          }
        }
        return next;
      });
    },
    [payMode, totalUsd, fromUsd, toUsd, redistributeFull]
  );

  const updateLine = useCallback(
    (id: string, patch: Partial<PayLine>) => {
      setPayLines((prev) => {
        let next = prev.map((l) => (l.id === id ? { ...l, ...patch } : l));
        // Cambio de moneda: convertir el USD equivalente a la nueva moneda
        if (patch.currency) {
          const line = next.find((l) => l.id === id);
          if (line) {
            const usd = toUsd(parseFloat(line.amount) || 0, prev.find((x) => x.id === id)?.currency || "USD");
            // si amount vacío, no forzar
            if (line.amount !== "" && !Number.isNaN(parseFloat(line.amount))) {
              next = next.map((l) =>
                l.id === id
                  ? {
                      ...l,
                      currency: patch.currency as "USD" | "VES",
                      amount: formatAmt(fromUsd(usd, patch.currency as "USD" | "VES"), patch.currency as "USD" | "VES"),
                    }
                  : l
              );
            }
          }
          if (payMode === "full" && next.length >= 2) {
            next = redistributeFull(next, id);
          } else if (payMode === "full" && next.length === 1) {
            const only = next[0];
            next[0] = {
              ...only,
              amount: formatAmt(fromUsd(Math.max(totalUsd, 0), only.currency), only.currency),
            };
          }
        }
        return next;
      });
    },
    [payMode, totalUsd, toUsd, fromUsd, redistributeFull]
  );

  const addLine = useCallback(() => {
    setPayLines((prev) => {
      const next = [
        ...prev,
        {
          id: String(Date.now()),
          payment_method: "",
          currency: "USD" as const,
          amount: "0",
          reference: "",
        },
      ];
      // Al agregar, si full: primera línea conserva (o 0), resto al final
      if (payMode === "full") {
        // Si solo había 1 y tenía el total, al pasar a 2: primera queda 0, segunda total
        // Mejor: primera mantiene, nueva = 0 (usuario escribe en cualquiera)
        if (prev.length === 1) {
          const first = next[0];
          const firstUsd = toUsd(parseFloat(first.amount) || 0, first.currency);
          // Si la primera tenía el total completo, dejarla y nueva en 0
          // Usuario edita cualquiera y redistribuye
          next[1] = {
            ...next[1],
            amount: formatAmt(fromUsd(Math.max(totalUsd - firstUsd, 0), next[1].currency), next[1].currency),
          };
        } else {
          // N>1: restante en la nueva
          const before = next
            .slice(0, -1)
            .reduce((a, l) => a + toUsd(parseFloat(l.amount) || 0, l.currency), 0);
          const rest = Math.max(totalUsd - before, 0);
          next[next.length - 1] = {
            ...next[next.length - 1],
            amount: formatAmt(fromUsd(rest, "USD"), "USD"),
          };
        }
      }
      return next;
    });
  }, [payMode, totalUsd, toUsd, fromUsd]);

  const removeLine = useCallback(
    (id: string) => {
      setPayLines((prev) => {
        const next = prev.filter((l) => l.id !== id);
        if (!next.length) return prev;
        if (payMode === "full") {
          if (next.length === 1) {
            const only = next[0];
            return [
              {
                ...only,
                amount: formatAmt(fromUsd(Math.max(totalUsd, 0), only.currency), only.currency),
              },
            ];
          }
          // Poner resto en la última
          const before = next
            .slice(0, -1)
            .reduce((a, l) => a + toUsd(parseFloat(l.amount) || 0, l.currency), 0);
          const rest = Math.max(totalUsd - before, 0);
          const last = next[next.length - 1];
          next[next.length - 1] = {
            ...last,
            amount: formatAmt(fromUsd(rest, last.currency), last.currency),
          };
        }
        return next;
      });
    },
    [payMode, totalUsd, toUsd, fromUsd]
  );

  const resetLines = useCallback(() => {
    setPayLines([
      { id: "1", payment_method: "", currency: "USD", amount: "", reference: "" },
    ]);
  }, []);

  const syncToTotal = useCallback(() => {
    setPayLines((prev) => {
      if (payMode === "credit" || !prev.length) return prev;
      if (payMode === "full" && prev.length === 1) {
        const only = prev[0];
        return [
          {
            ...only,
            amount: formatAmt(fromUsd(Math.max(totalUsd, 0), only.currency), only.currency),
          },
        ];
      }
      if (payMode === "full" && prev.length >= 2) {
        // Mantener proporciones relativas de las primeras N-1 si ya hay montos;
        // si no, todo en la última
        const firsts = prev.slice(0, -1);
        const sumFirst = firsts.reduce(
          (a, l) => a + toUsd(parseFloat(l.amount) || 0, l.currency),
          0
        );
        const capped = Math.min(sumFirst, totalUsd);
        // Si sumFirst > total, escalar no — poner exceso a 0 en firsts de atrás
        let remaining = totalUsd;
        const next = prev.map((l, i) => {
          if (i === prev.length - 1) {
            return {
              ...l,
              amount: formatAmt(fromUsd(Math.max(remaining, 0), l.currency), l.currency),
            };
          }
          let usd = toUsd(parseFloat(l.amount) || 0, l.currency);
          if (usd > remaining) usd = remaining;
          remaining -= usd;
          return {
            ...l,
            amount: formatAmt(fromUsd(usd, l.currency), l.currency),
          };
        });
        // last already set with remaining after loop - recalculate properly
        let used = 0;
        for (let i = 0; i < next.length - 1; i++) {
          used += toUsd(parseFloat(next[i].amount) || 0, next[i].currency);
        }
        const last = next[next.length - 1];
        next[next.length - 1] = {
          ...last,
          amount: formatAmt(fromUsd(Math.max(totalUsd - used, 0), last.currency), last.currency),
        };
        return next;
      }
      return prev;
    });
  }, [payMode, totalUsd, fromUsd, toUsd]);

  return {
    payMode,
    setPayMode,
    payLines,
    setPayLines,
    payLinesUsdTotal,
    lineUsd,
    updateLine,
    setAmountCapped,
    commitAmount,
    addLine,
    removeLine,
    resetLines,
    syncToTotal,
    isLockedSingleFull,
    toUsd,
    fromUsd,
  };
}
