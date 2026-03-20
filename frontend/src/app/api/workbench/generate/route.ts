import { NextResponse } from "next/server";

import { AdaptationKey, runAdaptationFlow } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    sourceSlug?: string;
    chapterIndex?: number;
    targets?: AdaptationKey[];
  };

  if (!body.sourceSlug) {
    return NextResponse.json({ error: "Missing sourceSlug" }, { status: 400 });
  }

  const targets = body.targets?.length
    ? body.targets
    : (["theatre_v1", "theatre_v2", "screen_v1", "screen_v2"] satisfies AdaptationKey[]);

  try {
    const payload = await runAdaptationFlow(body.sourceSlug, body.chapterIndex ?? 1, targets);
    return NextResponse.json(payload);
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to generate adaptations" },
      { status: 500 },
    );
  }
}
