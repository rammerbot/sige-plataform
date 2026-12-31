"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchSupplierInvoices } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

const PAY: Record<string, string> = {
  cash: "Contado",
  credit: "Crédito",
  partial: "Parcial",
  pending: "Pendiente",
};

export default function SupplierInvoicesPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchSupplierInvoices()
      .then((list) => setRows((list as Record<string, unknown>[]) || []))
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  return (
    <>
      <TopBar title="Facturas de compra" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Facturas de proveedor</h2>
            <p className="sige-muted mt-0.5">
              Registro fiscal de compras: stock + CxP al confirmar.
            </p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <Link href="/purchasing/invoices/new" className="sige-btn-primary">
            Registrar factura
          </Link>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin facturas de compra registradas"
            items={rows.map((inv) => ({
              id: String(inv.id),
              title: String(inv.number || "—"),
              badge: (
                <StatusBadge tone={inv.status === "posted" ? "success" : "neutral"}>
                  {String(inv.status === "posted" ? "Registrada" : inv.status)}
                </StatusBadge>
              ),
              fields: [
                { label: "Control", value: String(inv.control_number || "—") },
                { label: "Proveedor", value: String(inv.supplier_name || inv.supplier || "—") },
                { label: "Fecha", value: String(inv.issue_date || "—") },
                { label: "Total", value: `${inv.currency || "USD"} ${inv.total ?? "—"}` },
                { label: "Pago", value: PAY[String(inv.payment_status)] || String(inv.payment_status) },
                { label: "IVA", value: String(inv.tax_total ?? "—") },
              ],
            }))}
          />
        )}
        <div className="pt-2">
          <Link href="/purchasing" className="text-sm font-semibold text-gray-500">
            ← Órdenes de compra
          </Link>
        </div>
      </div>
    </>
  );
}
