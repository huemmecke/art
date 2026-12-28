"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

type Info = {
  data_root: string;
  catalog_path: string;
  catalog_exists: boolean;
  work_count?: number;
  asset_count?: number;
  preview_count?: number;
  web_count?: number;
  demo?: boolean;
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

  const demo = Boolean(info?.demo);
  const motiveCount = workCount ?? info?.work_count;

  return (
    <div className="shell">
      <aside className="rail">
        <p className="brand">
          Werkarchiv <span>Studio</span>
        </p>
        <p className="tagline">Katalog · Meta · Projektboard</p>
        {demo ? (
          <div
            role="alert"
            style={{
              margin: "0.75rem 0 1rem",
              padding: "0.65rem 0.75rem",
              border: "1px solid #b33",
              background: "#fff5f5",
              color: "#7a1f1f",
              fontSize: "0.82rem",
              lineHeight: 1.35,
            }}
          >
            <strong>DEMO-Fixtures</strong>
            <br />
            Keine echten Motive. Auf dem Mac:
            <br />
            <code style={{ fontSize: "0.75rem" }}>
              export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
            </code>
            <br />
            dann Studio neu starten. Browser:{" "}
            <code style={{ fontSize: "0.75rem" }}>http://127.0.0.1:8787</code>
          </div>
        ) : null}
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
            {demo ? (
              <span className="status-pill status-warn">DEMO · fixtures</span>
            ) : info?.catalog_exists ? (
              <span className="status-pill status-ok">live · localhost</span>
            ) : (
              <span className="status-pill status-warn">warte auf catalog.json</span>
            )}
          </div>
          <div>
            Motive: <strong>{motiveCount ?? "—"}</strong>
            {typeof info?.asset_count === "number" ? (
              <> · Assets: <strong>{info.asset_count}</strong></>
            ) : null}
            {typeof info?.web_count === "number" ? (
              <>
                <br />
                WebP-Bilder: <strong>{info.web_count}</strong>
                {info.web_count === 0 ? " ← export_image_webp.py" : ""}
              </>
            ) : typeof info?.preview_count === "number" ? (
              <>
                <br />
                WebP-Previews: <strong>{info.preview_count}</strong>
                {info.preview_count === 0 ? " ← build_web_previews.py" : ""}
              </>
            ) : null}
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
