import { promises as fs } from "fs";
import path from "path";

type CorpusMetadata = {
  total_books: number;
  total_mb: number;
};

export type Analysis = {
  genre?: "novel" | "prose" | "poetry";
  chapter_title: string;
  source_slug: string;
  chapter_index?: number;
  unit_title?: string;
  unit_index?: number;
  unit_type?: "chapter" | "section" | "passage" | "stanza";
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

export type Critique = {
  genre?: "novel" | "prose" | "poetry";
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

export type FeaturedChapter = {
  analysis: Analysis;
  critique: Critique | null;
};

export type DashboardData = {
  corpus: CorpusMetadata | null;
  analysisCount: number;
  critiqueCount: number;
  featuredChapters: FeaturedChapter[];
};

const repoRoot = path.resolve(process.cwd(), "..");
const dataRoot = path.join(repoRoot, "data");

function stripBom(raw: string) {
  return raw.replace(/^\uFEFF/, "");
}

async function readJson<T>(filePath: string): Promise<T> {
  const raw = await fs.readFile(filePath, "utf8");
  return JSON.parse(stripBom(raw)) as T;
}

async function safeReadJson<T>(filePath: string): Promise<T | null> {
  try {
    return await readJson<T>(filePath);
  } catch {
    return null;
  }
}

async function readJsonDirectory<T>(dirPath: string) {
  try {
    const entries = await fs.readdir(dirPath);
    const files = entries.filter((entry) => entry.endsWith(".json"));
    const items = await Promise.all(
      files.map(async (fileName) => {
        const filePath = path.join(dirPath, fileName);
        const stat = await fs.stat(filePath);
        const data = await readJson<T>(filePath);
        return {
          fileName,
          filePath,
          mtimeMs: stat.mtimeMs,
          data,
        };
      }),
    );
    return items.sort((left, right) => right.mtimeMs - left.mtimeMs);
  } catch {
    return [] as Array<{
      fileName: string;
      filePath: string;
      mtimeMs: number;
      data: T;
    }>;
  }
}

function makeKey(sourceSlug: string, chapterTitle: string, chapterIndex?: number) {
  return `${sourceSlug}::${chapterIndex ?? "x"}::${chapterTitle}`;
}

function dedupeLatestByChapter<
  T extends { source_slug: string; chapter_title: string; chapter_index?: number },
>(
  items: Array<{
    fileName: string;
    filePath: string;
    mtimeMs: number;
    data: T;
  }>,
) {
  const seen = new Set<string>();
  const deduped: Array<{
    fileName: string;
    filePath: string;
    mtimeMs: number;
    data: T;
  }> = [];

  for (const item of items) {
    const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    deduped.push(item);
  }

  return deduped;
}

function pickFeaturedAnalyses(
  analyses: Array<{
    fileName: string;
    filePath: string;
    mtimeMs: number;
    data: Analysis;
  }>,
) {
  const picked: typeof analyses = [];
  const used = new Set<string>();

  const preferredByGenre: Array<{
    genre: NonNullable<Analysis["genre"]>;
    selectors: Array<(item: (typeof analyses)[number]) => boolean>;
  }> = [
    {
      genre: "novel",
      selectors: [
        (item) => item.data.source_slug === "zh-hongloumeng",
        (item) => item.data.source_slug === "en-frankenstein",
        (item) => item.data.genre === "novel" && item.data.source_slug.startsWith("zh-"),
        (item) => item.data.genre === "novel",
      ],
    },
    {
      genre: "prose",
      selectors: [
        (item) => item.data.source_slug === "zh-youmengying-selected",
        (item) => item.data.source_slug === "en-nature",
        (item) => item.data.genre === "prose" && item.data.source_slug.startsWith("zh-"),
        (item) => item.data.genre === "prose",
      ],
    },
    {
      genre: "poetry",
      selectors: [
        (item) => item.data.source_slug === "zh-songci-selected",
        (item) => item.data.source_slug === "zh-shijing-selected",
        (item) => item.data.genre === "poetry" && item.data.source_slug.startsWith("zh-"),
        (item) => item.data.genre === "poetry",
      ],
    },
  ];

  for (const genreBucket of preferredByGenre) {
    const match = genreBucket.selectors
      .map((selector) =>
        analyses.find((item) => {
          const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
          return !used.has(key) && item.data.genre === genreBucket.genre && selector(item);
        }),
      )
      .find(Boolean);

    if (!match) {
      const fallback = analyses.find((item) => {
        const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
        return !used.has(key) && item.data.genre === genreBucket.genre;
      });
      if (!fallback) {
        continue;
      }
      picked.push(fallback);
      used.add(makeKey(fallback.data.source_slug, fallback.data.chapter_title, fallback.data.chapter_index));
      continue;
    }

    picked.push(match);
    used.add(makeKey(match.data.source_slug, match.data.chapter_title, match.data.chapter_index));
  }

  const fallbackBuckets = analyses.filter((item) => {
    const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
    return !used.has(key);
  });

  for (const item of fallbackBuckets) {
    const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
    if (used.has(key)) {
      continue;
    }
    picked.push(item);
    used.add(key);
    if (picked.length >= 3) {
      break;
    }
  }

  return picked.slice(0, 3);
}

export async function getDashboardData(): Promise<DashboardData> {
  const corpus = await safeReadJson<CorpusMetadata>(
    path.join(dataRoot, "corpus", "metadata.json"),
  );
  const analyses = dedupeLatestByChapter(
    await readJsonDirectory<Analysis>(
      path.join(dataRoot, "analysis", "structured"),
    ),
  );
  const critiques = dedupeLatestByChapter(
    await readJsonDirectory<Critique>(
      path.join(dataRoot, "critique", "structured"),
    ),
  );

  const critiqueMap = new Map<string, Critique>();
  for (const item of critiques) {
    const key = makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index);
    if (!critiqueMap.has(key)) {
      critiqueMap.set(key, item.data);
    }
  }

  const featuredChapters: FeaturedChapter[] = [];
  for (const item of pickFeaturedAnalyses(analyses)) {
    featuredChapters.push({
      analysis: item.data,
      critique:
        critiqueMap.get(
          makeKey(item.data.source_slug, item.data.chapter_title, item.data.chapter_index),
        ) ?? null,
    });
  }

  return {
    corpus,
    analysisCount: analyses.length,
    critiqueCount: critiques.length,
    featuredChapters,
  };
}
