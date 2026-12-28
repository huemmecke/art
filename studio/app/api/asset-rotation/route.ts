import { NextResponse } from "next/server";
import { loadRotations, rotateAsset } from "@/lib/asset-rotation";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json({ rotations: loadRotations() });
}

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as { key?: string; delta?: number };
    const key = String(body.key || "").trim();
    if (!key) return NextResponse.json({ error: "key fehlt" }, { status: 400 });
    const degrees = rotateAsset(key, body.delta ?? 90);
    return NextResponse.json({ ok: true, key, degrees });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
