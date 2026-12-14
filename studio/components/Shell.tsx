"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

type Info = {
  data_root: string;
  catalog_path: string;
  catalog_exists: boolean;
};

const NAV = [
  { href: "/katalog", label: "Katalog" },
  { href: "/gruppieren", label: "Gruppieren" },
  { href: "/projekt", label: "Projekt" },
  { href: "/architektur", label: "Architektur" },
];

export function Shell({
  children,
  workCount,
}: {
  children: ReactNode;
  workCount?: number;
}) {
  const pathname = usePathname();
  const [info, setInfo] = useState<Info | null>(null);

  useEffect(() => {
    fetch("/api/info")
      .then((r) => r.json())
      .then(setInfo)
      .catch(() => setInfo(null));
  }, []);

  return (
    <div className="shell">
      <aside className="rail">
        <p className="brand">
          Werkarchiv <span>Studio</span>
        </p>
        <p className="tagline">Katalog · Meta · Projektboard</p>
        <nav className="nav" aria-label="Studio">
          {NAV.map((item) => {
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={active ? "active" : undefined}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="meta-box">
          <div style={{ marginBottom: "0.65rem" }}>
            {info?.catalog_exists ? (
              <span className="status-pill status-ok">live · localhost</span>
            ) : (
              <span className="status-pill status-warn">warte auf catalog.json</span>
            )}
          </div>
          <div>
            Motive: <strong>{workCount ?? "—"}</strong>
          </div>
          <div style={{ marginTop: "0.5rem" }}>Data root</div>
          <code>{info?.data_root || "—"}</code>
          <div style={{ marginTop: "0.5rem" }}>catalog.json</div>
          <code>{info?.catalog_path || "—"}</code>
          {info && !info.catalog_exists ? (
            <p style={{ marginTop: "0.75rem", color: "var(--studio-warn)" }}>
              catalog.json fehlt noch — Pipeline laufen lassen oder CATALOG_DATA_ROOT setzen
            </p>
          ) : null}
        </div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
