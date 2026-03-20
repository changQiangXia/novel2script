import { NextResponse } from "next/server";

import { listSourceOptions } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export async function GET() {
  const sources = await listSourceOptions();
  return NextResponse.json({ sources });
}
