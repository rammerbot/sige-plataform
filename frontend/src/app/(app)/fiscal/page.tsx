"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { PlanBanner } from "@/components/PlanBanner";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createFiscalFromSale,
  fetchBcvRate,
  fetchDocumentSeries,
  fetchFiscalDocuments,
  fetchEmissionProviders,
  createEmissionProvider,
  updateEmissionProvider,
  fetchSales,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

function fmtMoney(n: unknown) {
  const v = parseFloat(String(n ?? 0));
  if (Number.isNaN(v)) return "—";
  return v.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function FiscalPage() {
  const { companyId } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [series, setSeries] = useState<Record<string, unknown>[]>([]);
  const [sales, setSales] = useState<Record<string, unknown>[]>([]);
  const [seriesId, setSeriesId] = useState("");
  const [saleId, setSaleId] = useState("");
  const [rate, setRate] = useState(36.5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<Record<string, unknown>[]>([]);
  const [showProviderForm, setShowProviderForm] = useState(false);
  const [editingProvider, setEditingProvider] = useState<Record<string, unknown> | null>(null);
  const [provCode, setProvCode] = useState("");
  const [provName, setProvName] = useState("");
  const [provType, setProvType] = useState("manual");
  const [provEndpoint, setProvEndpoint] = useState("");
  const [provApiKey, setProvApiKey] = useState("");
  const [provDefault, setProvDefault] = useState(false);
  const [status, setStatus] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (status) params.status = status;
    Promise.all([
      fetchFiscalDocuments(params),
      fetchDocumentSeries(),
      fetchSales({ status: "confirmed" }),
      fetchEmissionProviders(),
      fetchBcvRate(false).catch(() => ({ rate: "36.5" })),
    ])
      .then(([docs, ser, sal, prov, bcv]) => {
        const r = parseFloat(String((bcv as { rate?: string }).rate || "36.5")) || 36.5;
        setRate(r);
        setProviders(prov as Record<string, unknown>[]);
        setSeries(ser as Record<string, unknown>[]);
        if (!seriesId && (ser as Record<string, unknown>[])[0]) {
          setSeriesId(String((ser as Record<string, unknown>[])[0].id));
        }
        setSales(
          (sal as Record<string, unknown>[]).filter(
            (s) => String(s.status) === "confirmed" || String(s.status) === "paid" || String(s.status) === "partial"
          )
        );
        setRows(
          (docs as Record<string, unknown>[]).map((d) => {
            const total = parseFloat(String(d.total || 0)) || 0;
            const cur = String(d.currency || "USD");
            const er = parseFloat(String(d.exchange_rate || r)) || r;
            const usd = cur === "USD" ? total : total / (er || 1);
            const ves = cur === "VES" ? total : total * er;
            return {
              id: d.id,
              number: d.number,
              type: d.document_type,
              status: d.status,
              customer: d.customer_name || "—",
              total_usd: `$${fmtMoney(usd)}`,
              total_bs: `Bs ${fmtMoney(ves)}`,
              rate: er,
            };
          })
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, status]);

  const onFromSale = async () => {
    if (!saleId || !seriesId) {
      await swal.error("Selecciona venta y serie");
      return;
    }
    setBusy(true);
    try {
      const doc = await createFiscalFromSale({ sale: saleId, series: seriesId });
      await swal.success("Documento fiscal creado", String(doc.number || "borrador"));
      router.push(`/fiscal/${doc.id}`);
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };


  const openProviderForm = (p?: Record<string, unknown>) => {
    if (p) {
      setEditingProvider(p);
      setProvCode(String(p.code || ""));
      setProvName(String(p.name || ""));
      setProvType(String(p.provider_type || "manual"));
      const cfg = (p.config as Record<string, unknown>) || {};
      setProvEndpoint(String(cfg.endpoint || ""));
      setProvApiKey(String(cfg.api_key || ""));
      setProvDefault(Boolean(p.is_default));
    } else {
      setEditingProvider(null);
      setProvCode("");
      setProvName("");
      setProvType("manual");
      setProvEndpoint("");
      setProvApiKey("");
      setProvDefault(false);
    }
    setShowProviderForm(true);
  };

  const saveProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!provCode.trim() || !provName.trim()) {
      await swal.error("Código y nombre son obligatorios");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        code: provCode.trim(),
        name: provName.trim(),
        provider_type: provType,
        is_default: provDefault,
        config: {
          endpoint: provEndpoint.trim(),
          api_key: provApiKey.trim(),
          adapter: provType === "digital" && provEndpoint.toLowerCase().includes("seniat") ? "seniat" : undefined,
        },
      };
      if (editingProvider?.id) {
        await updateEmissionProvider(String(editingProvider.id), payload);
        await swal.success("Proveedor actualizado");
      } else {
        await createEmissionProvider(payload);
        await swal.success("Proveedor creado");
      }
      setShowProviderForm(false);
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <>
      <TopBar title="Fiscal · Documentos" />
      <PlanBanner />
      <div className="p-6 space-y-5 max-w-5xl">
        <div className="flex flex-wrap gap-2">
          <Link href="/fiscal/series" className="sige-btn-ghost text-sm">Series</Link>
          <Link href="/fiscal/taxes" className="sige-btn-ghost text-sm">Impuestos</Link>
        </div>

        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Emitir desde venta confirmada</h2>
          <p className="text-xs font-medium text-gray-500">
            Tasa referencia BCV/manual: <span className="font-bold text-[#20272B]">{rate}</span> Bs/USD
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="sige-label">Venta *</label>
              <select className="sige-input font-semibold" value={saleId} onChange={(e) => setSaleId(e.target.value)}>
                <option value="">—</option>
                {sales.map((s) => (
                  <option key={String(s.id)} value={String(s.id)}>
                    {String(s.number)} · {String(s.currency || "USD")} {fmtMoney(s.total)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Serie *</label>
              <select className="sige-input font-semibold" value={seriesId} onChange={(e) => setSeriesId(e.target.value)}>
                {series.map((s) => (
                  <option key={String(s.id)} value={String(s.id)}>
                    {String(s.code || s.name)} · {String(s.document_type)}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-end">
              <button type="button" disabled={busy} onClick={onFromSale} className="sige-btn-primary w-full">
                {busy ? "…" : "Crear documento fiscal"}
              </button>
            </div>
          </div>
        </div>

        <div className="flex gap-3 items-center">
          <select className="sige-input !w-auto font-semibold" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todos</option>
            <option value="draft">Borrador</option>
            <option value="issued">Emitido</option>
            <option value="voided">Anulado</option>
          </select>
          <button type="button" onClick={load} className="sige-btn-ghost">Actualizar</button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "type", label: "Tipo" },
              { key: "status", label: "Estado" },
              { key: "customer", label: "Cliente" },
              { key: "total_usd", label: "Total USD" },
              { key: "total_bs", label: "Total Bs" },
            ]}
            rows={rows}
            empty="Sin documentos fiscales"
            onRowClick={(r) => router.push(`/fiscal/${r.id}`)}
          />
        )}
      </div>
    </>
  );
}
