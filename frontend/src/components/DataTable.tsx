"use client";

import { ReactNode } from "react";

export type DataTableColumn<T extends Record<string, unknown> = Record<string, unknown>> = {
  key: string;
  label: string;
  render?: (row: T) => ReactNode;
};

/**
 * Lista en tarjetas (mismo estilo que Empresas del panel de plataforma).
 * Mantiene la API de columns/rows para no romper pantallas existentes.
 */
export function DataTable<T extends Record<string, unknown> = Record<string, unknown>>({
  columns,
  rows,
  empty = "Sin datos",
  onRowClick,
}: {
  columns: DataTableColumn<T>[];
  rows: T[];
  empty?: string;
  onRowClick?: (row: T) => void;
}) {
  if (!rows.length) {
    return (
      <div className="bg-white rounded-xl border border-gray-100 shadow-md text-center text-sm text-gray-400 py-12">
        {empty}
      </div>
    );
  }

  const titleCol = columns[0];
  const rest = columns.slice(1);

  return (
    <div className="space-y-3">
      {rows.map((row, i) => {
        const titleContent = titleCol?.render
          ? titleCol.render(row)
          : String(row[titleCol?.key ?? ""] ?? "—");
        return (
          <div
            key={String(row.id ?? i)}
            className={`bg-white rounded-xl border border-gray-100 shadow-md hover:shadow-lg transition p-4 ${
              onRowClick ? "cursor-pointer" : ""
            }`}
            onClick={() => onRowClick?.(row)}
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3 flex-wrap">
                  <h3 className="text-base md:text-lg font-bold text-[#20272B] truncate">
                    {titleContent}
                  </h3>
                </div>
                {rest.length > 0 && (
                  <div className="mt-2 grid grid-cols-2 md:grid-cols-4 gap-2 text-sm text-gray-600">
                    {rest.map((c) => {
                      let content: ReactNode;
                      if (c.render) content = c.render(row);
                      else {
                        const val = row[c.key];
                        if (val === null || val === undefined) content = "—";
                        else content = String(val);
                      }
                      return (
                        <div key={c.key} className="min-w-0">
                          <span className="font-medium text-gray-400">{c.label}:</span>{" "}
                          <span className="break-words">{content}</span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
