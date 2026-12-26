"use client";

import { useState } from "react";
import { useExchangeRate } from "@/lib/useExchangeRate";

type Props = {
  onFrozen?: (rate: number) => void;
};

export function FreezeRateBar({ onFrozen }: Props) {
  const { rate, mode, setMode, setRate, loading, meta, loadBcv } = useExchangeRate();
  const [frozen, setFrozen] = useState(false);
  const [frozenRate, setFrozenRate] = useState(0);

  const toggleFreeze = () => {
    if (!frozen && rate > 0) {
      setFrozenRate(rate);
      setFrozen(true);
      onFrozen?.(rate);
    } else {
      setFrozen(false);
      onFrozen?.(0);
    }
  };

  const effectiveRate = frozen ? frozenRate : rate;

  return (
    <div className={`flex flex-wrap items-center gap-2 p-3 rounded-xl border ${frozen ? "bg-amber-50 border-amber-200" : "bg-gray-50 border-gray-100"}`}>
      <span className="text-xs font-bold text-gray-500">Tasa</span>
      <select
        className="sige-input !w-28 !py-1 text-sm font-semibold"
        value={mode}
        onChange={(e) => setMode(e.target.value as "bcv" | "manual")}
        disabled={frozen}
      >
        <option value="bcv">BCV</option>
        <option value="manual">Manual</option>
      </select>
      <input
        type="number"
        step="0.01"
        className="sige-input !w-28 !py-1 text-sm font-bold"
        value={effectiveRate || ""}
        onChange={(e) => !frozen && setRate(parseFloat(e.target.value) || 0)}
        disabled={frozen || mode === "bcv"}
        placeholder="Tasa"
      />
      <button
        type="button"
        onClick={toggleFreeze}
        disabled={!frozen && rate <= 0}
        className={`text-xs font-bold px-3 py-1 rounded-lg border ${
          frozen
            ? "bg-amber-500 text-white border-amber-500"
            : "bg-white text-gray-700 border-gray-200 hover:bg-gray-50"
        }`}
      >
        {frozen ? "🔒 Congelada" : "🔓 Congelar"}
      </button>
      {mode === "bcv" && !frozen && (
        <button type="button" onClick={loadBcv} className="text-xs font-bold text-[#EF7522]">
          Actualizar
        </button>
      )}
      <span className="text-xs font-medium text-gray-500">
        {loading ? "Cargando…" : effectiveRate > 0 ? `1 USD = ${effectiveRate.toLocaleString("es-VE")} Bs` : meta || "Sin tasa"}
        {frozen && <span className="ml-1 text-amber-700 font-bold">(congelada)</span>}
      </span>
    </div>
  );
}
