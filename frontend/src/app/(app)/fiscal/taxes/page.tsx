"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchFiscalCategories, fetchTaxRates, fetchTaxes } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function FiscalTaxesPage() {
  const { companyId } = useAuth();
  const [taxes, setTaxes] = useState<Record<string, unknown>[]>([]);
  const [rates, setRates] = useState<Record<string, unknown>[]>([]);
  const [cats, setCats] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    Promise.all([fetchTaxes(), fetchTaxRates(), fetchFiscalCategories()])
      .then(([t, r, c]) => {
        setTaxes(t as Record<string, unknown>[]);
        setRates(
          (r as Record<string, unknown>[]).map((x) => ({
            ...x,
            percent: x.rate != null ? `${x.rate}%` : x.percent != null ? `${x.percent}%` : "—",
          }))
        );
        setCats(c as Record<string, unknown>[]);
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
      <TopBar title="Impuestos y categorías fiscales" />
      <div className="p-6 space-y-6 max-w-4xl">
        <Link href="/fiscal" className="text-sm font-semibold text-gray-500">← Documentos</Link>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div>
              <h2 className="sige-title text-base mb-2">Impuestos</h2>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "tax_type", label: "Tipo" },
                ]}
                rows={taxes}
                empty="Sin impuestos (seed_demo)"
              />
            </div>
            <div>
              <h2 className="sige-title text-base mb-2">Alícuotas</h2>
              <DataTable
                columns={[
                  { key: "name", label: "Nombre" },
                  { key: "percent", label: "Alícuota" },
                  { key: "is_active", label: "Activo" },
                ]}
                rows={rates}
                empty="Sin alícuotas"
              />
            </div>
            <div>
              <h2 className="sige-title text-base mb-2">Categorías fiscales</h2>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                ]}
                rows={cats}
                empty="Sin categorías"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
