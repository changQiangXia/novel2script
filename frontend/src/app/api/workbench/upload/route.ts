import { NextResponse } from "next/server";

import { getWorkbenchPayload, runPythonScript, saveUploadedText } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const formData = await request.formData();
  const file = formData.get("file");
  const language = formData.get("language");
  const genre = formData.get("genre");

  if (!(file instanceof File)) {
    return NextResponse.json({ error: "Missing file" }, { status: 400 });
  }

  const content = await file.text();
  const { slug, targetPath } = await saveUploadedText(file.name, content);
  const args = [targetPath];
  if (typeof language === "string" && (language === "zh" || language === "en")) {
    args.push("--language", language);
  }
  if (typeof genre === "string" && (genre === "novel" || genre === "prose" || genre === "poetry")) {
    args.push("--genre", genre);
  }

  try {
    await runPythonScript("scripts/build_chapters.py", args);
    const payload = await getWorkbenchPayload(slug, 1);
    return NextResponse.json({ sourceSlug: slug, payload });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to upload source" },
      { status: 500 },
    );
  }
}
