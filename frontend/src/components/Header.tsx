"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { buttonClasses } from "@/components/ui/Button";
import { cx } from "@/lib/cx";
import type { UserRole } from "@/types/auth";

interface NavItem {
  href: string;
  label: string;
  /** Other paths that count as being in this section. */
  matches?: (path: string) => boolean;
}

const NAV: Record<UserRole, NavItem[]> = {
  hr: [
    { href: "/", label: "Quick match", matches: (p) => p === "/" },
    { href: "/jobs", label: "Jobs", matches: (p) => p.startsWith("/jobs") || p.startsWith("/chat") },
  ],
  candidate: [
    {
      href: "/candidate",
      label: "Open roles",
      matches: (p) => p === "/candidate" || p.startsWith("/candidate/jobs"),
    },
    { href: "/candidate/applications", label: "My applications" },
    { href: "/candidate/profile", label: "Profile" },
  ],
};

function isActive(item: NavItem, path: string): boolean {
  return item.matches ? item.matches(path) : path === item.href;
}

function Wordmark({ href }: { href: string }) {
  return (
    <Link href={href} className="flex items-center gap-2.5 font-semibold tracking-tight text-ink">
      {/* Three bars of decreasing length: a ranked shortlist. */}
      <span aria-hidden="true" className="flex h-7 w-7 flex-col justify-center gap-[3px] rounded-control bg-primary px-1.5">
        <span className="h-[3px] w-full rounded-full bg-white" />
        <span className="h-[3px] w-3/4 rounded-full bg-white/80" />
        <span className="h-[3px] w-1/2 rounded-full bg-marigold" />
      </span>
      Recruitment Assistant
    </Link>
  );
}

export default function Header() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuId = useId();

  // Close the mobile menu after navigating.
  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setMenuOpen(false);
  }

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  const items = user ? NAV[user.role] : [];
  const home = user?.role === "candidate" ? "/candidate" : "/";

  const navLinks = (layout: "row" | "column") =>
    items.map((item) => {
      const active = isActive(item, pathname);
      return (
        <Link
          key={item.href}
          href={item.href}
          aria-current={active ? "page" : undefined}
          className={cx(
            "rounded-control text-sm font-medium transition-colors",
            layout === "row" ? "px-3 py-1.5" : "block px-3 py-2.5",
            active ? "bg-primary-soft text-primary-hover" : "text-ink-muted hover:bg-sunken hover:text-ink"
          )}
        >
          {item.label}
        </Link>
      );
    });

  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex items-center gap-6">
          <Wordmark href={home} />
          {user && (
            <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
              {navLinks("row")}
            </nav>
          )}
        </div>

        {user ? (
          <>
            <div className="hidden items-center gap-3 md:flex">
              <span className="text-sm text-ink-muted">
                {user.full_name}
                <span className="sr-only">, signed in as {user.role === "hr" ? "recruiter" : "candidate"}</span>
              </span>
              <button type="button" onClick={handleLogout} className={buttonClasses("secondary", "sm")}>
                Log out
              </button>
            </div>
            <button
              type="button"
              className={cx(buttonClasses("secondary", "sm"), "md:hidden")}
              aria-expanded={menuOpen}
              aria-controls={menuId}
              onClick={() => setMenuOpen((open) => !open)}
            >
              {menuOpen ? "Close" : "Menu"}
            </button>
          </>
        ) : (
          <div className="flex items-center gap-2">
            <Link href="/login" className={buttonClasses("ghost", "sm")}>
              Log in
            </Link>
            <Link href="/register" className={buttonClasses("primary", "sm")}>
              Create account
            </Link>
          </div>
        )}
      </div>

      {user && menuOpen && (
        <div id={menuId} className="border-t border-line px-4 pb-4 pt-2 md:hidden">
          <nav aria-label="Main">{navLinks("column")}</nav>
          <div className="mt-3 flex items-center justify-between border-t border-line pt-3">
            <span className="text-sm text-ink-muted">{user.full_name}</span>
            <button type="button" onClick={handleLogout} className={buttonClasses("secondary", "sm")}>
              Log out
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
