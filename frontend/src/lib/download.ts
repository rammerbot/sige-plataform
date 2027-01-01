import { api } from "./api";

/** Descarga un archivo del API enviando Authorization (no usar <a href>). */
export async function downloadAuthenticated(
  path: string,
  filename: string,
  params?: Record<string, string>
) {
  const response = await api.get(path, {
    params,
    responseType: "blob",
  });
  const blob = new Blob([response.data]);
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
