"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { allMembers, isVideoMember, workTechnique, workTitle, workYear } from "@/lib/catalog-client";
import { mediaUrl } from "@/lib/media";
import { displayVocab, type ArchiveProfile } from "@/lib/vocab";
import type { Work } from "@/lib/types";

function MotifThumb({ work }: { work: Work }) {
  const members = allMembers(work);
  const frontalId = work.presentation?.frontal_asset_id;
  const frontal = members.find((m) => m.asset_id === frontalId) || members.find((m) => m.role === "frontal");
  const still = members.find((m) => !isVideoMember(m));
  const pick = frontal || still || members[0];
  if (!pick?.path) return <div className="placeholder">kein Medium</div>;
  const url = mediaUrl(pick.path);
  if (isVideoMember(pick)) {
    return <video muted preload="metadata" src={`${url}#t=0.1`} />;
  }
  return <img loading="lazy" alt="" src={url} />;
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
