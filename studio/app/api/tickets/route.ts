import { NextResponse } from "next/server";
import { listTickets } from "@/lib/plan";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json(listTickets());
}
