import { ReactNode, useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Link, useLocation } from "../lib/router";
import { RoleBadge } from "./badges";
import { IconDashboard, IconKey, IconList, IconLogout, IconMenu, IconShield, IconUsers, IconX } from "./icons";
import { cn } from "./ui";
import { useToast } from "./toast";

const NAV = [
  { to: "/", label: "Dashboard", icon: IconDashboard, match: (p: string) => p === "/" },
  { to: "/incidents", label: "Incidents", icon: IconList, match: (p: string) => p.startsWith("/incidents") },
  { to: "/admin/users", label: "Users", icon: IconUsers, match: (p: string) => p.startsWith("/admin"), admin: true },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

export default function Layout({ children }: { children: ReactNode }) {
  const { user, can, logout } = useAuth();
  const { path } = useLocation();
  const toast = useToast();
  const [navOpen, setNavOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => setNavOpen(false), [path]);
  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menuOpen]);

  if (!user) return null;
  const items = NAV.filter((n) => !n.admin || can("user:manage"));

  const signOut = async () => {
    try {
      await logout();
    } catch {
      toast.error("Could not reach the server, but you have been signed out locally.");
    }
  };

  const sidebar = (
    <nav aria-label="Main" className="flex h-full flex-col bg-slate-900 text-slate-300">
      <div className="flex h-16 items-center gap-2.5 px-5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500 text-white">
          <IconShield className="h-5 w-5" />
        </span>
        <span className="text-base font-semibold text-white">Incident Tracker</span>
      </div>
      <ul className="mt-2 space-y-1 px-3">
        {items.map(({ to, label, icon: Icon, match }) => {
          const active = match(path);
          return (
            <li key={to}>
              <Link
                to={to}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active ? "bg-slate-800 text-white" : "hover:bg-slate-800/60 hover:text-white",
                )}
              >
                <Icon className="h-5 w-5" />
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
      <div className="mt-auto border-t border-slate-800 p-4 text-xs text-slate-500">Incident Tracker</div>
    </nav>
  );

  return (
    <div className="min-h-screen lg:pl-64">
      <div className="fixed inset-y-0 left-0 z-30 hidden w-64 lg:block">{sidebar}</div>

      {navOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setNavOpen(false)} />
          <div className="relative h-full w-64">
            {sidebar}
            <button onClick={() => setNavOpen(false)} aria-label="Close menu" className="absolute right-2 top-4 rounded-md p-1 text-slate-400 hover:text-white">
              <IconX className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
        <button onClick={() => setNavOpen(true)} aria-label="Open menu" className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden">
          <IconMenu className="h-5 w-5" />
        </button>
        <div className="hidden lg:block" />
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="flex items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-slate-100"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700">
              {initials(user.name)}
            </span>
            <span className="hidden text-left sm:block">
              <span className="block text-sm font-medium leading-tight text-slate-900">{user.name}</span>
              <span className="block text-xs leading-tight text-slate-500">{user.email}</span>
            </span>
          </button>
          {menuOpen && (
            <div role="menu" className="absolute right-0 mt-2 w-64 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
              <div className="flex items-center justify-between px-3 py-2">
                <span className="truncate text-sm font-medium text-slate-900">{user.name}</span>
                <RoleBadge role={user.role} />
              </div>
              <Link
                to="/change-password"
                role="menuitem"
                className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100"
                onClick={() => setMenuOpen(false)}
              >
                <IconKey className="h-4 w-4" /> Change password
              </Link>
              <button
                role="menuitem"
                onClick={signOut}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-100"
              >
                <IconLogout className="h-4 w-4" /> Sign out
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
    </div>
  );
}
