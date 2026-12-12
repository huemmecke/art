import { NextResponse } from "next/server";
import { archiveProfileForUi, loadArchiveProfile } from "@/lib/archive-profile";

export const dynamic = "force-dynamic";

export async function GET() {
  const profile = archiveProfileForUi(loadArchiveProfile());
  if (!profile) {
    return NextResponse.json({ error: "archive profile not found" }, { status: 404 });
  }
  return NextResponse.json(profile);
}
