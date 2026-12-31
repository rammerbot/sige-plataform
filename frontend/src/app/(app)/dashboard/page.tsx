"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { KpiCard } from "@/components/KpiCard";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { fetchBranches, fetchDashboard } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { useAuth } from "@/context/AuthContext";
import { useSearchParams } from "next/navigation";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
} from "recharts";

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function monthStartISO() {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10);
}

type BranchOpt = { id: string; name?: string; code?: string };

export default function DashboardPage() {
  const searchParams = useSearchParams();
  const forbidden = searchParams.get("forbidden") === "1";
  const planBlocked = searchParams.get("plan") === "1";
  const { companyId, branchId: authBranchId } = useAuth() as {
    companyId?: string | null;
    branchId?: string | null;
  };

  const [branchId, setBranchId] = useState<string>("");
  const [dateFrom, setDateFrom] = useState(monthStartISO);
  const [dateTo, setDateTo] = useState(todayISO);
  const [currency, setCurrency] = useState("");
  const [branches, setBranches] = useState<BranchOpt[]>([]);
  const [payload, setPayload] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (authBranchId) setBranchId(String(authBranchId));
  }, [authBranchId]);

  useEffect(() => {
    if (!companyId) return;
    fetchBranches(companyId)
      .then((list) => {
        const arr = (list as BranchOpt[]) || [];
        setBranches(arr);
      })
      .catch(() => setBranches([]));
  }, [companyId]);

  const load = useCallback(() => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {
      date_from: dateFrom,
      date_to: dateTo,
    };
    if (branchId) params.branch_id = branchId;
    if (currency) params.currency = currency;

    fetchDashboard(params)
      .then((data) => setPayload(data as Record<string, unknown>))
      .catch((e) => setError(getErrorMessage(e, "Error al cargar dashboard")))
      .finally(() => setLoading(false));
  }, [companyId, branchId, dateFrom, dateTo, currency]);

  useEffect(() => {
    load();
  }, [load]);

  const kpis = (payload?.kpis || {}) as Record<string, string | number>;
  const filters = (payload?.filters || {}) as Record<string, string>;

  const series = useMemo(() => {
    const raw = (payload?.series as Record<string, unknown>[]) || [];
    return raw.map((r) => ({
      period: String(r.period || r.date || ""),
      total: Number(r.total || r.sales || r.total_sales || 0),
    }));
  }, [payload]);

  const topProducts = useMemo(() => {
    return ((payload?.top_products as Record<string, unknown>[]) || []).map((r) => ({
      name: String(r.sku || r.name || ""),
      revenue: Number(r.revenue || 0),
    }));
  }, [payload]);

  const agingBuckets = useMemo(() => {
    const aging = payload?.receivables_aging as { buckets?: Record<string, unknown>[] } | undefined;
    return (aging?.buckets || []).map((b) => ({
      label: String(b.label || b.bucket || ""),
      balance: Number(b.balance || 0),
    }));
  }, [payload]);

  const preset = (kind: "today" | "month" | "7d" | "30d") => {
    const to = todayISO();
    const d = new Date();
    if (kind === "today") {
      setDateFrom(to);
      setDateTo(to);
    } else if (kind === "month") {
      setDateFrom(monthStartISO());
      setDateTo(to);
    } else if (kind === "7d") {
      d.setDate(d.getDate() - 6);
      setDateFrom(d.toISOString().slice(0, 10));
      setDateTo(to);
    } else {
      d.setDate(d.getDate() - 29);
      setDateFrom(d.toISOString().slice(0, 10));
      setDateTo(to);
    }
  };

  return (
    <>
      {planBlocked && (
        <div className="mx-0 mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <strong>Función no incluida en su plan.</strong> Contacte al administrador de la plataforma para actualizar.
        </div>
      )}
      {forbidden && (
        <div className="mx-6 mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm font-medium text-amber-800">
          No tienes permiso para acceder a la sección solicitada.
        </div>
      )}
      <TopBar title="Dashboard gerencial" />
      <div className="space-y-6 p-6">
        {!companyId && (
          <Alert variant="warning">
            Selecciona una empresa en la barra superior para ver indicadores.
          </Alert>
        )}

        {/* Filtros */}
        <div className="sige-card-hover p-4">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Filtros
            </span>
            <button type="button" className="rounded-md bg-slate-100 px-2 py-1 text-xs" onClick={() => preset("today")}>
              Hoy
            </button>
            <button type="button" className="rounded-md bg-slate-100 px-2 py-1 text-xs" onClick={() => preset("7d")}>
              7 días
            </button>
            <button type="button" className="rounded-md bg-slate-100 px-2 py-1 text-xs" onClick={() => preset("30d")}>
              30 días
            </button>
            <button type="button" className="rounded-md bg-slate-100 px-2 py-1 text-xs" onClick={() => preset("month")}>
              Mes actual
            </button>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <label className="text-xs text-slate-500">
              Sucursal
              <select
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={branchId}
                onChange={(e) => setBranchId(e.target.value)}
              >
                <option value="">Todas</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name || b.code || b.id}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-slate-500">
              Desde
              <input
                type="date"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
            </label>
            <label className="text-xs text-slate-500">
              Hasta
              <input
                type="date"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
              />
            </label>
            <label className="text-xs text-slate-500">
              Moneda
              <select
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
              >
                <option value="">Todas</option>
                <option value="USD">USD</option>
                <option value="VES">VES</option>
                <option value="EUR">EUR</option>
              </select>
            </label>
            <div className="flex items-end">
              <button
                type="button"
                onClick={load}
                className="w-full rounded-lg bg-[#EF7522] px-3 py-2 text-sm font-medium text-white hover:bg-[#d9651a]"
              >
                Aplicar
              </button>
            </div>
          </div>
          {filters.date_from && (
            <p className="mt-2 text-[11px] text-slate-400">
              Empresa: {filters.company_name || filters.company_id} · Período{" "}
              {filters.date_from} → {filters.date_to} · Moneda {filters.currency || "ALL"}
            </p>
          )}
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading && <LoadingState label="Cargando KPIs…" />}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Ventas hoy" value={String(kpis.sales_today ?? "—")} hint="Devengado" />
          <KpiCard label="Ventas período" value={String(kpis.sales_period ?? kpis.sales_month ?? "—")} />
          <KpiCard label="Ticket promedio" value={String(kpis.avg_ticket_period ?? kpis.avg_ticket_month ?? "—")} />
          <KpiCard
            label="Margen bruto"
            value={String(kpis.gross_margin_period ?? kpis.gross_margin_month ?? "—")}
            hint={kpis.gross_margin_percent ? `${kpis.gross_margin_percent}%` : undefined}
          />
          <KpiCard label="Cobrado" value={String(kpis.total_collected ?? "—")} />
          <KpiCard label="CxC" value={String(kpis.accounts_receivable ?? "—")} />
          <KpiCard label="CxP" value={String(kpis.accounts_payable ?? "—")} />
          <KpiCard label="Caja y bancos" value={String(kpis.cash_and_banks ?? "—")} />
          <KpiCard label="Flujo de caja neto" value={String(kpis.cash_flow_net ?? "—")} />
          <KpiCard label="Stock bajo mínimo" value={String(kpis.low_stock_items ?? "—")} />
          <KpiCard label="Clientes activos" value={String(kpis.customers_active_period ?? kpis.customers_active_month ?? "—")} />
          <KpiCard label="Clientes con deuda" value={String(kpis.customers_with_debt ?? "—")} />
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="sige-card-hover p-5">
            <h2 className="mb-4 text-sm font-medium text-gray-600">Ventas por día</h2>
            <div className="h-64">
              {series.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="total" stroke="#EF7522" fill="#EF7522" fillOpacity={0.15} />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-gray-400">
                  Sin series para el periodo
                </div>
              )}
            </div>
          </div>

          <div className="sige-card-hover p-5">
            <h2 className="mb-4 text-sm font-medium text-gray-600">Top productos (ingreso)</h2>
            <div className="h-64">
              {topProducts.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={topProducts} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={80} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="revenue" fill="#EF7522" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-gray-400">
                  Sin datos de productos
                </div>
              )}
            </div>
          </div>
        </div>

        {agingBuckets.length > 0 && (
          <div className="sige-card-hover p-5">
            <h2 className="mb-4 text-sm font-medium text-gray-600">Antigüedad de cartera (CxC)</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={agingBuckets}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="balance" fill="#0f766e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
