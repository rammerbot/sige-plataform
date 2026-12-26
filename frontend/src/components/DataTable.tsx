"use client";

import { ReactNode } from "react";

export function DataTable({
  columns,
  rows,
  empty = "Sin datos",
  onRowClick,
}: {
  columns: { key: string; label: string }[];
  rows: Record<string, unknown>[];
  empty?: string;
  onRowClick?: (row: Record<string, unknown>) => void;
}) {
  if (!rows.length) {
    return (
      <div className="bg-white rounded-xl border border-gray-100 p-10 text-center text-gray-400 text-sm">
        {empty}
      </div>
    );
  }
  return (
    <div className="bg-white rounded-xl border border-gray-100 overflow-hidden shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-gray-50 text-left text-gray-500">
            <tr>
              {columns.map((c) => (
                <th key={c.key} className="px-4 py-3 font-medium whitespace-nowrap">
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {rows.map((row, i) => (
              <tr
                key={String(row.id ?? i)}
                className={
                  onRowClick
                    ? "hover:bg-orange-50/40 cursor-pointer"
                    : "hover:bg-orange-50/40"
                }
                onClick={() => onRowClick?.(row)}
              >
                {columns.map((c) => {
                  const val = row[c.key];
                  let content: ReactNode;
                  if (val === null || val === undefined) content = "—";
                  else if (typeof val === "object" && val !== null && "$$typeof" in (val as object)) {
                    content = val as ReactNode;
                  } else {
                    content = String(val);
                  }
                  return (
                    <td key={c.key} className="px-4 py-3 text-[#20272B] whitespace-nowrap">
                      {content}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
