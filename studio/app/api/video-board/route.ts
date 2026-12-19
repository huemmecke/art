import { NextResponse } from "next/server";
import { loadVideoBoard } from "@/lib/video-assign";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const board = loadVideoBoard();
    return NextResponse.json({ ok: true, ...board });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
