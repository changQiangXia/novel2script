import { NextRequest, NextResponse } from "next/server";

import { getWorkbenchPayload } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const sourceSlug = request.nextUrl.searchParams.get("sourceSlug");
  const chapterIndex = Number(request.nextUrl.searchParams.get("chapterIndex") ?? "1");

  if (!sourceSlug) {
    return NextResponse.json({ error: "Missing sourceSlug" }, { status: 400 });
  }

  try {
    const payload = await getWorkbenchPayload(sourceSlug, chapterIndex);
    return NextResponse.json(payload);
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to load workbench payload" },
      { status: 500 },
    );
  }
}
