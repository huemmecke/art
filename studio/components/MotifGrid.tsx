"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { allMembers, isVideoMember, workTechnique, workTitle, workYear } from "@/lib/catalog-client";
import { mediaUrl } from "@/lib/media";
import { displayVocab, type ArchiveProfile } from "@/lib/vocab";
import type { Work } from "@/lib/types";

function MotifThumb({ work }: { work: Work }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [broken, setBroken] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setVisible(true);
          io.disconnect();
        }
      },
      { rootMargin: "240px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const members = allMembers(work);
  const frontalId = work.presentation?.frontal_asset_id;
  const frontal = members.find((m) => m.asset_id === frontalId) || members.find((m) => m.role === "frontal");
  const stills = members.filter((m) => !isVideoMember(m));
  const still = stills[0];
  const pick =
    frontal && stills.some((m) => m.asset_id === frontal.asset_id && m.path === frontal.path)
      ? frontal
      : still || members[0];
  const isVideo = pick ? isVideoMember(pick) : false;

  return (
    <div ref={ref} className="motif-thumb-inner">
      {!pick?.path ? (
        <div className="placeholder">kein Medium</div>
      ) : !visible ? (
        <div className="placeholder">…</div>
      ) : broken || (isVideo && !pick.path) ? (
        <div className="placeholder">{isVideo ? "▶ Video" : "fehlt"}</div>
      ) : isVideo ? (
        // Nie Vollvideo im Grid — nur Poster/Preview wenn Server WebP liefert
        <img
          loading="lazy"
          decoding="async"
          alt=""
          src={mediaUrl(pick.path, { thumb: true })}
          onError={() => setBroken(true)}
        />
      ) : (
        <img
          loading="lazy"
          decoding="async"
          alt=""
          src={mediaUrl(pick.path, { thumb: true })}
          onError={() => setBroken(true)}
        />
      )}
    </div>
  );
}

export function MotifGrid({
  works,
  profile,
}: {
  works: Work[];
  profile: ArchiveProfile | null;
}) {
  const [filter, setFilter] = useState("");
  const techniques = profile?.techniques;
  const workGroups = profile?.work_groups;
  const objectTypes = profile?.object_types;

  const list = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return works;
    return works.filter((w) => {
      const cat = w.catalog || {};
      const hay = [
        w.work_id,
        cat.title,
        cat.description,
        workTechnique(w),
        displayVocab(techniques, workTechnique(w)),
        cat.work_group,
        displayVocab(workGroups, cat.work_group),
        cat.object_type,
        displayVocab(objectTypes, cat.object_type),
        ...(cat.materials || []),
        workYear(w),
        ...(cat.keywords || []),
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [works, filter, techniques, workGroups, objectTypes]);

  return (
    <>
      <div className="toolbar">
        <input
          type="search"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter ID, Titel, Werkgruppe, Keywords…"
          autoComplete="off"
        />
        <span className="count">{list.length} Motive</span>
      </div>
      {!list.length ? (
        <p className="empty">
          Keine Motive. catalog.json unter Data-Root prüfen oder Pipeline laufen lassen.
        </p>
      ) : (
        <div className="grid">
          {list.map((w) => {
            const tech =
              displayVocab(techniques, workTechnique(w)) || workTechnique(w) || "—";
            const wg = displayVocab(workGroups, w.catalog?.work_group) || w.catalog?.work_group;
            return (
              <Link key={w.work_id} href={`/katalog/${encodeURIComponent(w.work_id)}`} className="motif">
                <div className="motif-thumb">
                  <MotifThumb work={w} />
                </div>
                <div className="motif-body">
                  <p className="motif-id">{w.work_id}</p>
                  <p className="motif-title">{workTitle(w) || "ohne Titel"}</p>
                  <p className="motif-meta">
                    {allMembers(w).length} Medien · {workYear(w) || "—"} · {tech}
                    {wg ? ` · ${wg}` : ""}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </>
  );
}
