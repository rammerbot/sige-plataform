"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchSalesReturns } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function SalesReturnsPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchSalesReturns()
      .then((list) => {
        setRows(
          (list as Record<string, unknown>[]).map((r) => ({
            id: r.id,
            number: r.number,
            status: r.status,
            sale: r.sale,
            reason: r.reason,
            resolution: r.resolution,
          }))
        );
      })
      .catch(async (e) => {
        const msg = getErrorMessage(e);
        setError(msg);
        await swal.error("Error", msg);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  return (
    <>
      <TopBar title="Devoluciones de venta" />
      <div className="p-6 space-y-4">
        <div className="flex justify-between items-center">
          <p className="text-sm font-medium text-gray-500">
            Devoluciones asociadas a ventas confirmadas (Spec §11.6).
          </p>
          <Link href="/sales" className="sige-btn-ghost text-sm">
            ← Historial ventas
          </Link>
        </div>
        {loading && <LoadingState />}
        {error && <ErrorState message={error} onRetry={load} />}
        {!loading && (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "status", label: "Estado" },
              { key: "resolution", label: "Resolución" },
              { key: "reason", label: "Motivo" },
            ]}
            rows={rows}
          />
        )}
      </div>
    </>
  );
}
