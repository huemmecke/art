import type { MediaMember, Work } from "@/lib/types";

/** Browser-safe helpers (no fs). */

export function allMembers(work: Work): MediaMember[] {
  const m = work.members || {};
  return [...(m.stills || []), ...(m.framed || []), ...(m.videos || [])];
}

export function isVideoMember(member: { role?: string; path?: string }) {
  return member.role === "video" || /\.(mov|mp4|m4v)$/i.test(member.path || "");
}

export function workYear(work: Work) {
  const v = work.creation_year?.value;
  return v == null ? "" : String(v);
}

export function workTechnique(work: Work) {
  return work.technique?.value || work.catalog?.technique || "";
}

export function workTitle(work: Work) {
  return work.catalog?.title || "";
}
