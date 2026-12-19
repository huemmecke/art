import { NextResponse } from "next/server";
import { assignVideosToGroup, type AssignRequest } from "@/lib/video-assign";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as AssignRequest;
    const result = assignVideosToGroup(body);
    return NextResponse.json({ ok: true, ...result });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    const status = /fehlt|nicht gefunden|Schon|Keine|keine Bilder/i.test(message) ? 400 : 500;
    return NextResponse.json({ error: message }, { status });
  }
}
