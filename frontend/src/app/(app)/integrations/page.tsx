"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createConnector,
  fetchConnectors,
  fetchWebhookDeliveries,
  testConnector,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function IntegrationsPage() {
  const { companyId } = useAuth();
  const [connectors, setConnectors] = useState<Record<string, unknown>[]>([]);
  const [deliveries, setDeliveries] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [name, setName] = useState("");
  const [provider, setProvider] = useState("webhook");
  const [url, setUrl] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchConnectors(), fetchWebhookDeliveries()])
      .then(([c, d]) => {
        setConnectors(
          (c as Record<string, unknown>[]).map((x) => ({
            id: x.id,
            name: x.name,
            provider: x.provider,
            status: x.status,
            test: x.last_test_ok == null ? "—" : x.last_test_ok ? "OK" : "FAIL",
            error: x.last_error || "—",
          }))
        );
        setDeliveries(
          (d as Record<string, unknown>[]).map((x) => ({
            id: x.id,
            event: x.event,
            success: x.success ? "Sí" : "No",
            status: x.response_status,
            at: x.created_at,
          }))
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onCreate = async () => {
    if (!name.trim()) {
      await swal.error("Nombre requerido");
      return;
    }
    setBusy(true);
    try {
      const config: Record<string, string> = {};
      if (url.trim()) config.url = url.trim();
      await createConnector({
        name: name.trim(),
        provider,
        config,
      });
      await swal.toast("Conector creado", "success");
      setName("");
      setUrl("");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onTest = async (id: string) => {
    setBusy(true);
    try {
      const res = await testConnector(id);
      if (res.ok) await swal.success("Prueba OK");
      else await swal.error("Prueba fallida", String(res.error || ""));
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Integraciones" />
      <div className="p-6 space-y-6 max-w-4xl">
        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Nuevo conector</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="sige-label">Nombre</label>
              <input className="sige-input font-semibold" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="sige-label">Proveedor</label>
              <select className="sige-input font-semibold" value={provider} onChange={(e) => setProvider(e.target.value)}>
                <option value="webhook">Webhook genérico</option>
                <option value="email">Correo SMTP</option>
                <option value="whatsapp">WhatsApp Business</option>
                <option value="payment">Pasarela de pago</option>
                <option value="accounting">Contabilidad</option>
                <option value="custom">Personalizado</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="sige-label">URL / endpoint (config)</label>
              <input
                className="sige-input font-mono text-sm"
                placeholder="https://..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </div>
          </div>
          <button type="button" disabled={busy} onClick={onCreate} className="sige-btn-primary">
            Guardar conector
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div>
              <h3 className="sige-title text-sm mb-2">Conectores</h3>
              <DataTable
                columns={[
                  { key: "name", label: "Nombre" },
                  { key: "provider", label: "Proveedor" },
                  { key: "status", label: "Estado" },
                  { key: "test", label: "Última prueba" },
                ]}
                rows={connectors}
                empty="Sin conectores"
                onRowClick={(row) => onTest(String(row.id))}
              />
              <p className="text-xs font-medium text-gray-400 mt-2">Clic en un conector para ejecutar prueba.</p>
            </div>
            <div>
              <h3 className="sige-title text-sm mb-2">Entregas webhook</h3>
              <DataTable
                columns={[
                  { key: "at", label: "Fecha" },
                  { key: "event", label: "Evento" },
                  { key: "success", label: "OK" },
                  { key: "status", label: "HTTP" },
                ]}
                rows={deliveries}
                empty="Sin entregas"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
