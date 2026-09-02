"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";

export default function Header() {
  const { user, logout } = useAuth();
  const router = useRouter();

  function handleLogout() {
    logout();
    router.push("/login");
  }

  return (
    <header className="border-b border-gray-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <div className="flex items-center gap-6">
          <Link href={user?.role === "candidate" ? "/candidate" : "/"} className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
              AI
            </span>
            <span className="text-lg font-semibold text-gray-900">Recruitment Assistant</span>
          </Link>
          {user?.role === "hr" && (
            <nav className="flex items-center gap-4 text-sm font-medium text-gray-600">
              <Link href="/" className="hover:text-gray-900">
                Quick Match
              </Link>
              <Link href="/jobs" className="hover:text-gray-900">
                Jobs
              </Link>
            </nav>
          )}
          {user?.role === "candidate" && (
            <nav className="flex items-center gap-4 text-sm font-medium text-gray-600">
              <Link href="/candidate" className="hover:text-gray-900">
                Jobs
              </Link>
              <Link href="/candidate/applications" className="hover:text-gray-900">
                My Applications
              </Link>
              <Link href="/candidate/profile" className="hover:text-gray-900">
                Profile
              </Link>
            </nav>
          )}
        </div>

        {user ? (
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-500">
              {user.full_name} <span className="text-gray-400">({user.role === "hr" ? "HR" : "Candidate"})</span>
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-50"
            >
              Log out
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-3 text-sm">
            <Link href="/login" className="font-medium text-gray-600 hover:text-gray-900">
              Log in
            </Link>
            <Link href="/register" className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700">
              Register
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}
