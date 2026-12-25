import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center bg-white text-[#20272B]">
      <div className="text-center space-y-6 max-w-2xl px-6">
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
          <a
            href="http://localhost:8000/api/docs/"
            className="inline-flex items-center justify-center px-6 py-3 rounded-lg border border-gray-300 text-gray-700 font-medium hover:bg-gray-50 transition"
          >
            Documentación API
          </a>
        </div>
        <p className="text-sm text-gray-400 pt-8">
          v0.9 · Frontend operativo · © 2026 RammerBot
        </p>
      </div>
    </main>
  );
}
