"use client";
import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Atom, MessageSquare, Search, Menu, X } from "lucide-react";
import NProgress from "nprogress";

const NAV = [
  { href: "/", label: "Search", icon: Search },
  { href: "/chat", label: "AI Chat", icon: MessageSquare },
];

export default function Header() {
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const navigatingRef = useRef(false);

  // pathname이 바뀌면 NProgress 종료
  useEffect(() => {
    if (navigatingRef.current) {
      console.log("[Header] navigation complete, NProgress.done()");
      NProgress.done();
      navigatingRef.current = false;
    }
  }, [pathname]);

  const handleNavClick = (href: string) => {
    if (pathname !== href) {
      console.log("[Header] NProgress.start() ->", href);
      navigatingRef.current = true;
      NProgress.start();
      // 안전장치: 5초 후 강제 종료
      setTimeout(() => {
        if (navigatingRef.current) {
          console.log("[Header] force NProgress.done() via timeout");
          NProgress.done();
          navigatingRef.current = false;
        }
      }, 10000);
    }
  };

  return (
    <header className="sticky top-0 z-50 border-b border-navy-100 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex h-12 sm:h-14 max-w-7xl items-center justify-between px-3 sm:px-6">
        <Link href="/" onClick={() => handleNavClick("/")} className="flex items-center gap-2">
          <div className="flex h-7 w-7 sm:h-8 sm:w-8 items-center justify-center rounded-lg bg-navy-900">
            <Atom className="text-cyan-400" size={16} />
          </div>
          <span className="text-base sm:text-lg font-bold text-navy-900 tracking-tight">MolChat</span>
          <span className="badge-cyan text-[9px] sm:text-[10px] ml-0.5">Beta</span>
        </Link>

        <nav className="hidden sm:flex items-center gap-1">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || (href !== "/" && pathname.startsWith(href));
            return (
              <Link
                key={href}
                href={href}
                onClick={() => handleNavClick(href)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-navy-50 text-navy-900"
                    : "text-navy-500 hover:bg-navy-50 hover:text-navy-700"
                }`}
              >
                <Icon size={15} />
                {label}
              </Link>
            );
          })}
          <a
            href="https://pubchem.ncbi.nlm.nih.gov"
            target="_blank"
            rel="noopener noreferrer"
            className="ml-2 text-xs text-navy-400 hover:text-navy-600 transition-colors"
          >
            PubChem ↗
          </a>
        </nav>

        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="sm:hidden rounded-lg p-1.5 text-navy-500 hover:bg-navy-100 transition-colors"
        >
          {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>

      {mobileMenuOpen && (
        <div className="sm:hidden border-t border-navy-100 bg-white px-3 py-2 animate-fade-in">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || (href !== "/" && pathname.startsWith(href));
            return (
              <Link
                key={href}
                href={href}
                onClick={() => {
                  handleNavClick(href);
                  setMobileMenuOpen(false);
                }}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  active ? "bg-navy-50 text-navy-900" : "text-navy-600"
                }`}
              >
                <Icon size={16} />
                {label}
              </Link>
            );
          })}
        </div>
      )}
    </header>
  );
}
