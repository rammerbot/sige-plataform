"use client";

import clsx from "clsx";

type Variant = "info" | "success" | "error" | "warning";

const styles: Record<Variant, string> = {
  info: "bg-blue-50 text-blue-800 border-blue-100",
  success: "bg-emerald-50 text-emerald-800 border-emerald-100",
  error: "bg-red-50 text-red-700 border-red-100",
  warning: "bg-amber-50 text-amber-800 border-amber-100",
};

export function Alert({
  variant = "info",
  children,
  onClose,
}: {
  variant?: Variant;
  children: React.ReactNode;
  onClose?: () => void;
}) {
  return (
    <div
      className={clsx(
        "text-sm rounded-lg border px-4 py-3 flex items-start justify-between gap-3",
        styles[variant]
      )}
      role="alert"
    >
      <div className="flex-1">{children}</div>
      {onClose && (
        <button
          type="button"
          onClick={onClose}
          className="opacity-60 hover:opacity-100 text-xs font-medium"
        >
          Cerrar
        </button>
      )}
    </div>
  );
}
