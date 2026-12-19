"use client";

import { useEffect, useState } from "react";
import { MotifGrid } from "@/components/MotifGrid";
import type { ArchiveProfile } from "@/lib/vocab";
import type { CatalogFile, Work } from "@/lib/types";

type CatalogResponse = {
  works?: Work[];
  work_count?: number;
  error?: string;
};

/**
 * Lädt den Katalog clientseitig — Shell bleibt sofort bedienbar,
 * statt die ganze catalog.json in SSR zu blockieren.
 */
export function KatalogClient({ profile }: { profile: ArchiveProfile | null }) {
  const [works, setWorks] = useState<Work[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/catalog");
        const data = (await res.json()) as CatalogResponse & CatalogFile;
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        if (!cancelled) setWorks(data.works || []);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return <p className="empty">Katalog-Fehler: {error}</p>;
  }
  if (!works) {
    return <p className="empty">Lade Motive… (WebP-Previews, nicht Vollbilder)</p>;
  }
  return <MotifGrid works={works} profile={profile} />;
}
