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
import { createCustomer, fetchCustomers } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

const schema = z.object({
  code: z.string().min(1, "Código requerido"),
  person_type: z.string().default("natural"),
  full_name: z.string().optional(),
  legal_name: z.string().optional(),
  tax_id: z.string().optional(),
  phone: z.string().optional(),
  email: z.string().email("Email inválido").optional().or(z.literal("")),
  credit_limit: z.string().default("0"),
  classification: z.string().default("retail"),
});

type FormData = z.infer<typeof schema>;

export default function CustomersPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [search, setSearch] = useState("");

  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: {
      person_type: "natural",
      classification: "retail",
      credit_limit: "0",
    },
  });

  const personType = watch("person_type");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (search.trim()) params.search = search.trim();
    fetchCustomers(params)
      .then((list) => {
        setRows(
          (list as Record<string, unknown>[]).map((c) => ({
            id: c.id,
            code: c.code,
            name: c.display_name || c.full_name || c.legal_name || "—",
            tax_id: c.tax_id || "—",
            phone: c.phone || "—",
            credit: c.credit_limit,
            class: c.classification,
            active: c.is_active ? "Sí" : "No",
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
    if (data.person_type === "legal" && !data.legal_name) {
      setError("Razón social requerida para persona jurídica");
      return;
    }
    if (data.person_type !== "legal" && !data.full_name) {
      setError("Nombre completo requerido");
      return;
    }
    try {
      await createCustomer({
        code: data.code,
        person_type: data.person_type,
        full_name: data.full_name || "",
        legal_name: data.legal_name || "",
        tax_id: data.tax_id || "",
        phone: data.phone || "",
        email: data.email || "",
        credit_limit: data.credit_limit || "0",
        classification: data.classification,
      });
      await swal.toast(`Cliente ${data.code} creado`, "success");
      setShowForm(false);
      reset();
      load();
    } catch (e) {
      await swal.error("No se pudo crear el cliente", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Clientes" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para gestionar clientes.</Alert>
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
              placeholder="Buscar cliente…"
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
            {showForm ? "Cerrar formulario" : "Nuevo cliente"}
          </button>
        </div>

        {showForm && (
          <form
            onSubmit={handleSubmit(onSubmit)}
            className="bg-white border border-gray-100 rounded-xl p-5 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
          >
            <div>
              <label className="text-xs font-medium text-gray-600">Código *</label>
              <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("code")} />
              {errors.code && <p className="text-xs text-red-500">{errors.code.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Tipo persona</label>
              <select className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("person_type")}>
                <option value="natural">Natural</option>
                <option value="legal">Jurídica</option>
                <option value="final">Consumidor final</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Clasificación</label>
              <select className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("classification")}>
                <option value="retail">Minorista</option>
                <option value="wholesale">Mayorista</option>
                <option value="frequent">Frecuente</option>
                <option value="vip">VIP</option>
                <option value="occasional">Ocasional</option>
              </select>
            </div>
            {personType === "legal" ? (
              <div>
                <label className="text-xs font-medium text-gray-600">Razón social *</label>
                <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("legal_name")} />
              </div>
            ) : (
              <div>
                <label className="text-xs font-medium text-gray-600">Nombre completo *</label>
                <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("full_name")} />
              </div>
            )}
            <div>
              <label className="text-xs font-medium text-gray-600">Cédula / RIF</label>
              <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("tax_id")} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Teléfono</label>
              <input className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("phone")} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Email</label>
              <input type="email" className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("email")} />
              {errors.email && <p className="text-xs text-red-500">{errors.email.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600">Límite crédito</label>
              <input type="number" step="0.01" className="mt-1 w-full border rounded-lg px-3 py-2 text-sm" {...register("credit_limit")} />
            </div>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
              <button
                type="submit"
                disabled={isSubmitting}
                className="px-5 py-2 text-sm rounded-lg bg-[#EF7522] text-white hover:bg-[#d9651a] disabled:opacity-60"
              >
                {isSubmitting ? "Guardando…" : "Guardar cliente"}
              </button>
            </div>
          </form>
        )}

        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "code", label: "Código" },
              { key: "name", label: "Nombre" },
              { key: "tax_id", label: "Doc." },
              { key: "phone", label: "Teléfono" },
              { key: "credit", label: "Crédito" },
              { key: "class", label: "Clase" },
              { key: "active", label: "Activo" },
            ]}
            rows={rows}
            empty={companyId ? "No hay clientes" : "Selecciona una empresa"}
          />
        )}
      </div>
    </>
  );
}
