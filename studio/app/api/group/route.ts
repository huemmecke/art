import { NextResponse } from "next/server";
import { groupAssets, type GroupRequest } from "@/lib/group-works";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as GroupRequest;
    const result = groupAssets(body);
    return NextResponse.json({ ok: true, ...result });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    const status = /nicht gefunden|fehlt|ungültig|Mindestens/i.test(message) ? 400 : 500;
    return NextResponse.json({ error: message }, { status });
  }
}
