"use client";

import { useCallback, useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchBranchComparison,
  fetchReceivablesAging,
  fetchPayablesAging,
  fetchGrossProfitDetail,
  fetchCashFlowReport,
  fetchCustomersReport,
  fetchFinancialOverview,
  fetchInventoryLowStock,
  fetchInventoryValuation,
  fetchSalesByPeriod,
  fetchSalesMargin,
  fetchSalesSummary,
} from "@/lib/api";
import { downloadAuthenticated } from "@/lib/download";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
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

type Tab = "sales" | "inventory" | "finance" | "customers" | "aging" | "profitability";

function fmt(n: unknown) {
  const v = parseFloat(String(n ?? 0));
  if (Number.isNaN(v)) return "—";
  return v.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function dual(amount: unknown, rate: number, currency = "USD") {
  const a = parseFloat(String(amount ?? 0)) || 0;
  const usd = currency === "USD" ? a : a / (rate || 1);
  const ves = currency === "VES" ? a : a * (rate || 1);
  return { usd, ves };
}

export default function ReportsPage() {
  const { companyId } = useAuth();
  const [tab, setTab] = useState<Tab>("sales");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rate] = useState(36.5);

  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [period, setPeriod] = useState<{ period: string; total: number }[]>([]);
  const [margin, setMargin] = useState<Record<string, unknown>[]>([]);
  const [arAging, setArAging] = useState<Record<string, unknown> | null>(null);
  const [apAging, setApAging] = useState<Record<string, unknown> | null>(null);
  const [profitDetail, setProfitDetail] = useState<Record<string, unknown>[]>([]);

  const [valuation, setValuation] = useState<Record<string, unknown> | null>(null);
  const [lowStock, setLowStock] = useState<Record<string, unknown>[]>([]);

  const [finOverview, setFinOverview] = useState<Record<string, unknown> | null>(null);
  const [cashFlow, setCashFlow] = useState<Record<string, unknown>[]>([]);

  const [customers, setCustomers] = useState<Record<string, unknown>[]>([]);
  const [branches, setBranches] = useState<Record<string, unknown>[]>([]);

  const load = useCallback(() => {
    if (!companyId) return;
    setLoading(true);
    setError(null);

    const tasks: Promise<void>[] = [];

    if (tab === "sales") {
      tasks.push(
        Promise.all([
          fetchSalesSummary(),
          fetchSalesByPeriod({ granularity: "day" }),
          fetchSalesMargin(),
        ]).then(([s, p, m]) => {
          setSummary(s as Record<string, unknown>);
          const rows = ((p as { rows?: unknown[] }).rows || p || []) as Record<string, unknown>[];
          setPeriod(
            (Array.isArray(rows) ? rows : []).map((r) => ({
              period: String(r.period || r.date || ""),
              total: Number(r.total || 0),
            }))
          );
          const mrows =
            ((m as { rows?: unknown[] }).rows as Record<string, unknown>[]) ||
            (Array.isArray(m) ? (m as Record<string, unknown>[]) : []);
          setMargin(
            mrows.map((r) => ({
              product: r.product_sku || r.product_name || r.product || "—",
              sales: r.sales_total || r.revenue || r.total || "—",
              cost: r.cost_total || r.cost || "—",
              margin: r.margin || r.margin_amount || "—",
              pct: r.margin_percent || r.margin_pct || "—",
            }))
          );
        })
      );
    }

    if (tab === "inventory") {
      tasks.push(
        Promise.all([fetchInventoryValuation(), fetchInventoryLowStock()]).then(([v, low]) => {
          setValuation(v as Record<string, unknown>);
          const rows =
            ((low as { rows?: unknown[] }).rows as Record<string, unknown>[]) ||
            (Array.isArray(low) ? (low as Record<string, unknown>[]) : []);
          setLowStock(
            rows.map((r) => ({
              sku: r.product_sku || r.sku || "—",
              name: r.product_name || r.name || "—",
              warehouse: r.warehouse_code || r.warehouse || "—",
              on_hand: r.quantity_on_hand || r.on_hand || r.quantity || "—",
              min: r.min_stock || r.reorder_point || "—",
            }))
          );
        })
      );
    }

    if (tab === "finance") {
      tasks.push(
        Promise.all([fetchFinancialOverview(), fetchCashFlowReport()]).then(([o, cf]) => {
          setFinOverview(o as Record<string, unknown>);
          const rows =
            ((cf as { rows?: unknown[] }).rows as Record<string, unknown>[]) ||
            (Array.isArray(cf) ? (cf as Record<string, unknown>[]) : []);
          setCashFlow(
            rows.map((r) => ({
              period: r.period || r.date || "—",
              inflow: r.inflow || r.income || r.in || "—",
              outflow: r.outflow || r.expense || r.out || "—",
              net: r.net || "—",
            }))
          );
        })
      );
    }

    if (tab === "customers") {
      tasks.push(
        Promise.all([fetchCustomersReport(), fetchBranchComparison()]).then(([c, b]) => {
          const crows =
            ((c as { rows?: unknown[] }).rows as Record<string, unknown>[]) ||
            (Array.isArray(c) ? (c as Record<string, unknown>[]) : []);
          setCustomers(
            crows.map((r) => ({
              customer: r.customer_name || r.name || r.customer || "—",
              sales: r.total_sales || r.sales || r.total || "—",
              ops: r.operations || r.count || "—",
              due: r.balance_due || r.due || "—",
            }))
          );
          const brows =
            ((b as { rows?: unknown[] }).rows as Record<string, unknown>[]) ||
            (Array.isArray(b) ? (b as Record<string, unknown>[]) : []);
          setBranches(
            brows.map((r) => ({
              branch: r.branch_name || r.branch || r.name || "—",
              sales: r.total_sales || r.sales || r.total || "—",
              ops: r.operations || r.count || "—",
            }))
          );
        })
      );
    }

    Promise.all(tasks)
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
    if (tab === "aging") {
      setLoading(true);
      Promise.all([fetchReceivablesAging(), fetchPayablesAging()])
        .then(([ar, ap]) => {
          setArAging(ar as Record<string, unknown>);
          setApAging(ap as Record<string, unknown>);
        })
        .catch((e) => setError(getErrorMessage(e)))
        .finally(() => setLoading(false));
    }
    if (tab === "profitability") {
      setLoading(true);
      Promise.all([fetchSalesMargin(), fetchGrossProfitDetail()])
        .then(([m, d]) => {
          const list = Array.isArray(m) ? m : (m as any)?.lines || (m as any)?.by_product || [];
          setMargin(list as Record<string, unknown>[]);
          const det = Array.isArray(d) ? d : (d as any)?.lines || (d as any)?.items || [];
          setProfitDetail(det as Record<string, unknown>[]);
        })
        .catch((e) => setError(getErrorMessage(e)))
        .finally(() => setLoading(false));
    }
  }, [companyId, tab]);

  useEffect(() => {
    load();
  }, [load]);

  const exportSales = async () => {
    try {
      await downloadAuthenticated("/reports/export/sales.csv", "ventas.csv");
      await swal.toast("Exportación ventas iniciada", "success");
    } catch (e) {
      await swal.error("Export", getErrorMessage(e));
    }
  };

  const exportInv = async () => {
    try {
      await downloadAuthenticated("/reports/export/inventory.xlsx", "inventario.xlsx");
      await swal.toast("Exportación inventario iniciada", "success");
    } catch (e) {
      await swal.error("Export", getErrorMessage(e));
    }
  };

  const tabs: { id: Tab; label: string }[] = [
    { id: "sales", label: "Ventas" },
    { id: "inventory", label: "Inventario" },
    { id: "finance", label: "Finanzas" },
    { id: "customers", label: "Clientes / Sucursales" },
    { id: "aging", label: "Antigüedad CxC/CxP" },
    { id: "profitability", label: "Rentabilidad" },
  ];

  const totalSales = summary?.total_sales ?? summary?.total ?? 0;
  const dSales = dual(totalSales, rate);


  const exportCurrent = async (format: "csv" | "xlsx") => {
    try {
      if (tab === "sales") {
        await downloadAuthenticated("/reports/export/sales.csv", "ventas.csv");
      } else if (tab === "inventory") {
        await downloadAuthenticated("/reports/export/inventory.xlsx", "inventario.xlsx");
      } else {
        // Client-side CSV for other tabs
        const rows = tab === "aging"
          ? [...((arAging?.buckets as any) || []), ...((apAging?.buckets as any) || [])]
          : tab === "profitability"
          ? margin
          : [];
        if (!rows.length) {
          await swal.toast("No hay datos para exportar", "warning");
          return;
        }
        const headers = Object.keys(rows[0] || {});
        const csv = [headers.join(","), ...rows.map((r: any) => headers.map((h) => String(r[h] ?? "")).join(","))].join("\n");
        const blob = new Blob([csv], { type: "text/csv" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${tab}.csv`;
        a.click();
        URL.revokeObjectURL(url);
      }
      await swal.toast("Exportación iniciada", "success");
    } catch (e) {
      await swal.error("Error al exportar", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Reportes operativos" />
      <div className="p-6 space-y-5">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver reportes.</Alert>
        )}

        <div className="flex flex-wrap gap-2 items-center justify-between">
          <div className="flex gap-2">
            <button type="button" onClick={() => exportCurrent("csv")} className="sige-btn-ghost text-sm">
              Exportar CSV
            </button>
            {(tab === "sales" || tab === "inventory") && (
              <button type="button" onClick={() => exportCurrent("xlsx")} className="sige-btn-ghost text-sm">
                Exportar XLSX
              </button>
            )}
          </div>
          <div className="flex flex-wrap gap-1 p-1 bg-gray-100 rounded-xl">
            {tabs.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={
                  tab === t.id
                    ? "px-4 py-2 rounded-lg text-sm font-bold bg-[#EF7522] text-white shadow"
                    : "px-4 py-2 rounded-lg text-sm font-semibold text-gray-600 hover:bg-white"
                }
              >
                {t.label}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={exportSales} className="sige-btn-ghost text-sm">
              Export CSV ventas
            </button>
            <button type="button" onClick={exportInv} className="sige-btn-ghost text-sm">
              Export XLSX inventario
            </button>
            <button type="button" onClick={load} className="sige-btn-primary text-sm">
              Actualizar
            </button>
          </div>
        </div>

        <p className="text-xs font-medium text-gray-500">
          Montos de referencia en dual moneda (tasa {rate} Bs/USD). Base: operaciones confirmadas (CA-13).
        </p>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            {tab === "sales" && (
              <div className="space-y-5">
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                  <div className="sige-card p-4">
                    <div className="sige-label">Ventas (devengado)</div>
                    <div className="text-lg font-bold text-[#EF7522]">$ {fmt(dSales.usd)}</div>
                    <div className="text-sm font-semibold text-gray-600">Bs {fmt(dSales.ves)}</div>
                  </div>
                  <div className="sige-card p-4">
                    <div className="sige-label">Cobrado</div>
                    <div className="text-lg font-bold">$ {fmt(summary?.total_collected || summary?.total_paid)}</div>
                  </div>
                  <div className="sige-card p-4">
                    <div className="sige-label">Por cobrar</div>
                    <div className="text-lg font-bold">$ {fmt(summary?.total_due || summary?.amount_due)}</div>
                  </div>
                  <div className="sige-card p-4">
                    <div className="sige-label">Operaciones</div>
                    <div className="text-lg font-bold">{String(summary?.operations || summary?.count || "—")}</div>
                    <div className="text-xs font-medium text-gray-500">
                      Ticket prom. $ {fmt(summary?.avg_ticket)}
                    </div>
                  </div>
                </div>

                <div className="sige-card p-4 h-72">
                  <div className="sige-title text-sm mb-2">Ventas por día</div>
                  {period.length ? (
                    <ResponsiveContainer width="100%" height="90%">
                      <AreaChart data={period}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                        <XAxis dataKey="period" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip />
                        <Area type="monotone" dataKey="total" stroke="#EF7522" fill="#FED7AA" />
                      </AreaChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="h-full flex items-center justify-center text-sm text-gray-400">Sin datos</div>
                  )}
                </div>

                <div>
                  <h3 className="sige-title text-sm mb-2">Margen por producto</h3>
                  <DataTable
                    columns={[
                      { key: "product", label: "Producto" },
                      { key: "sales", label: "Ventas" },
                      { key: "cost", label: "Costo" },
                      { key: "margin", label: "Margen" },
                      { key: "pct", label: "%" },
                    ]}
                    rows={margin}
                    empty="Sin margen calculado"
                  />
                </div>
              </div>
            )}

            {tab === "inventory" && (
              <div className="space-y-5">
                <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
                  <div className="sige-card p-4">
                    <div className="sige-label">Valor inventario</div>
                    <div className="text-lg font-bold text-[#EF7522]">
                      $ {fmt(valuation?.total_value || valuation?.total || valuation?.valuation)}
                    </div>
                    <div className="text-sm font-semibold text-gray-600">
                      Bs {fmt((parseFloat(String(valuation?.total_value || valuation?.total || 0)) || 0) * rate)}
                    </div>
                  </div>
                  <div className="sige-card p-4">
                    <div className="sige-label">SKUs / líneas</div>
                    <div className="text-lg font-bold">
                      {String(valuation?.sku_count || valuation?.lines || valuation?.count || "—")}
                    </div>
                  </div>
                  <div className="sige-card p-4">
                    <div className="sige-label">Alertas bajo mínimo</div>
                    <div className="text-lg font-bold">{lowStock.length}</div>
                  </div>
                </div>
                <div>
                  <h3 className="sige-title text-sm mb-2">Stock bajo mínimo</h3>
                  <DataTable
                    columns={[
                      { key: "sku", label: "SKU" },
                      { key: "name", label: "Producto" },
                      { key: "warehouse", label: "Almacén" },
                      { key: "on_hand", label: "Existencia" },
                      { key: "min", label: "Mínimo" },
                    ]}
                    rows={lowStock}
                    empty="Sin alertas de bajo stock"
                  />
                </div>
              </div>
            )}

            {tab === "finance" && (
              <div className="space-y-5">
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                  {[
                    ["CxC saldo", finOverview?.receivables_balance || finOverview?.ar_balance || finOverview?.receivables],
                    ["CxP saldo", finOverview?.payables_balance || finOverview?.ap_balance || finOverview?.payables],
                    ["Caja/Bancos", finOverview?.cash_balance || finOverview?.treasury_balance || finOverview?.cash],
                    ["Gastos período", finOverview?.expenses_total || finOverview?.expenses],
                  ].map(([label, val]) => (
                    <div key={String(label)} className="sige-card p-4">
                      <div className="sige-label">{String(label)}</div>
                      <div className="text-lg font-bold">$ {fmt(val)}</div>
                      <div className="text-xs font-semibold text-gray-500">
                        Bs {fmt((parseFloat(String(val || 0)) || 0) * rate)}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="sige-card p-4 h-72">
                  <div className="sige-title text-sm mb-2">Flujo de caja</div>
                  {cashFlow.length ? (
                    <ResponsiveContainer width="100%" height="90%">
                      <BarChart data={cashFlow.map((r) => ({
                        period: String(r.period),
                        inflow: Number(r.inflow) || 0,
                        outflow: Number(r.outflow) || 0,
                      }))}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                        <XAxis dataKey="period" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip />
                        <Bar dataKey="inflow" fill="#22c55e" name="Ingresos" />
                        <Bar dataKey="outflow" fill="#ef4444" name="Egresos" />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="h-full flex items-center justify-center text-sm text-gray-400">Sin datos de flujo</div>
                  )}
                </div>
                <DataTable
                  columns={[
                    { key: "period", label: "Período" },
                    { key: "inflow", label: "Ingresos" },
                    { key: "outflow", label: "Egresos" },
                    { key: "net", label: "Neto" },
                  ]}
                  rows={cashFlow}
                  empty="Sin movimientos de flujo"
                />
              </div>
            )}

            {tab === "customers" && (
              <div className="space-y-5">
                <div>
                  <h3 className="sige-title text-sm mb-2">Clientes (ranking)</h3>
                  <DataTable
                    columns={[
                      { key: "customer", label: "Cliente" },
                      { key: "sales", label: "Ventas" },
                      { key: "ops", label: "Ops" },
                      { key: "due", label: "Por cobrar" },
                    ]}
                    rows={customers}
                    empty="Sin datos de clientes"
                  />
                </div>
                <div>
                  <h3 className="sige-title text-sm mb-2">Comparativo sucursales</h3>
                  <DataTable
                    columns={[
                      { key: "branch", label: "Sucursal" },
                      { key: "sales", label: "Ventas" },
                      { key: "ops", label: "Ops" },
                    ]}
                    rows={branches}
                    empty="Sin datos por sucursal"
                  />
                </div>
              </div>
            )}
          </>
        )}
        {tab === "aging" && (
          <div className="space-y-4">
            <div className="sige-card p-4">
              <h3 className="font-bold mb-3">Antigüedad de CxC</h3>
              <DataTable
                columns={[
                  { key: "label", label: "Bucket" },
                  { key: "balance", label: "Saldo" },
                  { key: "count", label: "Docs" },
                ]}
                rows={((arAging?.buckets as any) || []).map((b: any) => ({
                  label: b.label,
                  balance: dual(b.balance, rate),
                  count: b.count,
                }))}
              />
            </div>
            <div className="sige-card p-4">
              <h3 className="font-bold mb-3">Antigüedad de CxP</h3>
              <DataTable
                columns={[
                  { key: "label", label: "Bucket" },
                  { key: "balance", label: "Saldo" },
                  { key: "count", label: "Docs" },
                ]}
                rows={((apAging?.buckets as any) || []).map((b: any) => ({
                  label: b.label || ({current:"No vencido", "1_30":"1-30 días", "31_60":"31-60 días", "61_90":"61-90 días", "90_plus":"Más de 90 días"} as any)[b.bucket] || b.bucket,
                  balance: dual(b.balance, rate),
                  count: b.count,
                }))}
              />
            </div>
          </div>
        )}

        {tab === "profitability" && (
          <div className="space-y-4">
            <div className="sige-card p-4">
              <h3 className="font-bold mb-3">Margen por producto</h3>
              <DataTable
                columns={[
                  { key: "sku", label: "SKU" },
                  { key: "revenue", label: "Ingreso" },
                  { key: "cost", label: "Costo" },
                  { key: "margin", label: "Margen" },
                  { key: "pct", label: "%" },
                ]}
                rows={margin.map((r: any) => ({
                  sku: r.sku || r.product || "—",
                  revenue: dual(r.revenue || r.sales, rate),
                  cost: dual(r.cost, rate),
                  margin: dual(r.margin || r.margin_amount, rate),
                  pct: r.margin_percent || r.margin_pct || "—",
                }))}
              />
            </div>
            <div className="sige-card p-4">
              <h3 className="font-bold mb-3">Detalle de utilidad bruta</h3>
              <DataTable
                columns={[
                  { key: "sale", label: "Venta" },
                  { key: "sku", label: "SKU" },
                  { key: "qty", label: "Cant." },
                  { key: "revenue", label: "Ingreso" },
                  { key: "cost", label: "Costo" },
                  { key: "margin", label: "Margen" },
                ]}
                rows={profitDetail.map((r: any) => ({
                  sale: r.sale_number || r.sale || "—",
                  sku: r.sku || "—",
                  qty: r.quantity || r.qty || "—",
                  revenue: dual(r.revenue || r.line_total, rate),
                  cost: dual(r.cost || r.line_cost, rate),
                  margin: dual(r.margin || r.margin_amount, rate),
                }))}
              />
            </div>
          </div>
        )}

      </div>
    </>
  );
}
