"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchStockBalances, fetchWarehouses, fetchProducts } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function InventoryPage() {
  const { companyId, branchId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [warehouse, setWarehouse] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showZero, setShowZero] = useState(true);
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (!companyId) return;
    fetchWarehouses(branchId ? { branch: branchId } : undefined)
      .then((w) => {
        const list = (w as Record<string, unknown>[]) || [];
        setWarehouses(list);
        if (!warehouse && list[0]) setWarehouse(String(list[0].id));
      })
      .catch(() => setWarehouses([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, branchId]);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const balParams: Record<string, string> = {};
    if (warehouse) balParams.warehouse = warehouse;
    const prodParams: Record<string, string> = {};
    if (search.trim()) prodParams.search = search.trim();

    Promise.all([
      fetchStockBalances(balParams).catch(() => []),
      fetchProducts(prodParams).catch(() => []),
    ])
      .then(([balances, products]) => {
        const bals = (balances as Record<string, unknown>[]) || [];
        const prods = (products as Record<string, unknown>[]) || [];
        const byProduct = new Map<string, Record<string, unknown>>();

        for (const b of bals) {
          const pid = String(b.product || "");
          if (!pid) continue;
          // Si hay varios almacenes y no filtramos, acumular on_hand
          const prev = byProduct.get(pid);
          if (prev && !warehouse) {
            const oh =
              (parseFloat(String(prev.on_hand || 0)) || 0) +
              (parseFloat(String(b.quantity_on_hand || 0)) || 0);
            const res =
              (parseFloat(String(prev.reserved || 0)) || 0) +
              (parseFloat(String(b.quantity_reserved || 0)) || 0);
            byProduct.set(pid, {
              ...prev,
              on_hand: oh,
              reserved: res,
              available: oh - res,
              warehouse: "Varios",
            });
          } else {
            byProduct.set(pid, {
              id: pid,
              sku: b.product_sku || "—",
              name: b.product_name || "—",
              warehouse: b.warehouse_code || "—",
              on_hand: b.quantity_on_hand ?? 0,
              reserved: b.quantity_reserved ?? 0,
              available: b.quantity_available ?? b.quantity_on_hand ?? 0,
              avg_cost: b.avg_cost ?? "—",
              has_balance: true,
            });
          }
        }

        // Productos sin movimiento de inventario → existencia 0
        for (const p of prods) {
          const pid = String(p.id);
          if (byProduct.has(pid)) continue;
          if (p.track_inventory === false) continue;
          byProduct.set(pid, {
            id: pid,
            sku: p.sku || "—",
            name: p.name || "—",
            warehouse: warehouse
              ? warehouses.find((w) => String(w.id) === warehouse)?.code || "—"
              : "—",
            on_hand: 0,
            reserved: 0,
            available: 0,
            avg_cost: p.cost ?? "—",
            has_balance: false,
          });
        }

        let list = Array.from(byProduct.values());
        if (!showZero) {
          list = list.filter(
            (r) => (parseFloat(String(r.on_hand || 0)) || 0) > 0
          );
        }
        if (search.trim()) {
          const q = search.trim().toLowerCase();
          list = list.filter(
            (r) =>
              String(r.sku).toLowerCase().includes(q) ||
              String(r.name).toLowerCase().includes(q)
          );
        }
        list.sort((a, b) => String(a.sku).localeCompare(String(b.sku)));
        setRows(list);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, warehouse, showZero]);

  return (
    <>
      <TopBar title="Inventario · Existencias" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Existencias</h2>
            <p className="sige-muted mt-0.5">
              Productos del catálogo con saldo en almacén (0 si aún no hubo movimientos).
            </p>
          </div>
        </div>
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver existencias.</Alert>
        )}
        <div className="sige-toolbar">
          <div className="flex flex-wrap gap-2 items-center">
            <select
              className="sige-input !w-auto font-semibold"
              value={warehouse}
              onChange={(e) => setWarehouse(e.target.value)}
            >
              <option value="">Todos los almacenes</option>
              {warehouses.map((w) => (
                <option key={String(w.id)} value={String(w.id)}>
                  {String(w.code || w.name)}
                </option>
              ))}
            </select>
            <input
              className="sige-input !w-auto min-w-[10rem] font-semibold"
              placeholder="Buscar SKU / nombre"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
            <label className="flex items-center gap-2 text-sm font-semibold text-gray-600">
              <input
                type="checkbox"
                checked={showZero}
                onChange={(e) => setShowZero(e.target.checked)}
              />
              Mostrar en cero
            </label>
            <button type="button" className="sige-btn-ghost" onClick={load}>
              Actualizar
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href="/inventory/kardex" className="sige-btn-ghost text-sm">
              Kardex
            </Link>
            <Link href="/inventory/transfers" className="sige-btn-ghost text-sm">
              Transferencias
            </Link>
            <Link href="/inventory/counts" className="sige-btn-ghost text-sm">
              Conteo
            </Link>
            <Link href="/catalog/products" className="sige-btn-primary text-sm">
              Productos
            </Link>
          </div>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState label="Cargando existencias…" />
        ) : (
          <EntityCardList
            empty={
              companyId
                ? "Sin productos en catálogo. Crea productos y luego compras/ajustes para stock."
                : "Selecciona empresa"
            }
            items={rows.map((r) => ({
              id: String(r.id || r.sku),
              title: String(r.name),
              badge: (
                <StatusBadge
                  tone={
                    (parseFloat(String(r.available || 0)) || 0) > 0
                      ? "success"
                      : "neutral"
                  }
                >
                  Disp. {String(r.available)}
                </StatusBadge>
              ),
              fields: [
                { label: "SKU", value: String(r.sku) },
                { label: "Almacén", value: String(r.warehouse) },
                { label: "En mano", value: String(r.on_hand) },
                { label: "Reservado", value: String(r.reserved) },
                { label: "Costo prom.", value: String(r.avg_cost) },
              ],
            }))}
          />
        )}
      </div>
    </>
  );
}
