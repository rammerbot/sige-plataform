"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { KpiCard } from "@/components/KpiCard";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { fetchDashboard, fetchSalesByPeriod } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { useAuth } from "@/context/AuthContext";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

export default function DashboardPage() {
  const { companyId } = useAuth();
  const [kpis, setKpis] = useState<Record<string, string | number>>({});
  const [series, setSeries] = useState<{ period: string; total: number }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchDashboard(), fetchSalesByPeriod({ granularity: "day" })])
      .then(([dash, period]) => {
        setKpis(dash.kpis || dash || {});
        const rows = (period.rows || period || []).map(
          (r: { period: string; total: string | number }) => ({
            period: r.period,
            total: Number(r.total || 0),
          })
        );
        setSeries(Array.isArray(rows) ? rows : []);
      })
      .catch((e) => setError(getErrorMessage(e, "Error al cargar dashboard")))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  return (
    <>
      <TopBar title="Dashboard" />
      <div className="p-6 space-y-6">
        {!companyId && (
          <Alert variant="warning">
            Selecciona una empresa en la barra superior para ver indicadores.
          </Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {loading && <LoadingState label="Cargando KPIs…" />}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Ventas hoy" value={String(kpis.sales_today ?? "—")} hint="Devengado" />
          <KpiCard label="Ventas del mes" value={String(kpis.sales_month ?? "—")} />
          <KpiCard label="Ticket promedio" value={String(kpis.avg_ticket_month ?? "—")} />
          <KpiCard
            label="Margen bruto mes"
            value={String(kpis.gross_margin_month ?? "—")}
            hint={kpis.gross_margin_percent ? `${kpis.gross_margin_percent}%` : undefined}
          />
          <KpiCard label="CxC" value={String(kpis.accounts_receivable ?? "—")} />
          <KpiCard label="CxP" value={String(kpis.accounts_payable ?? "—")} />
          <KpiCard label="Caja y bancos" value={String(kpis.cash_and_banks ?? "—")} />
          <KpiCard label="Stock bajo mínimo" value={String(kpis.low_stock_items ?? "—")} />
        </div>
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
          <h2 className="text-sm font-medium text-gray-600 mb-4">Ventas por día</h2>
          <div className="h-64">
            {series.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="total"
                    stroke="#EF7522"
                    fill="#EF7522"
                    fillOpacity={0.15}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-gray-400 text-sm">
                Sin series para el periodo
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
