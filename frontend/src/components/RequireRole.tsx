"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import type { UserRole } from "@/types/auth";
import LoadingSpinner from "@/components/LoadingSpinner";

const DASHBOARD_BY_ROLE: Record<UserRole, string> = {
  hr: "/",
  candidate: "/candidate",
};

export default function RequireRole({ role, children }: { role: UserRole; children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isLoading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.role !== role) {
      router.replace(DASHBOARD_BY_ROLE[user.role]);
    }
  }, [isLoading, user, role, router]);

  if (isLoading || !user || user.role !== role) {
    return <LoadingSpinner label="Loading..." />;
  }

  return <>{children}</>;
}
