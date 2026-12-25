"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchAuditLogs } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function AuditPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (action) params.action = action;
    if (entityType) params.entity_type = entityType;
    fetchAuditLogs(params)
      .then((list) =>
        setRows(
          (list as Record<string, unknown>[]).map((a) => ({
            id: a.id,
            at: a.created_at,
            actor: a.actor_email || a.actor || "—",
            action: a.action,
            entity: `${a.entity_type || ""} ${a.entity_id || ""}`.trim() || "—",
            message: a.message || "—",
            payload: a.payload,
          }))
        )
      )
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, action, entityType]);

  return (
    <>
      <TopBar title="Auditoría" />
      <div className="p-6 space-y-4 max-w-5xl">
        <p className="text-sm font-medium text-gray-500">
          Trazabilidad de acciones del sistema (quién / qué / cuándo) para control interno.
        </p>
        <div className="flex flex-wrap gap-3">
          <input
            className="sige-input !w-auto font-semibold"
            placeholder="Filtrar acción"
            value={action}
            onChange={(e) => setAction(e.target.value)}
          />
          <input
            className="sige-input !w-auto font-semibold"
            placeholder="Tipo entidad"
            value={entityType}
            onChange={(e) => setEntityType(e.target.value)}
          />
          <button type="button" onClick={load} className="sige-btn-ghost">
            Actualizar
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "at", label: "Fecha" },
              { key: "actor", label: "Usuario" },
              { key: "action", label: "Acción" },
              { key: "entity", label: "Entidad" },
              { key: "message", label: "Mensaje" },
            ]}
            rows={rows}
            empty="Sin registros de auditoría"
            onRowClick={(r) => setSelected(r)}
          />
        )}
        {selected && (
          <div className="sige-card p-4">
            <div className="flex justify-between mb-2">
              <h3 className="font-bold text-sm">Detalle / payload</h3>
              <button type="button" className="text-xs font-semibold" onClick={() => setSelected(null)}>
                Cerrar
              </button>
            </div>
            <pre className="text-xs bg-gray-50 p-3 rounded-lg overflow-auto max-h-60 font-mono">
              {JSON.stringify(selected.payload ?? selected, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </>
  );
}
