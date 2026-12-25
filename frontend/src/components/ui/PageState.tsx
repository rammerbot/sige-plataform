"use client";

import { Alert } from "./Alert";

export function LoadingState({ label = "Cargando…" }: { label?: string }) {
  return <div className="text-sm text-gray-400 py-8 text-center">{label}</div>;
}

export function EmptyState({ label = "Sin datos" }: { label?: string }) {
  return (
    <div className="bg-white rounded-xl border border-gray-100 p-10 text-center text-gray-400 text-sm">
      {label}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Alert variant="error">
      <div className="flex flex-col sm:flex-row sm:items-center gap-2 justify-between">
        <span>{message}</span>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="text-xs font-medium underline"
          >
            Reintentar
          </button>
        )}
      </div>
    </Alert>
  );
}
