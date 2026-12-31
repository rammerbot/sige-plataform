"use client";

import { ReactNode } from "react";

export type EntityField = {
  label: string;
  value: ReactNode;
};

export type EntityCardItem = {
  id: string;
  title: ReactNode;
  badge?: ReactNode;
  fields?: EntityField[];
  actions?: ReactNode;
  onClick?: () => void;
};

/**
 * Lista estilo panel Empresas: tarjeta blanca, sombra, título + badge, grid de campos, acciones.
 */
export function EntityCardList({
  items,
  empty = "Sin registros",
}: {
  items: EntityCardItem[];
  empty?: string;
}) {
  if (!items.length) {
    return (
      <div className="bg-white rounded-xl border border-gray-100 shadow-md text-center text-sm text-gray-400 py-12">
        {empty}
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <div
          key={item.id}
          className={`bg-white rounded-xl border border-gray-100 shadow-md hover:shadow-lg transition p-4 ${
            item.onClick ? "cursor-pointer" : ""
          }`}
          onClick={item.onClick}
        >
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-3 flex-wrap">
                <h3 className="text-lg font-bold text-[#20272B] truncate">{item.title}</h3>
                {item.badge}
              </div>
              {item.fields && item.fields.length > 0 && (
                <div className="mt-2 grid grid-cols-2 md:grid-cols-4 gap-2 text-sm text-gray-600">
                  {item.fields.map((f, i) => (
                    <div key={i} className="min-w-0">
                      <span className="font-medium text-gray-400">{f.label}:</span>{" "}
                      <span className="break-words">{f.value ?? "—"}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            {item.actions && (
              <div
                className="flex gap-2 shrink-0 flex-wrap justify-end"
                onClick={(e) => e.stopPropagation()}
              >
                {item.actions}
              </div>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export function StatusBadge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "success" | "danger" | "warning" | "neutral" | "info";
}) {
  const cls =
    tone === "success"
      ? "bg-green-100 text-green-700"
      : tone === "danger"
        ? "bg-red-100 text-red-700"
        : tone === "warning"
          ? "bg-amber-100 text-amber-700"
          : tone === "info"
            ? "bg-blue-100 text-blue-700"
            : "bg-gray-100 text-gray-600";
  return (
    <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${cls}`}>{children}</span>
  );
}

export function CardAction({
  children,
  onClick,
  tone = "primary",
}: {
  children: ReactNode;
  onClick?: () => void;
  tone?: "primary" | "danger" | "warning" | "success" | "muted";
}) {
  const cls =
    tone === "danger"
      ? "text-red-600"
      : tone === "warning"
        ? "text-amber-600"
        : tone === "success"
          ? "text-green-600"
          : tone === "muted"
            ? "text-gray-500"
            : "text-[#EF7522]";
  return (
    <button
      type="button"
      className={`text-xs font-bold hover:underline ${cls}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
