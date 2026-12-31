"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { LoadingState } from "@/components/ui/PageState";
import {
  createCreditNote,
  createDebitNote,
  fetchFiscalDocument,
  fiscalDocumentPdfUrl,
  issueFiscalDocument,
  markFiscalContingency,
} from "@/lib/api";
import { downloadAuthenticated } from "@/lib/download";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

function fmt(n: unknown) {
  const v = parseFloat(String(n ?? 0));
  if (Number.isNaN(v)) return "—";
  return v.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

export default function FiscalDocumentDetailPage() {
  const { id } = useParams();
  const docId = String(id || "");
  const router = useRouter();
  const [doc, setDoc] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    if (!docId) return;
    setLoading(true);
    fetchFiscalDocument(docId)
      .then(setDoc)
      .catch(async (e) => swal.error("Error", getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [docId]);

  useEffect(() => {
    load();
  }, [load]);

  const onIssue = async () => {
    const ok = await swal.confirm(
      "Emitir documento fiscal",
      "Asignará número/control e inmutabilizará el documento.",
      "Emitir"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await issueFiscalDocument(docId);
      await swal.success("Documento emitido");
      load();
    } catch (e) {
      await swal.error("Emisión fallida", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onCreditNote = async () => {
    const ok = await swal.confirm(
      "Nota de crédito",
      "Se emitirá NC con las líneas del documento original (formato legal). El original no se altera.",
      "Crear NC"
    );
    if (!ok) return;
    const reason =
      window.prompt("Motivo de la nota de crédito (auditoría):", "Devolución / anulación / descuento") ||
      "Nota de crédito";
    setBusy(true);
    try {
      const nc = await createCreditNote(docId, { reason });
      await swal.success("Nota de crédito emitida", String(nc.number || nc.id));
      if (nc.id) router.push(`/fiscal/${nc.id}`);
      else load();
    } catch (e) {
      await swal.error("Error NC", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDebitNote = async () => {
    const ok = await swal.confirm(
      "Nota de débito",
      "Se emitirá ND referenciada a este documento (ajuste a favor del emisor).",
      "Crear ND"
    );
    if (!ok) return;
    const reason =
      window.prompt("Motivo de la nota de débito (auditoría):", "Ajuste de precio / cargo adicional") ||
      "Nota de débito";
    setBusy(true);
    try {
      const nd = await createDebitNote(docId, { reason });
      await swal.success("Nota de débito emitida", String(nd.number || nd.id));
      if (nd.id) router.push(`/fiscal/${nd.id}`);
      else load();
    } catch (e) {
      await swal.error("Error ND", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onContingency = async () => {
    const reason = "Contingencia operativa";
    const ok = await swal.confirm("Marcar contingencia", reason, "Continuar");
    if (!ok) return;
    setBusy(true);
    try {
      await markFiscalContingency(docId, reason);
      await swal.toast("Marcado", "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onPdf = async () => {
    try {
      await downloadAuthenticated(fiscalDocumentPdfUrl(docId), `fiscal-${doc?.number || docId}.pdf`);
    } catch (e) {
      await swal.error("PDF", getErrorMessage(e));
    }
  };

  if (loading) {
    return (
      <>
        <TopBar title="Documento fiscal" />
        <div className="p-6"><LoadingState /></div>
      </>
    );
  }
  if (!doc) {
    return (
      <>
        <TopBar title="Documento fiscal" />
        <div className="p-6 text-sm text-red-600 font-medium">No encontrado</div>
      </>
    );
  }

  const status = String(doc.status || "");
  const cur = String(doc.currency || "USD");
  const er = parseFloat(String(doc.exchange_rate || 1)) || 1;
  const total = parseFloat(String(doc.total || 0)) || 0;
  const usd = cur === "USD" ? total : total / er;
  const ves = cur === "VES" ? total : total * er;
  const lines = (doc.lines as Record<string, unknown>[]) || [];
  const events = (doc.events as Record<string, unknown>[]) || [];

  return (
    <>
      <TopBar title={`Fiscal ${doc.number || ""}`} />
      <div className="p-6 max-w-3xl space-y-4">
        <button type="button" onClick={() => window.print()} className="px-3 py-1.5 text-sm font-medium border rounded-lg hover:bg-gray-50 mr-2">Imprimir</button>
        <button type="button" className="text-sm font-semibold text-gray-500" onClick={() => router.push("/fiscal")}>
          ← Documentos
        </button>

        <div className="sige-card p-5 grid grid-cols-2 sm:grid-cols-3 gap-3">
          <div>
            <div className="sige-label">Estado</div>
            <div className="font-bold">{status}</div>
          </div>
          <div>
            <div className="sige-label">Tipo</div>
            <div className="font-bold text-sm">{String(doc.document_type)}</div>
          </div>
          <div>
            <div className="sige-label">Control</div>
            <div className="font-bold text-sm">{String(doc.control_number || "—")}</div>
          </div>
          <div className="sm:col-span-2">
            <div className="sige-label">Cliente</div>
            <div className="font-bold text-sm">
              {String(doc.customer_name || "—")} · {String(doc.customer_tax_id || "")}
            </div>
          </div>
          <div>
            <div className="sige-label">Tasa</div>
            <div className="font-bold">{fmt(er)}</div>
          </div>
          <div>
            <div className="sige-label">Total USD</div>
            <div className="font-bold text-[#EF7522]">${fmt(usd)}</div>
          </div>
          <div>
            <div className="sige-label">Total Bs</div>
            <div className="font-bold">Bs {fmt(ves)}</div>
          </div>
          <div>
            <div className="sige-label">IVA / Impuestos</div>
            <div className="font-bold text-sm">{fmt(doc.tax_total)}</div>
          </div>
          <div className="sm:col-span-3">
            <div className="sige-label">RIF emisor · receptor</div>
            <div className="font-bold text-sm">
              {String(doc.issuer_tax_id || "—")} → {String(doc.customer_tax_id || "—")}
            </div>
          </div>
          {doc.related_document ? (
            <div className="sm:col-span-3">
              <div className="sige-label">Documento relacionado (auditoría)</div>
              <div className="font-bold text-sm">{String(doc.related_document)}</div>
            </div>
          ) : null}
        </div>

        <div className="sige-card overflow-hidden">
          <div className="sige-card-header">Líneas</div>
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50 text-left text-gray-500">
              <tr>
                <th className="px-4 py-2 font-bold">Descripción</th>
                <th className="px-4 py-2 font-bold">Cant.</th>
                <th className="px-4 py-2 font-bold">Precio</th>
                <th className="px-4 py-2 font-bold">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {lines.map((ln, i) => (
                <tr key={i}>
                  <td className="px-4 py-2 font-semibold">{String(ln.description || ln.product || "—")}</td>
                  <td className="px-4 py-2">{String(ln.quantity)}</td>
                  <td className="px-4 py-2">{fmt(ln.unit_price)}</td>
                  <td className="px-4 py-2 font-bold">{fmt(ln.line_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!!events.length && (
          <div className="sige-card p-4 space-y-1">
            <div className="sige-label">Eventos</div>
            {events.map((ev, i) => (
              <div key={i} className="text-xs font-medium text-gray-600">
                {String(ev.event_type)} · {String(ev.message || "")}
              </div>
            ))}
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          {status === "draft" && (
            <button type="button" disabled={busy} onClick={onIssue} className="sige-btn-primary">
              Emitir
            </button>
          )}
          {(status === "issued" || status === "confirmed") && (
            <>
              <button type="button" disabled={busy} onClick={onCreditNote} className="sige-btn-ghost">
                Nota de crédito
              </button>
              <button type="button" disabled={busy} onClick={onDebitNote} className="sige-btn-ghost">
                Nota de débito
              </button>
              <button type="button" disabled={busy} onClick={onContingency} className="sige-btn-ghost">
                Contingencia
              </button>
            </>
          )}
          <button type="button" onClick={onPdf} className="sige-btn-dark">
            Descargar PDF
          </button>
        </div>
      
      {/* Vista de impresión SENIAT */}
      <div className="mt-6 p-6 bg-white border rounded-lg print:shadow-none" id="seniat-print">
        <div className="text-center mb-4">
          <h1 className="text-xl font-bold">FACTURA</h1>
          <p className="text-sm text-gray-600">Documento fiscal conforme SENIAT</p>
        </div>
        <div className="grid grid-cols-2 gap-4 text-sm mb-4">
          <div>
            <p className="font-semibold">Emisor</p>
            <p>{String(doc.issuer_name || "")}</p>
            <p>RIF: {String(doc.issuer_tax_id || "")}</p>
            <p>{String(doc.issuer_address || "")}</p>
          </div>
          <div className="text-right">
            <p>N° Factura: <strong>{String(doc.number || "")}</strong></p>
            <p>N° Control: <strong>{String(doc.control_number || "—")}</strong></p>
            <p>Fecha: {doc.issued_at ? new Date(String(doc.issued_at)).toLocaleString("es-VE") : "—"}</p>
          </div>
        </div>
        <div className="border-t pt-3 mb-4">
          <p className="font-semibold">Adquirente</p>
          <p>{String(doc.customer_name || "Consumidor final")}</p>
          <p>RIF/Cédula: {String(doc.customer_tax_id || "—")}</p>
        </div>
        <table className="w-full text-sm mb-4">
          <thead className="border-b">
            <tr>
              <th className="text-left py-1">Descripción</th>
              <th className="text-right">Cant.</th>
              <th className="text-right">P. Unit.</th>
              <th className="text-right">Total</th>
            </tr>
          </thead>
          <tbody>
            {((doc.lines as any[]) || []).map((l: any, i: number) => (
              <tr key={i} className="border-b">
                <td className="py-1">{l.description}{l.is_exempt ? " (E)" : ""}</td>
                <td className="text-right">{l.quantity}</td>
                <td className="text-right">{fmt(l.unit_price)}</td>
                <td className="text-right">{fmt(l.line_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="text-right text-sm space-y-1">
          <p>Base imponible: {fmt(doc.taxable_base)} {doc.currency}</p>
          <p>IVA: {fmt(doc.tax_total)} {doc.currency}</p>
          <p className="font-bold text-base">Total: {fmt(doc.total)} {doc.currency}</p>
          {doc.currency !== "VES" && doc.exchange_rate && (
            <p className="text-xs text-gray-600">
              Equivalente Bs: {fmt(Number(doc.total) * Number(doc.exchange_rate))} 
              (Tasa: {fmt(doc.exchange_rate)})
            </p>
          )}
        </div>
        <div className="mt-6 pt-4 border-t text-xs text-gray-500">
          <p>N° de Control desde el N° {doc.control_from || "—"} hasta el N° {doc.control_to || "—"}</p>
          <p>Imprenta digital: {doc.imprenta_name || "—"} · RIF: {doc.imprenta_tax_id || "—"}</p>
          <p>Autorización: {doc.imprenta_authorization || "—"}</p>
        </div>
      </div>

      </div>
    </>
  );
}
