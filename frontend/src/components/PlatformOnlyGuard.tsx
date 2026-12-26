"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";

export function PlatformOnlyGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (loading || !user) return;
    const isPlatformAdmin = user.is_platform_admin || user.is_superuser;
    if (isPlatformAdmin && !pathname.startsWith("/platform")) {
      router.replace("/platform");
    }
  }, [user, loading, pathname, router]);

  if (loading) return null;
  const isPlatformAdmin = user?.is_platform_admin || user?.is_superuser;
  if (isPlatformAdmin && !pathname.startsWith("/platform")) {
    return null;
  }
  return <>{children}</>;
}
