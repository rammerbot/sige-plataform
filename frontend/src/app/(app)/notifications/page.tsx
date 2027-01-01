"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,,
  sendTestEmail,} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { sendTestEmail } from "@/lib/api";
import { swal } from "@/lib/swal";

export default function NotificationsPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [onlyUnread, setOnlyUnread] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchNotifications()
      .then((list) => {
        let items = list as Record<string, unknown>[];
        if (onlyUnread) items = items.filter((n) => !n.is_read);
        setRows(items);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, onlyUnread]);

  const onRead = async (id: string) => {
    setBusy(true);
    try {
      await markNotificationRead(id);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onReadAll = async () => {
    setBusy(true);
    try {
      const res = await markAllNotificationsRead();
      await swal.toast(`Marcadas: ${res.marked ?? 0}`, "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Notificaciones" />
      <div className="px-6 pt-4">
        <button
          type="button"
          className="sige-btn-ghost text-sm"
          onClick={async () => {
            try {
              const r = await sendTestEmail();
              await swal.success("Prueba enviada", `Destino: ${r.to}`);
            } catch (e) {
              await swal.error("Error", getErrorMessage(e));
            }
          }}
        >
          Enviar correo de prueba
        </button>
      </div>
      <div className="p-6 space-y-4 max-w-3xl">
        <div className="flex flex-wrap gap-3 items-center justify-between">
          <label className="text-sm font-semibold flex items-center gap-2">
            <input
              type="checkbox"
              checked={onlyUnread}
              onChange={(e) => setOnlyUnread(e.target.checked)}
            />
            Solo no leídas
          </label>
          <button type="button" disabled={busy} onClick={onReadAll} className="sige-btn-primary text-sm">
            Marcar todas leídas
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <div className="space-y-2">
            {rows.map((n) => (
              <div
                key={String(n.id)}
                className={`sige-card p-4 ${n.is_read ? "opacity-70" : "border-l-4 border-l-[#EF7522]"}`}
              >
                <div className="flex justify-between gap-3 items-start">
                  <div>
                    <div className="font-bold text-sm">{String(n.title)}</div>
                    <div className="text-sm text-gray-600 font-medium mt-0.5">{String(n.body)}</div>
                    <div className="text-[11px] text-gray-400 font-medium mt-2">
                      {String(n.level || "info")} · {String(n.channel || "in_app")} ·{" "}
                      {String(n.created_at || "")}
                    </div>
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      disabled={busy}
                      className="sige-btn-ghost text-xs shrink-0"
                      onClick={() => onRead(String(n.id))}
                    >
                      Marcar leída
                    </button>
                  )}
                </div>
              </div>
            ))}
            {!rows.length && (
              <div className="sige-card p-10 text-center text-sm text-gray-400 font-medium">
                Sin notificaciones
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
