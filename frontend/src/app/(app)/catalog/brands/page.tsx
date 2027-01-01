
"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import {
  fetchBrands,
  createBrand,
  updateBrand,
  deleteBrand,
  restoreBrand,
} from "@/lib/api";
import { swal } from "@/lib/swal";
import { getErrorMessage } from "@/lib/errors";

export default function BrandsPage() {
  const { hasPermission } = useAuth();
  const router = useRouter();
  const [items, setItems] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await fetchBrands();
      setItems(data);
      setError(null);
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const onCreate = async () => {
    if (!name.trim()) return;
    setBusy(true);
    try {
      await createBrand({ name: name.trim() });
      setName("");
      await swal.success("Marca creada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (b: Record<string, unknown>) => {
    const ok = await swal.confirm("Eliminar", `¿Eliminar marca ${b.name}?`);
    if (!ok) return;
    try {
      await deleteBrand(String(b.id));
      await swal.success("Marca eliminada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const onRestore = async (b: Record<string, unknown>) => {
    try {
      await restoreBrand(String(b.id));
      await swal.success("Marca reactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <>
      <TopBar title="Marcas" />
      <div className="p-6 space-y-4">
        <div className="flex gap-2">
          <input
            className="sige-input flex-1"
            placeholder="Nueva marca"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <button className="sige-btn-primary" onClick={onCreate} disabled={busy}>
            Crear
          </button>
        </div>
        <EntityCardList
          items={items}
          renderTitle={(b) => String(b.name || "")}
          renderSubtitle={(b) => b.is_active === false ? "Inactiva" : "Activa"}
          actions={(b) => [
            b.is_active !== false
              ? { label: "Eliminar", onClick: () => onDelete(b), variant: "danger" as const }
              : { label: "Restaurar", onClick: () => onRestore(b) },
          ]}
        />
      </div>
    </>
  );
}
