"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchDocumentSeries, fetchEmissionProviders } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function FiscalSeriesPage() {
  const { companyId } = useAuth();
  const [series, setSeries] = useState<Record<string, unknown>[]>([]);
  const [providers, setProviders] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    Promise.all([fetchDocumentSeries(), fetchEmissionProviders()])
      .then(([s, p]) => {
        setSeries(s as Record<string, unknown>[]);
        setProviders(p as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  return (
    <>
      <TopBar title="Series y proveedores de emisión" />
      <div className="p-6 space-y-6 max-w-4xl">
        <Link href="/fiscal" className="text-sm font-semibold text-gray-500">← Documentos</Link>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div>
              <h2 className="sige-title text-base mb-2">Series de documentos</h2>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "document_type", label: "Tipo" },
                  { key: "prefix", label: "Prefijo" },
                  { key: "next_number", label: "Siguiente" },
                ]}
                rows={series}
                empty="Sin series (seed_demo)"
              />
            </div>
            <div>
              <h2 className="sige-title text-base mb-2">Proveedores de emisión</h2>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "provider_type", label: "Tipo" },
                  { key: "is_active", label: "Activo" },
                ]}
                rows={providers}
                empty="Sin proveedores"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
