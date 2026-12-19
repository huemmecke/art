import { NextResponse } from "next/server";
import { setImageMembership } from "@/lib/video-assign";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as {
      original_names?: string[];
      group_id?: string | null;
    };
    const names = body.original_names || [];
    if (!names.length) {
      return NextResponse.json({ error: "Keine Bilder gewählt" }, { status: 400 });
    }
    const groupId = body.group_id === undefined ? null : body.group_id;
    setImageMembership(names, groupId);
    return NextResponse.json({ ok: true, group_id: groupId, count: names.length });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
