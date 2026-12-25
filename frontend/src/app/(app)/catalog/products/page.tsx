"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createProduct,
  fetchProducts,
  fetchUnits,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

const schema = z.object({
  sku: z.string().min(1, "SKU requerido"),
  name: z.string().min(1, "Nombre requerido"),
  product_type: z.string().default("physical"),
  unit: z.string().min(1, "Unidad requerida"),
  cost: z.string().default("0"),
  sale_price: z.string().default("0"),
  tax_rate: z.string().default("16"),
  track_inventory: z.boolean().default(true),
});

type FormData = z.infer<typeof schema>;

export default function ProductsPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [units, setUnits] = useState<{ id: string; code?: string; name?: string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [search, setSearch] = useState("");

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: {
      product_type: "physical",
      cost: "0",
      sale_price: "0",
      tax_rate: "16",
      track_inventory: true,
    },
  });

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (search.trim()) params.search = search.trim();
    Promise.all([fetchProducts(params), fetchUnits()])
      .then(([products, unitList]) => {
        setUnits(unitList as { id: string; code?: string; name?: string }[]);
        setRows(
          (products as Record<string, unknown>[]).map((p) => ({
            id: p.id,
            sku: p.sku,
            name: p.name,
            type: p.product_type,
            cost: p.cost,
            price: p.sale_price,
            unit: p.unit_code || "—",
            active: p.is_active ? "Sí" : "No",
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

  const onSubmit = async (data: FormData) => {
    setSuccess(null);
    setError(null);
    try {
      await createProduct({
        sku: data.sku,
        name: data.name,
        product_type: data.product_type,
        unit: data.unit,
        cost: data.cost,
        sale_price: data.sale_price,
        tax_rate: data.tax_rate,
        track_inventory: data.track_inventory,
      });
      await swal.toast(`Producto ${data.sku} creado`, "success");
      setShowForm(false);
      reset();
      load();
    } catch (e) {
      await swal.error("No se pudo crear el producto", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Catálogo · Productos" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para gestionar el catálogo.</Alert>
        )}
        {success && (
          <Alert variant="success" onClose={() => setSuccess(null)}>
            {success}
          </Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}

        <div className="flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
          <div className="flex gap-2 flex-1">
            <input
              className="border border-gray-200 rounded-lg px-3 py-2 text-sm flex-1 max-w-xs"
              placeholder="Buscar SKU o nombre…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
            <button
              type="button"
              onClick={load}
              className="px-3 py-2 text-sm rounded-lg border border-gray-200 hover:bg-gray-50"
            >
              Buscar
            </button>
          </div>
          <button
            type="button"
            disabled={!companyId}
            onClick={() => setShowForm((v) => !v)}
            className="px-4 py-2 text-sm rounded-lg bg-[#EF7522] text-white hover:bg-[#d9651a] disabled:opacity-50"
          >
            {showForm ? "Cerrar formulario" : "Nuevo producto"}
          </button>
        </div>

        {showForm && (
          <form
            onSubmit={handleSubmit(onSubmit)}
            className="bg-white border border-gray-100 rounded-xl p-5 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
          >
            <div>
              <label className="text-xs font-medium text-gray-600">SKU *</label>
              <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("sku")} />
              {errors.sku && <p className="text-xs text-red-500">{errors.sku.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Nombre *</label>
              <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("name")} />
              {errors.name && <p className="text-xs text-red-500">{errors.name.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Tipo</label>
              <select className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("product_type")}>
                <option value="physical">Físico</option>
                <option value="service">Servicio</option>
                <option value="non_inventoriable">No inventariable</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Unidad *</label>
              <select className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("unit")}>
                <option value="">Seleccionar…</option>
                {units.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.code || u.name || u.id}
                  </option>
                ))}
              </select>
              {errors.unit && <p className="text-xs text-red-500">{errors.unit.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Costo</label>
              <input type="number" step="0.01" className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("cost")} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Precio venta</label>
              <input type="number" step="0.01" className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("sale_price")} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">IVA %</label>
              <input type="number" step="0.01" className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("tax_rate")} />
            </div>
            <div className="flex items-end">
              <label className="flex items-center gap-2 text-sm text-gray-700">
                <input type="checkbox" {...register("track_inventory")} />
                Controla inventario
              </label>
            </div>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
              <button
                type="submit"
                disabled={isSubmitting}
                className="px-5 py-2 text-sm rounded-lg bg-[#EF7522] text-white hover:bg-[#d9651a] disabled:opacity-60"
              >
                {isSubmitting ? "Guardando…" : "Guardar producto"}
              </button>
            </div>
          </form>
        )}

        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "sku", label: "SKU" },
              { key: "name", label: "Nombre" },
              { key: "type", label: "Tipo" },
              { key: "unit", label: "Unidad" },
              { key: "cost", label: "Costo" },
              { key: "price", label: "Precio" },
              { key: "active", label: "Activo" },
            ]}
            rows={rows}
            empty={companyId ? "No hay productos" : "Selecciona una empresa"}
          />
        )}
      </div>
    </>
  );
}
