import { NextResponse } from "next/server";

import { runAnalysisFlow } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    sourceSlug?: string;
    chapterIndex?: number;
  };

  if (!body.sourceSlug) {
    return NextResponse.json({ error: "Missing sourceSlug" }, { status: 400 });
  }

  try {
    const payload = await runAnalysisFlow(body.sourceSlug, body.chapterIndex ?? 1);
    return NextResponse.json(payload);
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to run analysis" },
      { status: 500 },
    );
  }
}
