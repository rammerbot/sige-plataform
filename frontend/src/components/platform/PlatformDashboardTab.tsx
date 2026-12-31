"use client";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend,
  AreaChart,
  Area,
} from "recharts";

type Props = {
  platformStats: Record<string, unknown> | null;
  statsDays: number;
  setStatsDays: (d: number) => void;
  loadStats: (days?: number) => void;
};

export function PlatformDashboardTab({
  platformStats,
  statsDays,
  setStatsDays,
  loadStats,
}: Props) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-bold text-[#20272B]">Resumen de la plataforma</h3>
          <p className="text-xs text-slate-500">Tenants, empresas, planes y evolución de altas</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            className="sige-input w-auto text-sm"
            value={statsDays}
            onChange={(e) => {
              const d = Number(e.target.value);
              setStatsDays(d);
              loadStats(d);
            }}
          >
            <option value={7}>7 días</option>
            <option value={30}>30 días</option>
            <option value={90}>90 días</option>
            <option value={365}>12 meses</option>
          </select>
          <button type="button" className="sige-btn-ghost text-sm" onClick={() => loadStats(statsDays)}>
            Actualizar
          </button>
        </div>
      </div>

      {!platformStats ? (
        <p className="text-sm text-slate-500">Sin datos de estadísticas.</p>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              {
                label: "Tenants",
                value: (platformStats.totals as Record<string, number>)?.tenants ?? 0,
                sub: `Activos: ${(platformStats.totals as Record<string, number>)?.tenants_active ?? 0}`,
              },
              {
                label: "Empresas",
                value: (platformStats.totals as Record<string, number>)?.companies ?? 0,
                sub: `Activas: ${(platformStats.totals as Record<string, number>)?.companies_active ?? 0}`,
              },
              {
                label: "Suscripciones",
                value: (platformStats.totals as Record<string, number>)?.subscriptions_active ?? 0,
                sub: `Planes: ${(platformStats.totals as Record<string, number>)?.plans ?? 0}`,
              },
              {
                label: "Usuarios",
                value: (platformStats.totals as Record<string, number>)?.users ?? 0,
                sub: `Fiscal ON: ${(platformStats.fiscal as Record<string, number>)?.companies_fiscal_enabled ?? 0}`,
              },
            ].map((k) => (
              <div key={k.label} className="sige-card p-4">
                <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">{k.label}</div>
                <div className="text-2xl font-bold text-[#20272B] mt-1">{k.value}</div>
                <div className="text-xs text-slate-500 mt-0.5">{k.sub}</div>
              </div>
            ))}
          </div>

          {Array.isArray(platformStats.insights) && platformStats.insights.length > 0 && (
            <div className="sige-card p-4 space-y-2">
              <h4 className="font-bold text-sm">Insights</h4>
              <ul className="space-y-1.5">
                {(platformStats.insights as string[]).map((ins, i) => (
                  <li key={i} className="text-sm text-slate-700 flex gap-2 items-start">
                    <span className="text-[#EF7522] font-bold">•</span>
                    <span>{ins}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-4">
            <div className="sige-card p-4">
              <h4 className="font-bold text-sm mb-3">Tenants por plan</h4>
              {((platformStats.plan_distribution as { name: string; tenants: number }[]) || []).length === 0 ? (
                <p className="text-sm text-slate-400">Sin suscripciones activas</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={(platformStats.plan_distribution as { name: string; tenants: number }[]).map(
                          (p) => ({ name: p.name, value: p.tenants })
                        )}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        outerRadius={90}
                        label={({ name, percent }) => `${name} (${((percent || 0) * 100).toFixed(0)}%)`}
                      >
                        {(platformStats.plan_distribution as { name: string }[]).map((_, i) => (
                          <Cell
                            key={i}
                            fill={["#EF7522", "#20272B", "#3B82F6", "#10B981", "#8B5CF6", "#F59E0B"][i % 6]}
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="sige-card p-4">
              <h4 className="font-bold text-sm mb-3">Empresas y tenants por plan</h4>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={
                      (platformStats.companies_by_plan as {
                        name: string;
                        tenants: number;
                        companies: number;
                      }[]) || []
                    }
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="tenants" name="Tenants" fill="#20272B" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="companies" name="Empresas" fill="#EF7522" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="sige-card p-4">
            <h4 className="font-bold text-sm mb-3">Altas en el período ({String(platformStats.days)} días)</h4>
            {((platformStats.growth as { timeline?: unknown[] })?.timeline || []).length === 0 ? (
              <p className="text-sm text-slate-400">No hubo altas de tenants/empresas en este período.</p>
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={(platformStats.growth as { timeline: Record<string, unknown>[] }).timeline}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Area type="monotone" dataKey="tenants" name="Tenants" stroke="#20272B" fill="#20272B" fillOpacity={0.15} />
                    <Area type="monotone" dataKey="companies" name="Empresas" stroke="#EF7522" fill="#EF7522" fillOpacity={0.2} />
                    <Area type="monotone" dataKey="subscriptions" name="Suscripciones" stroke="#3B82F6" fill="#3B82F6" fillOpacity={0.12} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="sige-card p-4">
            <h4 className="font-bold text-sm mb-3">Tenants por estado</h4>
            <div className="flex flex-wrap gap-3">
              {((platformStats.tenants_by_status as { status: string; count: number }[]) || []).map((s) => (
                <div key={s.status} className="rounded-xl border border-slate-200 px-4 py-2 text-sm">
                  <span className="font-semibold capitalize">{s.status || "—"}</span>
                  <span className="ml-2 text-slate-500">{s.count}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
