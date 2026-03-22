import { promises as fs } from "fs";
import path from "path";
import { spawn } from "child_process";

export type TextGenre = "novel" | "prose" | "poetry" | "unknown";
export type UnitType = "chapter" | "section" | "passage" | "stanza";

export type SourceOption = {
  slug: string;
  title: string;
  language: "zh" | "en" | "unknown";
  location: "corpus" | "uploads";
  sourcePath: string;
  genre: TextGenre;
  unitType: UnitType;
  unitLabel: string;
  segmentationMode: string;
  unitCount: number;
  chapterCount: number;
};

export type ChapterOption = {
  chapterIndex: number;
  chapterTitle: string;
  unitIndex: number;
  unitTitle: string;
  unitType: UnitType;
  unitLabel: string;
  charCount: number;
};

export type RunUsage = {
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
};

export type RunInfo = {
  prompt_version: string;
  model_requested: string;
  model_used: string;
  status: string;
  input_chars: number;
  truncated: boolean;
  repair_attempted: boolean;
  started_at: string;
  finished_at: string;
  duration_ms: number | null;
  request_ms: number | null;
  repair_request_ms: number | null;
  usage: RunUsage;
  output_path: string;
};

export type BatchTargetInfo = {
  target: AdaptationKey;
  mode: "theatre" | "screen";
  prompt_version: string;
  status: string;
  duration_ms: number | null;
  request_ms: number | null;
  repair_request_ms: number | null;
  output_path: string | null;
  run_path: string | null;
  error: string | null;
};

export type AdaptationBatchInfo = {
  source_slug: string;
  chapter_index: number;
  targets: AdaptationKey[];
  max_workers: number;
  status: string;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  serial_estimate_ms: number;
  saved_ms: number;
  speedup_ratio: number | null;
  target_runs: BatchTargetInfo[];
};

export type AnalysisPayload = {
  genre?: TextGenre;
  chapter_title: string;
  source_slug: string;
  chapter_index?: number;
  unit_title?: string;
  unit_index?: number;
  unit_type?: UnitType;
  segmentation_mode?: string;
  summary: string;
  dramatic_question: string;
  themes: string[];
  characters: Array<{
    name: string;
    role_in_chapter: string;
    desire: string;
    obstacle: string;
    action: string;
    change: string;
  }>;
  events: Array<{
    order: number;
    description: string;
    conflict_level: number;
    location: string;
    time_hint: string;
    adaptation_value: string;
  }>;
  genre_profile?: {
    interpretive_axis: string;
    speaker_position: string;
    structural_driver: string;
    image_system: string[];
    rhythm_profile: string;
    medium_bridge: string;
    theatre_entry_points: string[];
    screen_entry_points: string[];
    transfer_risks: string[];
  };
  theatre_adaptation: {
    core_action: string;
    playable_units: string[];
    stage_space: string;
    dialogue_pressure: string;
    theatre_risks: string[];
  };
  screen_adaptation: {
    sequence_goal: string;
    visual_motifs: string[];
    sound_strategy: string;
    cinematic_scenes: string[];
    screen_risks: string[];
  };
  adaptation_judgment: {
    keep: string[];
    compress: string[];
    reframe: string[];
  };
};

export type CritiquePayload = {
  genre?: TextGenre;
  chapter_title: string;
  source_slug: string;
  chapter_index?: number;
  unit_title?: string;
  unit_index?: number;
  theatre_score: number;
  screen_score: number;
  structural_clarity_score: number;
  exposition_pressure_score: number;
  genre_assessment?: {
    genre_alignment_score: number;
    genre_verdict: string;
    preserved_elements: string[];
    distorted_elements: string[];
    theatre_pressure_points: string[];
    screen_pressure_points: string[];
  };
  overall_verdict: string;
  key_findings: string[];
  theatre_findings: string[];
  screen_findings: string[];
  revision_actions: string[];
};

export type AdaptationPayload = {
  source_genre?: TextGenre;
  chapter_title: string;
  source_slug: string;
  chapter_index?: number;
  mode: "theatre" | "screen";
  prompt_version: string;
  strategy_label: string;
  strategy_focus: string;
  adaptation_premise: string;
  adaptation_thesis: string;
  version_rationale: string;
  signature_choice: string;
  decision_log: {
    retain: string[];
    compress: string[];
    rewrite: string[];
  };
  translation_actions?: {
    preserve: string[];
    expand: string[];
    shift: string[];
    embody: string[];
  };
  critique_response: string[];
  tone_keywords: string[];
  scene_outline: Array<{
    scene_number: number;
    heading: string;
    purpose: string;
    conflict: string;
    staging_or_visual_focus: string;
  }>;
  full_text: string;
  production_notes: string[];
};

export type WorkbenchPayload = {
  source: SourceOption | null;
  chapters: ChapterOption[];
  selectedChapterIndex: number;
  chapterTitle: string;
  chapterContent: string;
  selectedUnitIndex: number;
  unitTitle: string;
  unitContent: string;
  unitType: UnitType;
  unitLabel: string;
  genre: TextGenre;
  segmentationMode: string;
  analysis: AnalysisPayload | null;
  critique: CritiquePayload | null;
  adaptations: {
    theatre_v1: AdaptationPayload | null;
    theatre_v2: AdaptationPayload | null;
    screen_v1: AdaptationPayload | null;
    screen_v2: AdaptationPayload | null;
  };
  runs: {
    analysis: RunInfo | null;
    critique: RunInfo | null;
    adaptations: {
      theatre_v1: RunInfo | null;
      theatre_v2: RunInfo | null;
      screen_v1: RunInfo | null;
      screen_v2: RunInfo | null;
    };
  };
  adaptationBatch: AdaptationBatchInfo | null;
};

export type AdaptationKey = "theatre_v1" | "theatre_v2" | "screen_v1" | "screen_v2";

const frontendRoot = process.cwd();
const repoRoot = path.resolve(frontendRoot, "..");
const dataRoot = path.join(repoRoot, "data");
const chaptersRoot = path.join(dataRoot, "chapters");
const corpusRoot = path.join(dataRoot, "corpus");
const uploadsRoot = path.join(dataRoot, "uploads");
const analysisRoot = path.join(dataRoot, "analysis");
const critiqueRoot = path.join(dataRoot, "critique");
const adaptationsRoot = path.join(dataRoot, "adaptations");
const adaptationBatchRoot = path.join(adaptationsRoot, "batches");
const condaExecutable = process.env.NOVEL2SCRIPT_CONDA ?? "conda";
const condaEnvName = process.env.NOVEL2SCRIPT_CONDA_ENV ?? "novel2script-py";
const parsedBatchWorkers = Number(process.env.NOVEL2SCRIPT_BATCH_WORKERS ?? "4");
const batchWorkers = Number.isFinite(parsedBatchWorkers) && parsedBatchWorkers > 0 ? parsedBatchWorkers : 4;

function stripBom(raw: string) {
  return raw.replace(/^\uFEFF/, "");
}

async function readJson<T>(filePath: string): Promise<T> {
  return JSON.parse(stripBom(await fs.readFile(filePath, "utf8"))) as T;
}

async function readJsonl(filePath: string) {
  const raw = stripBom(await fs.readFile(filePath, "utf8"));
  return raw
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => JSON.parse(line) as Record<string, unknown>);
}

async function listFilesRecursive(root: string): Promise<string[]> {
  try {
    const entries = await fs.readdir(root, { withFileTypes: true });
    const nested = await Promise.all(
      entries.map(async (entry) => {
        const fullPath = path.join(root, entry.name);
        if (entry.isDirectory()) {
          return listFilesRecursive(fullPath);
        }
        return [fullPath];
      }),
    );
    return nested.flat();
  } catch {
    return [];
  }
}

function inferLanguageFromPath(filePath: string): "zh" | "en" | "unknown" {
  if (filePath.includes(`${path.sep}zh${path.sep}`)) {
    return "zh";
  }
  if (filePath.includes(`${path.sep}en${path.sep}`)) {
    return "en";
  }
  return "unknown";
}

function inferGenreFromPath(filePath: string): TextGenre {
  if (filePath.includes(`${path.sep}poetry${path.sep}`)) {
    return "poetry";
  }
  if (filePath.includes(`${path.sep}prose${path.sep}`)) {
    return "prose";
  }
  if (filePath.includes(`${path.sep}corpus${path.sep}`)) {
    return "novel";
  }
  return "unknown";
}

function unitLabelForType(unitType: UnitType): string {
  switch (unitType) {
    case "chapter":
      return "章节";
    case "section":
      return "分节";
    case "stanza":
      return "诗节";
    default:
      return "文本单元";
  }
}

type ManifestPayload = {
  source_path: string;
  output_path: string;
  language: "zh" | "en";
  chapter_count: number;
  unit_count?: number;
  genre?: TextGenre;
  unit_type?: UnitType;
  unit_label?: string;
  segmentation_mode?: string;
};

function manifestNeedsRefresh(manifest: ManifestPayload | null) {
  if (!manifest) {
    return true;
  }
  return !manifest.genre || !manifest.unit_type || !manifest.unit_label || !manifest.segmentation_mode || !manifest.unit_count;
}

async function findChapterManifest(slug: string) {
  const candidates = [
    path.join(chaptersRoot, "zh", `${slug}.manifest.json`),
    path.join(chaptersRoot, "en", `${slug}.manifest.json`),
  ];
  for (const candidate of candidates) {
    try {
      await fs.access(candidate);
      return candidate;
    } catch {
      continue;
    }
  }
  return null;
}

async function findChapterFile(slug: string) {
  const candidates = [
    path.join(chaptersRoot, "zh", `${slug}.jsonl`),
    path.join(chaptersRoot, "en", `${slug}.jsonl`),
  ];
  for (const candidate of candidates) {
    try {
      await fs.access(candidate);
      return candidate;
    } catch {
      continue;
    }
  }
  return null;
}

function makeChapterPrefix(sourceSlug: string, chapterIndex: number) {
  return `${sourceSlug}_chapter${String(chapterIndex).padStart(3, "0")}_`;
}

async function findLatestFileByPrefix(dirPath: string, prefix: string) {
  try {
    const entries = await fs.readdir(dirPath);
    const matches = entries.filter((entry) => entry.startsWith(prefix) && entry.endsWith(".json"));
    const enriched = await Promise.all(
      matches.map(async (fileName) => {
        const filePath = path.join(dirPath, fileName);
        const stat = await fs.stat(filePath);
        return { filePath, mtimeMs: stat.mtimeMs };
      }),
    );
    enriched.sort((left, right) => right.mtimeMs - left.mtimeMs);
    return enriched[0]?.filePath ?? null;
  } catch {
    return null;
  }
}

async function findSourcePathBySlug(slug: string) {
  const files = await Promise.all([
    listFilesRecursive(corpusRoot),
    listFilesRecursive(uploadsRoot),
  ]);
  const allFiles = files.flat().filter((item) => item.endsWith(".txt"));
  return allFiles.find((item) => path.parse(item).name === slug) ?? null;
}

export async function listSourceOptions(): Promise<SourceOption[]> {
  const corpusMetadataPath = path.join(corpusRoot, "metadata.json");
  const corpusMetadata = await readJson<{
    books: Array<{ slug: string; title: string; language: "zh" | "en"; genre?: TextGenre }>;
  }>(corpusMetadataPath).catch(() => ({ books: [] }));
  const metadataMap = new Map(corpusMetadata.books.map((book) => [book.slug, book]));

  const corpusFiles = (await listFilesRecursive(corpusRoot)).filter((item) => item.endsWith(".txt"));
  const uploadFiles = (await listFilesRecursive(uploadsRoot)).filter((item) => item.endsWith(".txt"));
  const allFiles = [
    ...corpusFiles.map((filePath) => ({ filePath, location: "corpus" as const })),
    ...uploadFiles.map((filePath) => ({ filePath, location: "uploads" as const })),
  ];

  const items = await Promise.all(
    allFiles.map(async ({ filePath, location }) => {
      const slug = path.parse(filePath).name;
      const manifestPath = await findChapterManifest(slug);
      const manifest = manifestPath
        ? await readJson<ManifestPayload>(manifestPath)
        : null;
      const metadata = metadataMap.get(slug);
      const language = manifest?.language ?? inferLanguageFromPath(filePath);
      const genre = manifest?.genre ?? metadata?.genre ?? inferGenreFromPath(filePath);
      const unitType = manifest?.unit_type ?? (genre === "poetry" ? "stanza" : genre === "novel" ? "chapter" : "passage");
      const unitLabel = manifest?.unit_label ?? unitLabelForType(unitType);
      return {
        slug,
        title: metadata?.title ?? slug,
        language,
        location,
        sourcePath: filePath,
        genre,
        unitType,
        unitLabel,
        segmentationMode: manifest?.segmentation_mode ?? "待切分",
        unitCount: manifest?.unit_count ?? manifest?.chapter_count ?? 0,
        chapterCount: manifest?.chapter_count ?? 0,
      } satisfies SourceOption;
    }),
  );

  return items.sort((left, right) => {
    if (left.location !== right.location) {
      return left.location === "uploads" ? -1 : 1;
    }
    return left.title.localeCompare(right.title, "zh-CN");
  });
}

export async function ensureChaptersForSlug(slug: string) {
  const existing = await findChapterFile(slug);
  const manifestPath = await findChapterManifest(slug);
  const manifest = manifestPath ? await readJson<ManifestPayload>(manifestPath).catch(() => null) : null;
  if (existing && !manifestNeedsRefresh(manifest)) {
    return existing;
  }
  const sourcePath = await findSourcePathBySlug(slug);
  if (!sourcePath) {
    throw new Error(`Source file not found for slug: ${slug}`);
  }
  await runPythonScript("scripts/build_chapters.py", [sourcePath]);
  const built = await findChapterFile(slug);
  if (!built) {
    throw new Error(`Chapter file was not created for slug: ${slug}`);
  }
  return built;
}

export async function getChapterOptions(slug: string): Promise<ChapterOption[]> {
  const chapterFile = await ensureChaptersForSlug(slug);
  const chapters = await readJsonl(chapterFile);
  return chapters.map((chapter) => ({
    chapterIndex: Number(chapter.chapter_index),
    chapterTitle: String(chapter.chapter_title),
    unitIndex: Number(chapter.unit_index ?? chapter.chapter_index),
    unitTitle: String(chapter.unit_title ?? chapter.chapter_title),
    unitType: String(chapter.unit_type ?? "passage") as UnitType,
    unitLabel: String(chapter.unit_label ?? "文本单元"),
    charCount: Number(chapter.char_count),
  }));
}

async function readLatestRun(dirPath: string, prefix: string): Promise<RunInfo | null> {
  const filePath = await findLatestFileByPrefix(dirPath, prefix);
  if (!filePath) {
    return null;
  }
  const payload = await readJson<Record<string, unknown>>(filePath);
  return {
    prompt_version: String(payload.prompt_version ?? ""),
    model_requested: String(payload.model_requested ?? ""),
    model_used: String(payload.model_used ?? ""),
    status: String(payload.status ?? ""),
    input_chars: Number(payload.input_chars ?? 0),
    truncated: Boolean(payload.truncated),
    repair_attempted: Boolean(payload.repair_attempted),
    started_at: String(payload.started_at ?? ""),
    finished_at: String(payload.finished_at ?? ""),
    duration_ms:
      payload.duration_ms === null || payload.duration_ms === undefined
        ? null
        : Number(payload.duration_ms),
    request_ms:
      payload.request_ms === null || payload.request_ms === undefined
        ? null
        : Number(payload.request_ms),
    repair_request_ms:
      payload.repair_request_ms === null || payload.repair_request_ms === undefined
        ? null
        : Number(payload.repair_request_ms),
    usage: (payload.usage ?? {
      input_tokens: null,
      output_tokens: null,
      total_tokens: null,
    }) as RunUsage,
    output_path: String(payload.output_path ?? ""),
  };
}

async function readLatestBatchRun(sourceSlug: string, chapterIndex: number): Promise<AdaptationBatchInfo | null> {
  const prefix = `${sourceSlug}_chapter${String(chapterIndex).padStart(3, "0")}_`;
  const filePath = await findLatestFileByPrefix(adaptationBatchRoot, prefix);
  if (!filePath) {
    return null;
  }
  const payload = await readJson<Record<string, unknown>>(filePath);
  const targetRuns = Array.isArray(payload.target_runs)
    ? payload.target_runs.map((item) => {
        const entry = item as Record<string, unknown>;
        return {
          target: String(entry.target ?? "") as AdaptationKey,
          mode: String(entry.mode ?? "theatre") as "theatre" | "screen",
          prompt_version: String(entry.prompt_version ?? ""),
          status: String(entry.status ?? ""),
          duration_ms:
            entry.duration_ms === null || entry.duration_ms === undefined
              ? null
              : Number(entry.duration_ms),
          request_ms:
            entry.request_ms === null || entry.request_ms === undefined
              ? null
              : Number(entry.request_ms),
          repair_request_ms:
            entry.repair_request_ms === null || entry.repair_request_ms === undefined
              ? null
              : Number(entry.repair_request_ms),
          output_path: entry.output_path ? String(entry.output_path) : null,
          run_path: entry.run_path ? String(entry.run_path) : null,
          error: entry.error ? String(entry.error) : null,
        } satisfies BatchTargetInfo;
      })
    : [];

  return {
    source_slug: String(payload.source_slug ?? sourceSlug),
    chapter_index: Number(payload.chapter_index ?? chapterIndex),
    targets: ((payload.targets as string[] | undefined) ?? []) as AdaptationKey[],
    max_workers: Number(payload.max_workers ?? 1),
    status: String(payload.status ?? ""),
    started_at: String(payload.started_at ?? ""),
    finished_at: String(payload.finished_at ?? ""),
    duration_ms: Number(payload.duration_ms ?? 0),
    serial_estimate_ms: Number(payload.serial_estimate_ms ?? 0),
    saved_ms: Number(payload.saved_ms ?? 0),
    speedup_ratio:
      payload.speedup_ratio === null || payload.speedup_ratio === undefined
        ? null
        : Number(payload.speedup_ratio),
    target_runs: targetRuns,
  };
}

export async function getWorkbenchPayload(
  sourceSlug: string,
  chapterIndex: number,
): Promise<WorkbenchPayload> {
  const sources = await listSourceOptions();
  const source = sources.find((item) => item.slug === sourceSlug) ?? null;
  const chapterFile = await ensureChaptersForSlug(sourceSlug);
  const chaptersRaw = await readJsonl(chapterFile);
  const chapters = chaptersRaw.map((chapter) => ({
    chapterIndex: Number(chapter.chapter_index),
    chapterTitle: String(chapter.chapter_title),
    unitIndex: Number(chapter.unit_index ?? chapter.chapter_index),
    unitTitle: String(chapter.unit_title ?? chapter.chapter_title),
    unitType: String(chapter.unit_type ?? "passage") as UnitType,
    unitLabel: String(chapter.unit_label ?? "文本单元"),
    charCount: Number(chapter.char_count),
  }));
  const selected = chaptersRaw.find((chapter) => Number(chapter.chapter_index) === chapterIndex) ?? chaptersRaw[0];
  const selectedIndex = Number(selected?.chapter_index ?? 1);
  const prefix = makeChapterPrefix(sourceSlug, selectedIndex);

  const analysisPath = await findLatestFileByPrefix(path.join(analysisRoot, "structured"), prefix);
  const critiquePath = await findLatestFileByPrefix(path.join(critiqueRoot, "structured"), prefix);
  const theatreV1Path = await findLatestFileByPrefix(
    path.join(adaptationsRoot, "structured"),
    `${prefix}theatre_v1_`,
  );
  const theatreV2Path = await findLatestFileByPrefix(
    path.join(adaptationsRoot, "structured"),
    `${prefix}theatre_v2_`,
  );
  const screenV1Path = await findLatestFileByPrefix(
    path.join(adaptationsRoot, "structured"),
    `${prefix}screen_v1_`,
  );
  const screenV2Path = await findLatestFileByPrefix(
    path.join(adaptationsRoot, "structured"),
    `${prefix}screen_v2_`,
  );

  return {
    source,
    chapters,
    selectedChapterIndex: selectedIndex,
    chapterTitle: String(selected?.chapter_title ?? ""),
    chapterContent: String(selected?.content ?? ""),
    selectedUnitIndex: Number(selected?.unit_index ?? selected?.chapter_index ?? 1),
    unitTitle: String(selected?.unit_title ?? selected?.chapter_title ?? ""),
    unitContent: String(selected?.content ?? ""),
    unitType: String(selected?.unit_type ?? source?.unitType ?? "passage") as UnitType,
    unitLabel: String(selected?.unit_label ?? source?.unitLabel ?? "文本单元"),
    genre: (String(selected?.genre ?? source?.genre ?? "unknown") as TextGenre),
    segmentationMode: String(selected?.segmentation_mode ?? source?.segmentationMode ?? "待切分"),
    analysis: analysisPath ? await readJson<AnalysisPayload>(analysisPath) : null,
    critique: critiquePath ? await readJson<CritiquePayload>(critiquePath) : null,
    adaptations: {
      theatre_v1: theatreV1Path ? await readJson<AdaptationPayload>(theatreV1Path) : null,
      theatre_v2: theatreV2Path ? await readJson<AdaptationPayload>(theatreV2Path) : null,
      screen_v1: screenV1Path ? await readJson<AdaptationPayload>(screenV1Path) : null,
      screen_v2: screenV2Path ? await readJson<AdaptationPayload>(screenV2Path) : null,
    },
    runs: {
      analysis: await readLatestRun(path.join(analysisRoot, "runs"), prefix),
      critique: await readLatestRun(path.join(critiqueRoot, "runs"), prefix),
      adaptations: {
        theatre_v1: await readLatestRun(path.join(adaptationsRoot, "runs"), `${prefix}theatre_v1_`),
        theatre_v2: await readLatestRun(path.join(adaptationsRoot, "runs"), `${prefix}theatre_v2_`),
        screen_v1: await readLatestRun(path.join(adaptationsRoot, "runs"), `${prefix}screen_v1_`),
        screen_v2: await readLatestRun(path.join(adaptationsRoot, "runs"), `${prefix}screen_v2_`),
      },
    },
    adaptationBatch: await readLatestBatchRun(sourceSlug, selectedIndex),
  };
}

export async function runAnalysisFlow(sourceSlug: string, chapterIndex: number) {
  const chapterFile = await ensureChaptersForSlug(sourceSlug);
  await runPythonScript("scripts/analyze_chapter.py", [
    chapterFile,
    "--chapter-index",
    String(chapterIndex),
  ]);
  const critiqueInput = await findLatestFileByPrefix(
    path.join(analysisRoot, "structured"),
    makeChapterPrefix(sourceSlug, chapterIndex),
  );
  if (!critiqueInput) {
    throw new Error(`Latest analysis file not found for ${sourceSlug} chapter ${chapterIndex}`);
  }
  await runPythonScript("scripts/critique_analysis.py", [critiqueInput]);
  return getWorkbenchPayload(sourceSlug, chapterIndex);
}

export async function runAdaptationFlow(
  sourceSlug: string,
  chapterIndex: number,
  targets: AdaptationKey[],
) {
  const chapterFile = await ensureChaptersForSlug(sourceSlug);
  const current = await getWorkbenchPayload(sourceSlug, chapterIndex);
  if (!current.analysis) {
    await runAnalysisFlow(sourceSlug, chapterIndex);
  }

  await runPythonScript("scripts/generate_adaptations_batch.py", [
    chapterFile,
    "--chapter-index",
    String(chapterIndex),
    "--max-workers",
    String(Math.min(batchWorkers, Math.max(1, targets.length))),
    "--targets",
    ...targets,
  ]);
  return getWorkbenchPayload(sourceSlug, chapterIndex);
}

export async function saveUploadedText(fileName: string, content: string) {
  const safeSlug = path
    .parse(fileName)
    .name.toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5_-]+/gi, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "") || `upload-${Date.now()}`;
  const targetPath = path.join(uploadsRoot, `${safeSlug}.txt`);
  await fs.mkdir(uploadsRoot, { recursive: true });
  await fs.writeFile(targetPath, content, "utf8");
  return { slug: safeSlug, targetPath };
}

export async function runPythonScript(scriptRelativePath: string, args: string[]) {
  return new Promise<{ stdout: string; stderr: string }>((resolve, reject) => {
    const child = spawn(
      condaExecutable,
      ["run", "-n", condaEnvName, "python", scriptRelativePath, ...args],
      {
        cwd: repoRoot,
        shell: process.platform === "win32",
        windowsHide: true,
      },
    );

    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
        return;
      }
      reject(new Error(stderr || stdout || `Script failed with exit code ${code}`));
    });
  });
}
