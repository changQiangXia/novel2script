import type {
  AdaptationKey,
  AdaptationPayload,
  RunInfo,
  WorkbenchPayload,
} from "@/lib/workspace-data";

export type StageState = "ready" | "partial" | "missing";

export type MethodStage = {
  title: string;
  detail: string;
  state: StageState;
  tone: "blue" | "red" | "ivory";
  meta: string[];
};

export type VersionDigest = {
  key: AdaptationKey;
  label: string;
  modeLabel: string;
  ready: boolean;
  strategyLabel: string;
  strategyFocus: string;
  signatureChoice: string;
  sceneCount: number;
  outputChars: number;
  critiqueResponseCount: number;
  productionNoteCount: number;
  promptVersion: string;
  durationMs: number | null;
  requestMs: number | null;
  repairRequestMs: number | null;
  repairAttempted: boolean;
  decisionCounts: {
    retain: number;
    compress: number;
    rewrite: number;
  };
};

export type MatrixSummary = {
  readyVersions: number;
  totalVersions: number;
  totalScenes: number;
  critiqueActions: number;
  addressedActions: number;
};

const versionLabels: Record<AdaptationKey, string> = {
  theatre_v1: "舞台一版",
  theatre_v2: "舞台二版",
  screen_v1: "影像一版",
  screen_v2: "影像二版",
};

function versionModeLabel(key: AdaptationKey) {
  return key.startsWith("theatre") ? "戏剧" : "影视";
}

export function formatPromptVersionLabel(promptVersion: string) {
  if (!promptVersion || promptVersion === "待运行") {
    return "待运行";
  }

  return promptVersion
    .replace("unit-analysis-v2", "分析二版")
    .replace("unit-analysis-repair-v1", "修复")
    .replace("unit-critique-v3", "批评三版")
    .replace("unit-critique-v2", "批评二版")
    .replace("unit-adaptation-v3", "改编三版")
    .replace("unit-adaptation-v4", "改编四版")
    .replace("chapter-analysis-v1", "分析一版")
    .replace("chapter-critique-v1", "批评一版")
    .replace("chapter-adaptation-v1", "改编一版")
    .replace("chapter-adaptation-v2", "改编二版")
    .replace("chapter-analysis-repair-v1", "修复")
    .replace(/\+/g, " + ");
}

export function formatDuration(durationMs: number | null | undefined) {
  if (durationMs === null || durationMs === undefined || Number.isNaN(durationMs)) {
    return "耗时待记录";
  }
  if (durationMs < 1000) {
    return `${durationMs} 毫秒`;
  }

  const totalSeconds = durationMs / 1000;
  if (totalSeconds < 60) {
    const secondsLabel =
      totalSeconds < 10 ? Number(totalSeconds.toFixed(1)).toString() : Math.round(totalSeconds).toString();
    return `${secondsLabel} 秒`;
  }

  const totalWholeSeconds = Math.round(totalSeconds);
  const minutes = Math.floor(totalWholeSeconds / 60);
  const seconds = totalWholeSeconds % 60;
  return `${minutes} 分 ${seconds} 秒`;
}

export function formatSpeedup(speedupRatio: number | null | undefined) {
  if (speedupRatio === null || speedupRatio === undefined || Number.isNaN(speedupRatio)) {
    return "待实测";
  }
  return `${speedupRatio.toFixed(2)} 倍`;
}

function outputChars(adaptation: AdaptationPayload | null) {
  if (!adaptation?.full_text) {
    return 0;
  }
  return adaptation.full_text.replace(/\s+/g, "").length;
}

function formatGenreLabel(genre: WorkbenchPayload["genre"]) {
  switch (genre) {
    case "novel":
      return "小说";
    case "prose":
      return "散文";
    case "poetry":
      return "诗歌";
    default:
      return "待识别";
  }
}

function formatSegmentationLabel(mode: string) {
  switch (mode) {
    case "chapter-headings":
      return "章节切分";
    case "section-headings":
      return "分节切分";
    case "paragraph-clusters":
      return "段群切分";
    case "stanza-clusters":
      return "诗节切分";
    case "full-text":
      return "整篇处理";
    default:
      return mode || "待切分";
  }
}

function stageRunMeta(run: RunInfo | null, emptyLabel = "尚无运行记录") {
  if (!run) {
    return [emptyLabel];
  }

  return [
    formatPromptVersionLabel(run.prompt_version),
    run.model_used,
    formatDuration(run.duration_ms),
    `${run.usage.total_tokens ?? 0} 词元`,
  ];
}

export function buildMethodStages(payload: WorkbenchPayload | null): MethodStage[] {
  if (!payload) {
    return [
      {
        title: "文本入场",
        detail: "等待加载",
        state: "missing",
        tone: "ivory",
        meta: ["尚未选择文本"],
      },
    ];
  }

  const adaptationRuns = Object.values(payload.runs.adaptations).filter(Boolean).length;
  const adaptationReady = Object.values(payload.adaptations).filter(Boolean).length;

  return [
    {
      title: "文本入场",
      detail: payload.source ? payload.source.title : "未加载",
      state: payload.unitContent ? "ready" : "missing",
      tone: "ivory",
      meta: [
        `${payload.unitLabel} ${payload.selectedUnitIndex}`,
        formatGenreLabel(payload.genre),
        formatSegmentationLabel(payload.segmentationMode),
        payload.unitTitle || "标题待生成",
      ],
    },
    {
      title: "结构抽取",
      detail: payload.analysis?.dramatic_question ?? "等待分析",
      state: payload.analysis ? "ready" : "missing",
      tone: "blue",
      meta: stageRunMeta(payload.runs.analysis),
    },
    {
      title: "严苛批评",
      detail: payload.critique?.overall_verdict ?? "等待批评",
      state: payload.critique ? "ready" : payload.analysis ? "partial" : "missing",
      tone: "red",
      meta: stageRunMeta(payload.runs.critique),
    },
    {
      title: "四版生成",
      detail: `${adaptationReady}/4 已完成`,
      state: adaptationReady === 4 ? "ready" : adaptationReady > 0 ? "partial" : "missing",
      tone: "blue",
      meta: payload.adaptationBatch
        ? [
            `批量实测 ${formatDuration(payload.adaptationBatch.duration_ms)}`,
            `串行估算 ${formatDuration(payload.adaptationBatch.serial_estimate_ms)}`,
            `预计提速 ${formatSpeedup(payload.adaptationBatch.speedup_ratio)}`,
            `并发 ${payload.adaptationBatch.max_workers}`,
          ]
        : [
            `${adaptationRuns} 次生成记录`,
            `${payload.critique?.revision_actions.length ?? 0} 条修订目标`,
          ],
    },
  ];
}

export function buildVersionDigests(payload: WorkbenchPayload | null): VersionDigest[] {
  const keys: AdaptationKey[] = ["theatre_v1", "theatre_v2", "screen_v1", "screen_v2"];

  return keys.map((key) => {
    const adaptation = payload?.adaptations[key] ?? null;
    const run = payload?.runs.adaptations[key] ?? null;

    return {
      key,
      label: versionLabels[key],
      modeLabel: versionModeLabel(key),
      ready: Boolean(adaptation),
      strategyLabel: adaptation?.strategy_label ?? "等待生成",
      strategyFocus: adaptation?.strategy_focus ?? "当前版本尚未生成改编立场。",
      signatureChoice: adaptation?.signature_choice ?? "尚无关键取舍。",
      sceneCount: adaptation?.scene_outline.length ?? 0,
      outputChars: outputChars(adaptation),
      critiqueResponseCount: adaptation?.critique_response.length ?? 0,
      productionNoteCount: adaptation?.production_notes.length ?? 0,
      promptVersion: formatPromptVersionLabel(adaptation?.prompt_version ?? run?.prompt_version ?? "待运行"),
      durationMs: run?.duration_ms ?? null,
      requestMs: run?.request_ms ?? null,
      repairRequestMs: run?.repair_request_ms ?? null,
      repairAttempted: run?.repair_attempted ?? false,
      decisionCounts: {
        retain: adaptation?.decision_log.retain.length ?? 0,
        compress: adaptation?.decision_log.compress.length ?? 0,
        rewrite: adaptation?.decision_log.rewrite.length ?? 0,
      },
    };
  });
}

export function summarizeMatrix(payload: WorkbenchPayload | null): MatrixSummary {
  const digests = buildVersionDigests(payload);
  const addressed = new Set<string>();

  for (const key of ["theatre_v1", "theatre_v2", "screen_v1", "screen_v2"] as AdaptationKey[]) {
    const adaptation = payload?.adaptations[key];
    for (const item of adaptation?.critique_response ?? []) {
      addressed.add(item);
    }
  }

  return {
    readyVersions: digests.filter((item) => item.ready).length,
    totalVersions: digests.length,
    totalScenes: digests.reduce((total, item) => total + item.sceneCount, 0),
    critiqueActions: payload?.critique?.revision_actions.length ?? 0,
    addressedActions: addressed.size,
  };
}
