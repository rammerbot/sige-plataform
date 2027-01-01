"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";

type PlanFeature = {
  id?: string;
  key: string;
  value: string;
  description?: string;
};

type PublicPlan = {
  id: string;
  code: string;
  name: string;
  description?: string;
  price_monthly?: string | number;
  price_yearly?: string | number;
  currency?: string;
  is_public?: boolean;
  is_active?: boolean;
  sort_order?: number;
  features?: PlanFeature[];
};

/** Etiquetas legibles para características conocidas del plan. */
const FEATURE_LABELS: Record<string, string> = {
  max_companies: "Empresas",
  max_branches: "Sucursales",
  max_warehouses: "Almacenes",
  max_users: "Usuarios",
  max_cash_registers: "Cajas",
  max_fiscal_docs_month: "Docs. fiscales / mes",
  feature_pos: "Punto de venta (POS)",
  feature_production: "Producción",
  feature_reports: "Reportes avanzados",
  feature_api: "Acceso API",
  feature_marketing: "Marketing y cupones",
  feature_integrations: "Integraciones",
  feature_commissions: "Comisiones",
  feature_multi_company: "Multi-empresa",
  feature_fiscal_invoicing: "Facturación fiscal",
  feature_non_fiscal_ticket: "Ticket no fiscal",
  feature_credit_debit_notes: "Notas de crédito / débito",
  feature_digital_emission: "Emisión digital",
};

function isTruthy(v: string | undefined | null) {
  return ["1", "true", "yes", "si", "sí", "on"].includes(String(v || "").toLowerCase());
}

function formatPrice(currency: string | undefined, value: string | number | undefined) {
  const cur = currency || "USD";
  const n = Number(value ?? 0);
  if (Number.isNaN(n)) return `${cur} ${value ?? "0"}`;
  return `${cur} ${n.toLocaleString("es-VE", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
}

/** Convierte features a lista de beneficios legibles para la tarjeta. */
function buildBenefits(plan: PublicPlan): string[] {
  const feats = plan.features || [];
  const byKey = Object.fromEntries(feats.map((f) => [f.key, f.value]));
  const benefits: string[] = [];

  const limits: { key: string; suffix: string }[] = [
    { key: "max_users", suffix: "usuarios" },
    { key: "max_companies", suffix: "empresas" },
    { key: "max_branches", suffix: "sucursales" },
    { key: "max_warehouses", suffix: "almacenes" },
    { key: "max_cash_registers", suffix: "cajas" },
  ];
  for (const { key, suffix } of limits) {
    const raw = byKey[key];
    if (raw == null || raw === "") continue;
    const n = Number(raw);
    if (!Number.isNaN(n) && n > 0) {
      benefits.push(`Hasta ${n} ${suffix}`);
    } else if (raw === "0") {
      benefits.push(`${suffix.charAt(0).toUpperCase() + suffix.slice(1)} ilimitados`);
    }
  }

  const modules = [
    "feature_pos",
    "feature_fiscal_invoicing",
    "feature_digital_emission",
    "feature_production",
    "feature_reports",
    "feature_api",
    "feature_marketing",
    "feature_integrations",
    "feature_commissions",
    "feature_multi_company",
    "feature_credit_debit_notes",
    "feature_non_fiscal_ticket",
  ];
  for (const key of modules) {
    if (isTruthy(byKey[key])) {
      benefits.push(FEATURE_LABELS[key] || key);
    }
  }

  // Cualquier otra feature true/número no listada
  for (const f of feats) {
    if (FEATURE_LABELS[f.key] || f.key.startsWith("max_")) continue;
    if (isTruthy(f.value)) {
      benefits.push(f.description || f.key.replace(/_/g, " "));
    }
  }

  return benefits;
}

const PREVIEW_LIMIT = 4;

export default function Home() {
  const [plans, setPlans] = useState<PublicPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<PublicPlan | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .get("/public/plans/")
      .then((r) => {
        if (cancelled) return;
        const data = Array.isArray(r.data) ? r.data : r.data?.results || [];
        setPlans(data as PublicPlan[]);
        setError(null);
      })
      .catch(() => {
        if (!cancelled) {
          setPlans([]);
          setError(null); // silencioso: la landing sigue usable sin planes
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selected) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelected(null);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
    };
  }, [selected]);

  const sortedPlans = useMemo(
    () =>
      [...plans].sort(
        (a, b) => Number(a.sort_order ?? 0) - Number(b.sort_order ?? 0) || a.name.localeCompare(b.name)
      ),
    [plans]
  );

  return (
    <main className="min-h-screen flex flex-col items-center justify-center bg-white text-[#20272B]">
      <div className="text-center space-y-6 max-w-5xl px-6 w-full">
        <div className="max-w-2xl mx-auto space-y-6">
        <img
          src="/logo-medium.png"
          alt="SIGE by RammerBot"
          className="mx-auto h-24 w-auto object-contain mb-2"
        />
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-orange-50 text-[#EF7522] text-sm font-medium">
          <span className="w-2 h-2 rounded-full bg-[#EF7522]" />
          SIGE · RammerBot
        </div>
        <h1 className="text-4xl md:text-5xl font-bold tracking-tight">
          Sistema Integral de{" "}
          <span className="text-[#EF7522]">Gestión Empresarial</span>
        </h1>
        <p className="text-lg text-gray-600">
          Plataforma SaaS multiempresa y multisucursal para controlar inventario,
          ventas, finanzas y operaciones desde un solo lugar.
        </p>
        <div className="flex flex-col sm:flex-row gap-3 justify-center pt-4">
          <Link
            href="/login"
            className="inline-flex items-center justify-center px-6 py-3 rounded-lg bg-[#EF7522] text-white font-medium hover:bg-[#d9651a] transition"
          >
            Ingresar al sistema
          </Link>
        </div>
        </div>

        {/* —— Planes públicos (debajo del botón) —— */}
        <section className="pt-10 pb-2 text-left" aria-label="Planes disponibles">
          {!loading && sortedPlans.length > 0 && (
            <>
              <div className="text-center mb-5">
                <h2 className="text-lg font-semibold text-[#20272B]">Planes disponibles</h2>
                <p className="text-sm text-gray-500 mt-1">
                  Elige el que mejor se adapte a tu operación. Haz clic para ver el detalle.
                </p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 max-w-4xl mx-auto">
                {sortedPlans.map((plan) => {
                  const benefits = buildBenefits(plan);
                  const preview = benefits.slice(0, PREVIEW_LIMIT);
                  const extra = Math.max(0, benefits.length - PREVIEW_LIMIT);
                  return (
                    <button
                      key={plan.id}
                      type="button"
                      onClick={() => setSelected(plan)}
                      className="group text-left rounded-xl border border-gray-100 bg-white shadow-md hover:shadow-lg hover:border-orange-200 transition p-5 focus:outline-none focus:ring-2 focus:ring-[#EF7522]/40"
                    >
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <h3 className="text-base font-bold text-[#20272B] group-hover:text-[#EF7522] transition">
                          {plan.name}
                        </h3>
                        <span className="shrink-0 text-[10px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full bg-orange-50 text-[#EF7522]">
                          {plan.code}
                        </span>
                      </div>
                      <div className="mb-3">
                        <span className="text-2xl font-bold text-[#EF7522]">
                          {formatPrice(plan.currency, plan.price_monthly)}
                        </span>
                        <span className="text-xs text-gray-400 ml-1">/ mes</span>
                        {Number(plan.price_yearly) > 0 && (
                          <div className="text-xs text-gray-400 mt-0.5">
                            o {formatPrice(plan.currency, plan.price_yearly)} / año
                          </div>
                        )}
                      </div>
                      {plan.description ? (
                        <p className="text-xs text-gray-500 mb-3 line-clamp-2">{plan.description}</p>
                      ) : null}
                      <ul className="space-y-1.5">
                        {preview.map((b) => (
                          <li key={b} className="flex items-start gap-2 text-sm text-gray-700">
                            <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[#EF7522] shrink-0" />
                            <span className="line-clamp-1">{b}</span>
                          </li>
                        ))}
                        {extra > 0 && (
                          <li className="text-xs font-medium text-[#EF7522] pt-1">
                            +{extra} beneficio{extra === 1 ? "" : "s"} más…
                          </li>
                        )}
                        {benefits.length === 0 && (
                          <li className="text-xs text-gray-400 italic">Ver detalle del plan</li>
                        )}
                      </ul>
                    </button>
                  );
                })}
              </div>
            </>
          )}
          {loading && (
            <div className="text-center text-sm text-gray-400 py-4">Cargando planes…</div>
          )}
          {!loading && error && (
            <div className="text-center text-sm text-gray-400 py-2">{error}</div>
          )}
        </section>

        <p className="text-sm text-gray-400 pt-8">
          v0.9 · Frontend operativo · © 2026 RammerBot
        </p>
      </div>

      {/* Modal detalle con efecto zoom */}
      {selected && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="plan-detail-title"
        >
          <div
            className="absolute inset-0 bg-black/45 backdrop-blur-[2px] animate-[fadeIn_0.2s_ease-out]"
            onClick={() => setSelected(null)}
          />
          <div
            className="relative w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl border border-gray-100 p-6 sm:p-8 origin-center animate-[planZoom_0.25s_ease-out]"
            style={{
              animation: "planZoom 0.25s ease-out",
            }}
          >
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="absolute top-3 right-3 h-9 w-9 rounded-full text-gray-400 hover:text-[#20272B] hover:bg-gray-100 transition flex items-center justify-center text-xl leading-none"
              aria-label="Cerrar"
            >
              ×
            </button>

            <div className="pr-8">
              <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-orange-50 text-[#EF7522] text-xs font-semibold mb-3">
                {selected.code}
              </div>
              <h2 id="plan-detail-title" className="text-2xl font-bold text-[#20272B]">
                {selected.name}
              </h2>
              {selected.description && (
                <p className="text-sm text-gray-600 mt-2 whitespace-pre-wrap">{selected.description}</p>
              )}
            </div>

            <div className="mt-5 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-orange-50 border border-orange-100 p-3">
                <div className="text-[11px] uppercase tracking-wide text-gray-500">Mensual</div>
                <div className="text-xl font-bold text-[#EF7522]">
                  {formatPrice(selected.currency, selected.price_monthly)}
                </div>
              </div>
              <div className="rounded-xl bg-gray-50 border border-gray-100 p-3">
                <div className="text-[11px] uppercase tracking-wide text-gray-500">Anual</div>
                <div className="text-xl font-bold text-[#20272B]">
                  {formatPrice(selected.currency, selected.price_yearly)}
                </div>
              </div>
            </div>

            <div className="mt-6">
              <h3 className="text-sm font-semibold text-[#20272B] mb-3">Beneficios incluidos</h3>
              <ul className="space-y-2">
                {buildBenefits(selected).length === 0 && (
                  <li className="text-sm text-gray-400 italic">Sin beneficios configurados aún.</li>
                )}
                {buildBenefits(selected).map((b) => (
                  <li key={b} className="flex items-start gap-2.5 text-sm text-gray-700">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-orange-50 text-[#EF7522] text-xs font-bold">
                      ✓
                    </span>
                    <span>{b}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 flex flex-col sm:flex-row gap-2">
              <Link
                href="/login"
                className="inline-flex flex-1 items-center justify-center px-5 py-2.5 rounded-lg bg-[#EF7522] text-white text-sm font-medium hover:bg-[#d9651a] transition"
              >
                Ingresar al sistema
              </Link>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="inline-flex flex-1 items-center justify-center px-5 py-2.5 rounded-lg border border-gray-200 text-sm font-medium text-gray-700 hover:bg-gray-50 transition"
              >
                Cerrar
              </button>
            </div>
          </div>
        </div>
      )}

      <style jsx global>{`
        @keyframes planZoom {
          from {
            opacity: 0;
            transform: scale(0.92);
          }
          to {
            opacity: 1;
            transform: scale(1);
          }
        }
        @keyframes fadeIn {
          from {
            opacity: 0;
          }
          to {
            opacity: 1;
          }
        }
      `}</style>
    </main>
  );
}
