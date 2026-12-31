"use client";

import { AuthProvider } from "@/context/AuthContext";
import { RequireAuth } from "@/components/RequireAuth";
import { PermissionGuard } from "@/components/PermissionGuard";
import { PlanGuard } from "@/components/PlanGuard";
import { PlatformOnlyGuard } from "@/components/PlatformOnlyGuard";
import { Sidebar } from "@/components/Sidebar";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <RequireAuth>
        <PlatformOnlyGuard>
        <PermissionGuard>
          <PlanGuard>
            <div className="flex min-h-screen bg-[#F7F8FA]">
              <Sidebar />
              <div className="flex-1 flex flex-col min-w-0">{children}</div>
            </div>
          </PlanGuard>
        </PermissionGuard>
        </PlatformOnlyGuard>
      </RequireAuth>
    </AuthProvider>
  );
}
