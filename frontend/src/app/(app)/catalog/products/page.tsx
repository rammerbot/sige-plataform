"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import {
  createProduct,
  updateProduct,
  deleteProduct,
  fetchProducts,
  fetchUnits,
  fetchCategories,
  createUnit,
  createCategory,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type FormState = {
  sku: string;
  name: string;
  product_type: string;
  unit: string;
  category: string;
  cost: string;
  sale_price: string;
  tax_rate: string;
  track_inventory: boolean;
};

const emptyForm = (): FormState => ({
  sku: "",
  name: "",
  product_type: "physical",
  unit: "",
  category: "",
  cost: "0",
  sale_price: "0",
  tax_rate: "16",
  track_inventory: true,
});

export default function ProductsPage() {
  const { companyId, hasPermission } = useAuth();
  const router = useRouter();
  const canManage = hasPermission("catalog.manage");
  const canView = hasPermission(["catalog.view", "catalog.manage"]);

  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [units, setUnits] = useState<Record<string, unknown>[]>([]);
  const [categories, setCategories] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm());
  const [busy, setBusy] = useState(false);
  // Modales rápidos: crear unidad / categoría sin salir del producto
  const [showUnitModal, setShowUnitModal] = useState(false);
  const [showCategoryModal, setShowCategoryModal] = useState(false);
  const [unitForm, setUnitForm] = useState({ code: "", name: "", symbol: "" });
  const [catForm, setCatForm] = useState({ code: "", name: "" });
  const [modalBusy, setModalBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (search.trim()) params.search = search.trim();
    Promise.all([fetchProducts(params), fetchUnits(), fetchCategories()])
      .then(([products, unitList, cats]) => {
        setUnits(unitList as Record<string, unknown>[]);
        setCategories(cats as Record<string, unknown>[]);
        setRows(products as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const openCreate = () => {
    setEditingId(null);
    const f = emptyForm();
    if (units[0]) f.unit = String(units[0].id);
    setForm(f);
    setShowForm(true);
  };

  const openEdit = (p: Record<string, unknown>) => {
    setEditingId(String(p.id));
    setForm({
      sku: String(p.sku || ""),
      name: String(p.name || ""),
      product_type: String(p.product_type || "physical"),
      unit: String(p.unit || p.unit_id || ""),
      category: String(p.category || p.category_id || ""),
      cost: String(p.cost ?? "0"),
      sale_price: String(p.sale_price ?? "0"),
      tax_rate: String(p.tax_rate ?? "16"),
      track_inventory: Boolean(p.track_inventory !== false),
    });
    setShowForm(true);
  };


  const openUnitModal = () => {
    setUnitForm({ code: "", name: "", symbol: "" });
    setShowUnitModal(true);
  };

  const openCategoryModal = () => {
    setCatForm({ code: "", name: "" });
    setShowCategoryModal(true);
  };

  const saveNewUnit = async () => {
    if (!unitForm.code.trim() || !unitForm.name.trim()) {
      await swal.error("Datos", "Código y nombre de la unidad son obligatorios.");
      return;
    }
    setModalBusy(true);
    try {
      const created = (await createUnit({
        code: unitForm.code.trim().toUpperCase(),
        name: unitForm.name.trim(),
        symbol: unitForm.symbol.trim(),
      })) as Record<string, unknown>;
      const list = (await fetchUnits()) as Record<string, unknown>[];
      setUnits(list || []);
      const id = String(created?.id || "");
      if (id) setForm((f) => ({ ...f, unit: id }));
      setShowUnitModal(false);
      await swal.toast("Unidad creada", "success");
    } catch (e) {
      await swal.error("No se creó la unidad", getErrorMessage(e));
    } finally {
      setModalBusy(false);
    }
  };

  const saveNewCategory = async () => {
    if (!catForm.name.trim()) {
      await swal.error("Datos", "El nombre de la categoría es obligatorio.");
      return;
    }
    setModalBusy(true);
    try {
      const code =
        catForm.code.trim().toUpperCase() ||
        catForm.name
          .trim()
          .toUpperCase()
          .replace(/[^A-Z0-9]+/g, "")
          .slice(0, 12) ||
        "CAT";
      const created = (await createCategory({
        code,
        name: catForm.name.trim(),
      })) as Record<string, unknown>;
      const list = (await fetchCategories()) as Record<string, unknown>[];
      setCategories(list || []);
      const id = String(created?.id || "");
      if (id) setForm((f) => ({ ...f, category: id }));
      setShowCategoryModal(false);
      await swal.toast("Categoría creada", "success");
    } catch (e) {
      await swal.error("No se creó la categoría", getErrorMessage(e));
    } finally {
      setModalBusy(false);
    }
  };

  const onSave = async () => {
    if (!form.sku.trim() || !form.name.trim() || !form.unit) {
      await swal.error("Datos", "SKU, nombre y unidad son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, unknown> = {
        sku: form.sku.trim(),
        name: form.name.trim(),
        product_type: form.product_type,
        unit: form.unit,
        cost: form.cost,
        sale_price: form.sale_price,
        tax_rate: form.tax_rate,
        track_inventory: form.track_inventory,
      };
      if (form.category) payload.category = form.category;
      if (editingId) {
        await updateProduct(editingId, payload);
        await swal.success("Producto actualizado");
      } else {
        await createProduct(payload);
        await swal.success("Producto creado");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (p: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Eliminar producto",
      `¿Eliminar ${p.sku} – ${p.name}?`,
      "Eliminar"
    );
    if (!ok) return;
    try {
      await deleteProduct(String(p.id));
      await swal.success("Producto eliminado");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };


  useEffect(() => {
    if (!canManage) {
      router.replace("/dashboard?forbidden=1");
    }
  }, [canManage, router]);

  if (!canManage) {
    return (
      <>
        <TopBar title="Acceso restringido" />
        <div className="sige-page">
          <div className="bg-white rounded-xl border border-gray-100 shadow-md p-8 text-center">
            <p className="font-bold text-lg">Sin permiso de catálogo</p>
            <p className="text-sm text-gray-500 mt-1">
              Se requiere el permiso <code className="font-mono">catalog.manage</code>.
            </p>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <TopBar title="Productos" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Productos</h2>
            <p className="sige-muted mt-0.5">Catálogo comercial: alta, edición y baja.</p>
          </div>
        </div>

        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}

        <div className="sige-toolbar">
          <div className="flex flex-wrap gap-2 items-center">
            <input
              className="sige-input !w-auto min-w-[12rem] font-semibold"
              placeholder="Buscar SKU o nombre…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
            <button type="button" className="sige-btn-ghost" onClick={load}>
              Buscar
            </button>
          </div>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nuevo producto
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState label="Cargando productos…" />
        ) : (
          <EntityCardList
            empty={companyId ? "Sin productos" : "Selecciona empresa"}
            items={rows.map((p) => ({
              id: String(p.id),
              title: String(p.name || p.sku),
              badge: (
                <StatusBadge tone={p.is_active === false ? "danger" : "success"}>
                  {p.is_active === false ? "Inactivo" : "Activo"}
                </StatusBadge>
              ),
              fields: [
                { label: "SKU", value: String(p.sku || "—") },
                { label: "Tipo", value: String(p.product_type || "—") },
                { label: "Costo", value: String(p.cost ?? "—") },
                { label: "Precio", value: String(p.sale_price ?? "—") },
                { label: "Unidad", value: String(p.unit_code || p.unit || "—") },
                { label: "IVA %", value: String(p.tax_rate ?? "—") },
              ],
              actions: (
                <>
                  <CardAction onClick={() => openEdit(p)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(p)}>
                    Eliminar
                  </CardAction>
                </>
              ),
            }))}
          />
        )}
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="bg-white rounded-xl border border-gray-100 shadow-xl w-full max-w-lg p-5 space-y-3 max-h-[90vh] overflow-y-auto">
            <h3 className="text-lg font-bold text-[#20272B]">
              {editingId ? "Editar producto" : "Nuevo producto"}
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <label className="block col-span-1">
                <span className="sige-label">SKU *</span>
                <input className="sige-input font-semibold" value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} />
              </label>
              <label className="block col-span-1">
                <span className="sige-label">Tipo</span>
                <select className="sige-input font-semibold" value={form.product_type} onChange={(e) => setForm({ ...form, product_type: e.target.value })}>
                  <option value="physical">Físico</option>
                  <option value="service">Servicio</option>
                  <option value="combo">Combo</option>
                </select>
              </label>
              <label className="block col-span-2">
                <span className="sige-label">Nombre *</span>
                <input className="sige-input font-semibold" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </label>
              <div className="block">
                <div className="flex items-center justify-between gap-2">
                  <span className="sige-label">Unidad *</span>
                  <button
                    type="button"
                    className="text-xs font-bold text-[#EF7522] hover:underline"
                    onClick={openUnitModal}
                  >
                    + Nueva unidad
                  </button>
                </div>
                <select
                  className="sige-input font-semibold"
                  value={form.unit}
                  onChange={(e) => setForm({ ...form, unit: e.target.value })}
                >
                  <option value="">— Seleccionar —</option>
                  {units.map((u) => (
                    <option key={String(u.id)} value={String(u.id)}>
                      {String(u.code || "")} — {String(u.name || u.id)}
                    </option>
                  ))}
                </select>
                {units.length === 0 && (
                  <p className="mt-1 text-[11px] text-amber-700">
                    No hay unidades. Cree una con «+ Nueva unidad».
                  </p>
                )}
              </div>
              <div className="block">
                <div className="flex items-center justify-between gap-2">
                  <span className="sige-label">Categoría</span>
                  <button
                    type="button"
                    className="text-xs font-bold text-[#EF7522] hover:underline"
                    onClick={openCategoryModal}
                  >
                    + Nueva categoría
                  </button>
                </div>
                <select
                  className="sige-input font-semibold"
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                >
                  <option value="">— Opcional —</option>
                  {categories.map((c) => (
                    <option key={String(c.id)} value={String(c.id)}>
                      {String(c.name || c.code || c.id)}
                    </option>
                  ))}
                </select>
                {categories.length === 0 && (
                  <p className="mt-1 text-[11px] text-slate-500">
                    Sin categorías. Puede crear una ahora o dejar vacío.
                  </p>
                )}
              </div>
              <label className="block">
                <span className="sige-label">Costo</span>
                <input className="sige-input font-semibold" value={form.cost} onChange={(e) => setForm({ ...form, cost: e.target.value })} />
              </label>
              <label className="block">
                <span className="sige-label">Precio venta</span>
                <input className="sige-input font-semibold" value={form.sale_price} onChange={(e) => setForm({ ...form, sale_price: e.target.value })} />
              </label>
              <label className="block">
                <span className="sige-label">IVA %</span>
                <input className="sige-input font-semibold" value={form.tax_rate} onChange={(e) => setForm({ ...form, tax_rate: e.target.value })} />
              </label>
              <label className="flex items-center gap-2 pt-6">
                <input type="checkbox" checked={form.track_inventory} onChange={(e) => setForm({ ...form, track_inventory: e.target.checked })} />
                <span className="text-sm font-semibold">Controla inventario</span>
              </label>
            </div>
            <div className="flex gap-2 pt-2">
              <button type="button" className="sige-btn-ghost flex-1" onClick={() => setShowForm(false)}>
                Cancelar
              </button>
              <button type="button" className="sige-btn-primary flex-1" disabled={busy} onClick={onSave}>
                {busy ? "Guardando…" : "Guardar"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: nueva unidad */}
      {showUnitModal && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-sm p-5 space-y-3">
            <h3 className="text-lg font-bold">Nueva unidad de medida</h3>
            <p className="text-xs text-slate-500">
              Se seleccionará automáticamente en el producto al guardar.
            </p>
            <label className="block">
              <span className="sige-label">Código *</span>
              <input
                className="sige-input font-semibold"
                value={unitForm.code}
                onChange={(e) => setUnitForm({ ...unitForm, code: e.target.value })}
                placeholder="UND, KG, LT…"
                autoFocus
              />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input
                className="sige-input font-semibold"
                value={unitForm.name}
                onChange={(e) => setUnitForm({ ...unitForm, name: e.target.value })}
                placeholder="Unidad, Kilogramo…"
              />
            </label>
            <label className="block">
              <span className="sige-label">Símbolo</span>
              <input
                className="sige-input font-semibold"
                value={unitForm.symbol}
                onChange={(e) => setUnitForm({ ...unitForm, symbol: e.target.value })}
                placeholder="u, kg, L…"
              />
            </label>
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                className="sige-btn-ghost flex-1"
                disabled={modalBusy}
                onClick={() => setShowUnitModal(false)}
              >
                Cancelar
              </button>
              <button
                type="button"
                className="sige-btn-primary flex-1"
                disabled={modalBusy}
                onClick={saveNewUnit}
              >
                {modalBusy ? "Guardando…" : "Crear unidad"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: nueva categoría */}
      {showCategoryModal && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-sm p-5 space-y-3">
            <h3 className="text-lg font-bold">Nueva categoría</h3>
            <p className="text-xs text-slate-500">
              Se seleccionará automáticamente en el producto al guardar.
            </p>
            <label className="block">
              <span className="sige-label">Código</span>
              <input
                className="sige-input font-semibold"
                value={catForm.code}
                onChange={(e) => setCatForm({ ...catForm, code: e.target.value })}
                placeholder="Opcional (se genera del nombre)"
              />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input
                className="sige-input font-semibold"
                value={catForm.name}
                onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
                placeholder="Abarrotes, Bebidas…"
                autoFocus
              />
            </label>
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                className="sige-btn-ghost flex-1"
                disabled={modalBusy}
                onClick={() => setShowCategoryModal(false)}
              >
                Cancelar
              </button>
              <button
                type="button"
                className="sige-btn-primary flex-1"
                disabled={modalBusy}
                onClick={saveNewCategory}
              >
                {modalBusy ? "Guardando…" : "Crear categoría"}
              </button>
            </div>
          </div>
        </div>
      )}

    </>
  );
}
