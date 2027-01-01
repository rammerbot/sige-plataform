import { login } from "@/lib/api";
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { AuthProvider, useAuth } from "@/context/AuthContext";

const schema = z.object({
  email: z.string().email("Correo inválido"),
  password: z.string().min(4, "Contraseña requerida"),
});

type FormData = z.infer<typeof schema>;

function LoginForm() {
  const { login, user } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  if (user) {
    router.replace("/sales/new");
  }

  const onSubmit = async (data: FormData) => {
    setError(null);
    try {
      await login(data.email, data.password);
      router.push("/sales/new");
    } catch (e: unknown) {
      const err = e as { response?: { data?: Record<string, unknown> }; message?: string };
      const data = err.response?.data;
      let msg = "No se pudo iniciar sesión. Verifica tus credenciales.";
      if (data) {
        if (typeof data.detail === "string") msg = data.detail;
        else if (Array.isArray(data.detail)) msg = data.detail.map(String).join(", ");
        else if (data.non_field_errors) msg = String(Array.isArray(data.non_field_errors) ? data.non_field_errors[0] : data.non_field_errors);
        else if (data.email) msg = `Email: ${Array.isArray(data.email) ? data.email[0] : data.email}`;
        else if (data.password) msg = `Password: ${Array.isArray(data.password) ? data.password[0] : data.password}`;
        else msg = JSON.stringify(data);
      } else if (err.message) {
        msg = err.message.includes("Network")
          ? "No hay conexión con el API (http://localhost:8000). ¿Backend arriba?"
          : err.message;
      }
      setError(msg);
    }
  };

  return (
    <main className="min-h-screen flex items-center justify-center bg-[#20272B] px-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-xl p-8">
        <div className="text-center mb-8">
          <div className="inline-flex w-12 h-12 rounded-xl bg-[#EF7522] text-white items-center justify-center font-bold text-lg mb-3">
            SG
          </div>
          <h1 className="text-2xl font-bold text-[#20272B]">Ingresar a SIGE</h1>
          <p className="text-sm text-gray-500 mt-1">Plataforma RammerBot</p>
        </div>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Correo</label>
            <input
              type="email"
              className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#EF7522]/50"
              placeholder="correo@empresa.com"
              {...register("email")}
            />
            {errors.email && (
              <p className="text-xs text-red-500 mt-1">{errors.email.message}</p>
            )}
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Contraseña</label>
            <input
              type="password"
              className="w-full border border-gray-200 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#EF7522]/50"
              placeholder="••••••••"
              {...register("password")}
            />
            {errors.password && (
              <p className="text-xs text-red-500 mt-1">{errors.password.message}</p>
            )}
          </div>
          {error && (
            <div className="text-sm text-red-600 bg-red-50 rounded-lg px-3 py-2">{error}</div>
          )}
          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full bg-[#EF7522] hover:bg-[#d9651a] text-white font-medium rounded-lg py-2.5 transition disabled:opacity-60"
          >
            {isSubmitting ? "Ingresando…" : "Ingresar"}
          </button>
        </form>
        <p className="text-xs text-center text-gray-400 mt-6">
          Entorno de desarrollo: use las credenciales generadas por seed_demo.
        </p>
      </div>
    </main>
  );
}

export default function LoginPage() {
  return (
    <AuthProvider>
      <LoginForm />
    </AuthProvider>
  );
}
