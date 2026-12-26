"use client";

type Props = {
  amount: number | string | null | undefined;
  currency?: "USD" | "VES" | string;
  rate: number;
  className?: string;
  compact?: boolean;
};

export function DualAmount({ amount, currency = "USD", rate, className = "", compact }: Props) {
  const n = Number(amount ?? 0);
  if (!Number.isFinite(n)) return <span className={className}>—</span>;

  const cur = String(currency || "USD").toUpperCase();
  const usd = cur === "VES" || cur === "BS" ? (rate > 0 ? n / rate : 0) : n;
  const bs = cur === "USD" ? (rate > 0 ? n * rate : 0) : n;

  const fmt = (v: number, c: string) =>
    `${v.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${c}`;

  if (compact) {
    return (
      <span className={`font-medium ${className}`}>
        {fmt(usd, "USD")}
        {rate > 0 && <span className="text-gray-500 text-xs ml-1">({fmt(bs, "Bs")})</span>}
      </span>
    );
  }

  return (
    <div className={className}>
      <div className="font-bold">{fmt(usd, "USD")}</div>
      {rate > 0 && <div className="text-xs text-gray-500 font-medium">{fmt(bs, "Bs")}</div>}
    </div>
  );
}
