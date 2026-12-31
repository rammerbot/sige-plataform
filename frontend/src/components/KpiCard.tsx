export function KpiCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string | number;
  hint?: string;
}) {
  return (
    <div className="sige-kpi">
      <div className="text-sm font-medium text-gray-500">{label}</div>
      <div className="mt-1.5 text-2xl font-bold tracking-tight text-[#20272B]">{value}</div>
      {hint && <div className="mt-1 text-xs font-medium text-gray-400">{hint}</div>}
    </div>
  );
}
