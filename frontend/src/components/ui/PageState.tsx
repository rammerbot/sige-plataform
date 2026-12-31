"use client";

import { Alert } from "./Alert";

export function LoadingState({
  label = "Cargando…",
  message,
}: {
  label?: string;
  /** alias usado en algunas pantallas */
  message?: string;
}) {
  return (
    <div className="sige-card text-center text-sm text-gray-400 py-10 font-medium">
      {message || label}
    </div>
  );
}

export function EmptyState({ label = "Sin datos" }: { label?: string }) {
  return (
    <div className="sige-card text-center text-sm text-gray-400 py-10 font-medium">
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
    <div className="sige-card border-red-100 bg-red-50/80 p-4 shadow-md">
      <Alert variant="error">
        <div className="flex flex-col sm:flex-row sm:items-center gap-2 justify-between">
          <span className="font-medium">{message}</span>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="text-xs font-bold underline text-red-800"
            >
              Reintentar
            </button>
          )}
        </div>
      </Alert>
    </div>
  );
}
