import { NextResponse } from "next/server";
import { updateWork } from "@/lib/catalog";
import type { WorkPatch } from "@/lib/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  try {
    const payload = (await req.json()) as WorkPatch;
    if (!payload?.work_id) {
      return NextResponse.json({ error: "work_id required" }, { status: 400 });
    }
    const work = updateWork(payload);
    return NextResponse.json({ ok: true, work });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    const status = message.startsWith("unknown work") ? 404 : 400;
    return NextResponse.json({ error: message }, { status });
  }
}
