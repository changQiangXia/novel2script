"use client";

import { ChangeEvent, FormEvent, useState } from "react";

import type {
  AdaptationKey,
  SourceOption,
  WorkbenchPayload,
} from "@/lib/workspace-data";
import {
  buildMethodStages,
  buildVersionDigests,
  formatDuration,
  formatPromptVersionLabel,
  formatSpeedup,
  summarizeMatrix,
} from "@/lib/workbench-presentation";

const adaptationSlots: Array<{
  key: AdaptationKey;
  label: string;
  tone: "red" | "blue";
}> = [
  { key: "theatre_v1", label: "舞台一版", tone: "red" },
  { key: "theatre_v2", label: "舞台二版", tone: "red" },
  { key: "screen_v1", label: "影像一版", tone: "blue" },
  { key: "screen_v2", label: "影像二版", tone: "blue" },
];

async function readJson<T>(response: Response): Promise<T> {
  const payload = (await response.json()) as T & { error?: string };
  if (!response.ok) {
    throw new Error(payload.error || "请求失败");
  }
  return payload;
}

function titleForSource(source: SourceOption | null) {
  if (!source) {
    return "未加载";
  }
  return source.title;
}

function genreLabel(genre: SourceOption["genre"] | WorkbenchPayload["genre"] | undefined) {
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

function segmentationLabel(mode: string | undefined) {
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
      return "待切分";
  }
}

function statusLabel(pending: string | null) {
  switch (pending) {
    case "loading":
      return "加载中";
    case "analysis":
      return "分析中";
    case "generate":
      return "生成中";
    case "upload":
      return "上传中";
    default:
      return "就绪";
  }
}

export function WorkbenchConsole({
  initialSources,
  initialPayload,
}: {
  initialSources: SourceOption[];
  initialPayload: WorkbenchPayload | null;
}) {
  const [sources, setSources] = useState(initialSources);
  const [payload, setPayload] = useState(initialPayload);
  const [sourceSlug, setSourceSlug] = useState(initialPayload?.source?.slug ?? initialSources[0]?.slug ?? "");
  const [chapterIndex, setChapterIndex] = useState(initialPayload?.selectedChapterIndex ?? 1);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploadLanguage, setUploadLanguage] = useState<"auto" | "zh" | "en">("auto");
  const [uploadGenre, setUploadGenre] = useState<"auto" | "novel" | "prose" | "poetry">("auto");

  async function loadPayload(nextSlug: string, nextChapterIndex: number) {
    setPending("loading");
    setError(null);
    try {
      const response = await fetch(
        `/api/workbench/source?sourceSlug=${encodeURIComponent(nextSlug)}&chapterIndex=${nextChapterIndex}`,
      );
      const data = await readJson<WorkbenchPayload>(response);
      setPayload(data);
      setSourceSlug(nextSlug);
      setChapterIndex(data.selectedChapterIndex);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "加载失败");
    } finally {
      setPending(null);
    }
  }

  async function handleAnalyze() {
    if (!sourceSlug) {
      return;
    }
    setPending("analysis");
    setError(null);
    try {
      const response = await fetch("/api/workbench/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sourceSlug, chapterIndex }),
      });
      const data = await readJson<WorkbenchPayload>(response);
      setPayload(data);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "分析失败");
    } finally {
      setPending(null);
    }
  }

  async function handleGenerateAll() {
    if (!sourceSlug) {
      return;
    }
    setPending("generate");
    setError(null);
    try {
      const response = await fetch("/api/workbench/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sourceSlug,
          chapterIndex,
          targets: adaptationSlots.map((item) => item.key),
        }),
      });
      const data = await readJson<WorkbenchPayload>(response);
      setPayload(data);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "生成失败");
    } finally {
      setPending(null);
    }
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    if (!formData.get("file")) {
      return;
    }
    if (uploadLanguage !== "auto") {
      formData.set("language", uploadLanguage);
    }
    if (uploadGenre !== "auto") {
      formData.set("genre", uploadGenre);
    }

    setPending("upload");
    setError(null);
    try {
      const response = await fetch("/api/workbench/upload", {
        method: "POST",
        body: formData,
      });
      const data = await readJson<{
        sourceSlug: string;
        payload: WorkbenchPayload;
      }>(response);
      const libraryResponse = await fetch("/api/workbench/library");
      const library = await readJson<{ sources: SourceOption[] }>(libraryResponse);
      setSources(library.sources);
      setPayload(data.payload);
      setSourceSlug(data.sourceSlug);
      setChapterIndex(data.payload.selectedChapterIndex);
      event.currentTarget.reset();
      setUploadLanguage("auto");
      setUploadGenre("auto");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "上传失败");
    } finally {
      setPending(null);
    }
  }

  const chapters = payload?.chapters ?? [];
  const methodStages = buildMethodStages(payload);
  const versionDigests = buildVersionDigests(payload);
  const versionDigestMap = new Map(versionDigests.map((item) => [item.key, item] as const));
  const matrixSummary = summarizeMatrix(payload);
  const adaptationBatch = payload?.adaptationBatch ?? null;

  return (
    <section className="section workbench-section">
      <div className="section-head compact">
        <h2>工作台</h2>
      </div>

      <div className="workbench-toolbar">
        <form className="upload-panel surface-ivory" onSubmit={handleUpload}>
          <p className="panel-label">上传文本</p>
          <div className="control-row">
            <input className="file-input" type="file" name="file" accept=".txt" />
            <select
              className="select-control"
              value={uploadLanguage}
              onChange={(event: ChangeEvent<HTMLSelectElement>) =>
                setUploadLanguage(event.target.value as "auto" | "zh" | "en")
              }
            >
              <option value="auto">自动识别</option>
              <option value="zh">中文</option>
              <option value="en">英文</option>
            </select>
            <select
              className="select-control"
              value={uploadGenre}
              onChange={(event: ChangeEvent<HTMLSelectElement>) =>
                setUploadGenre(event.target.value as "auto" | "novel" | "prose" | "poetry")
              }
            >
              <option value="auto">文体自动</option>
              <option value="novel">小说</option>
              <option value="prose">散文</option>
              <option value="poetry">诗歌</option>
            </select>
            <button className="action-button secondary" type="submit" disabled={pending !== null}>
              {pending === "upload" ? "上传中" : "上传"}
            </button>
          </div>
        </form>

        <div className="control-panel surface-blue">
          <p className="panel-label">单元控制</p>
          <div className="control-row">
            <select
              className="select-control"
              value={sourceSlug}
              onChange={async (event) => {
                const nextSlug = event.target.value;
                await loadPayload(nextSlug, 1);
              }}
            >
              {sources.map((source) => (
                <option key={source.slug} value={source.slug}>
                  {source.title}
                </option>
              ))}
            </select>
            <select
              className="select-control"
              value={chapterIndex}
              onChange={async (event) => {
                const nextChapterIndex = Number(event.target.value);
                await loadPayload(sourceSlug, nextChapterIndex);
              }}
            >
              {chapters.map((chapter) => (
                <option key={chapter.chapterIndex} value={chapter.chapterIndex}>
                  {chapter.unitIndex}. {chapter.unitTitle}
                </option>
              ))}
            </select>
            <button className="action-button" type="button" onClick={handleAnalyze} disabled={pending !== null}>
              {pending === "analysis" ? "分析中" : "跑分析"}
            </button>
            <button className="action-button" type="button" onClick={handleGenerateAll} disabled={pending !== null}>
              {pending === "generate" ? "生成中" : "生成四版"}
            </button>
          </div>
        </div>
      </div>

      <div className="status-bar">
        <span>文本：{titleForSource(payload?.source ?? null)}</span>
        <span>文体：{genreLabel(payload?.genre)}</span>
        <span>
          {payload?.unitLabel ?? "文本单元"}：{payload?.unitTitle ?? "未选择"}
        </span>
        <span>切分：{segmentationLabel(payload?.segmentationMode)}</span>
        <span>状态：{statusLabel(pending)}</span>
        {error ? <span className="status-error">错误：{error}</span> : null}
      </div>

      <div className="summary-strip">
        <article className="summary-tile surface-blue summary-band">
          <span>四版进度</span>
          <strong>
            {matrixSummary.readyVersions}/{matrixSummary.totalVersions}
          </strong>
        </article>
        <article className="summary-tile surface-blue summary-band">
          <span>场面数</span>
          <strong>{matrixSummary.totalScenes}</strong>
        </article>
        <article className="summary-tile surface-blue summary-band">
          <span>修订目标</span>
          <strong>{matrixSummary.critiqueActions}</strong>
        </article>
        <article className="summary-tile surface-blue summary-band">
          <span>已回应</span>
          <strong>{matrixSummary.addressedActions}</strong>
        </article>
      </div>

      {adaptationBatch ? (
        <div className="summary-strip performance-strip">
          <article className="summary-tile surface-ivory summary-band">
            <span>旧链路估算</span>
            <strong>{formatDuration(adaptationBatch.serial_estimate_ms)}</strong>
          </article>
          <article className="summary-tile surface-blue summary-band">
            <span>当前批量</span>
            <strong>{formatDuration(adaptationBatch.duration_ms)}</strong>
          </article>
          <article className="summary-tile surface-red summary-band">
            <span>预计提速</span>
            <strong>{formatSpeedup(adaptationBatch.speedup_ratio)}</strong>
          </article>
          <article className="summary-tile surface-ivory summary-band">
            <span>并发数</span>
            <strong>{adaptationBatch.max_workers}</strong>
          </article>
        </div>
      ) : null}

      <div className="section-head compact workbench-head">
        <h2>方法</h2>
      </div>

      <div className="method-grid">
        {methodStages.map((stage) => (
          <article key={stage.title} className={`method-card ${stage.state} tone-${stage.tone}`}>
            <p className="panel-label">{stage.title}</p>
            <h3>{stage.detail}</h3>
            <div className="method-meta">
              {stage.meta.map((item, index) => (
                <span key={`${stage.title}-${index}`}>{item}</span>
              ))}
            </div>
          </article>
        ))}
      </div>

      <div className="section-head compact workbench-head">
        <h2>版本概览</h2>
      </div>

      <div className="version-summary-grid">
        {versionDigests.map((version) => (
          <article
            key={version.key}
            className={`version-summary-card ${version.modeLabel === "戏剧" ? "surface-red" : "surface-blue"}${version.ready ? " ready" : ""}`}
          >
            <div className="adaptation-topline">
              <p className="panel-label">{version.label}</p>
              <span className="version-chip">{version.promptVersion}</span>
            </div>
            <h3>{version.strategyLabel}</h3>
            <p className="summary-copy">{version.strategyFocus}</p>
            <p className="signature-copy">{version.signatureChoice}</p>
            <div className="version-stat-row">
              <span>{version.modeLabel}</span>
              <span>{version.sceneCount} 场</span>
              <span>{version.outputChars} 字</span>
              <span>{version.critiqueResponseCount} 条回应</span>
            </div>
            <div className="decision-badges">
              <span>留 {version.decisionCounts.retain}</span>
              <span>压 {version.decisionCounts.compress}</span>
              <span>改 {version.decisionCounts.rewrite}</span>
              <span>注 {version.productionNoteCount}</span>
            </div>
            {version.durationMs !== null ? (
              <div className="run-meta compact-run-meta">
                <span>{formatDuration(version.durationMs)}</span>
                <span>请求 {formatDuration(version.requestMs)}</span>
                {version.repairAttempted ? (
                  <span>
                    修复 {formatDuration(version.repairRequestMs)}
                  </span>
                ) : null}
              </div>
            ) : null}
          </article>
        ))}
      </div>

      <div className="workbench-grid">
        <article className="workbench-card original-card surface-ivory">
          <p className="panel-label">原文</p>
          <h3>{payload?.unitTitle ?? "文本单元未加载"}</h3>
          <div className="scroll-body prose-block">
            <pre>{payload?.unitContent ?? ""}</pre>
          </div>
        </article>

        <article className="workbench-card analysis-card surface-blue">
          <p className="panel-label">结构</p>
          <h3>{payload?.analysis?.dramatic_question ?? "等待分析"}</h3>
          <p className="summary-copy">
            {payload?.analysis?.summary ?? "当前文本单元还没有结构化分析。"}
          </p>
          <div className="tag-row">
            {(payload?.analysis?.themes ?? []).map((theme, index) => (
              <span key={`theme-${index}`} className="tag">
                {theme}
              </span>
            ))}
          </div>
          {payload?.analysis?.genre_profile ? (
            <div className="analysis-lens-grid">
              <div className="analysis-lens-card">
                <span className="small-label">成立方式</span>
                <strong>{payload.analysis.genre_profile.interpretive_axis}</strong>
                <p>{payload.analysis.genre_profile.structural_driver}</p>
                <p>{payload.analysis.genre_profile.speaker_position}</p>
              </div>
              <div className="analysis-lens-card">
                <span className="small-label">转译入口</span>
                <strong>{payload.analysis.genre_profile.medium_bridge}</strong>
                <ul className="plain-list compact-list">
                  {payload.analysis.genre_profile.theatre_entry_points.map((item, index) => (
                    <li key={`theatre-entry-${index}`}>舞台：{item}</li>
                  ))}
                  {payload.analysis.genre_profile.screen_entry_points.map((item, index) => (
                    <li key={`screen-entry-${index}`}>影像：{item}</li>
                  ))}
                </ul>
              </div>
              <div className="analysis-lens-card">
                <span className="small-label">意象与风险</span>
                <div className="tag-row compact-tags">
                  {payload.analysis.genre_profile.image_system.map((item, index) => (
                    <span key={`image-${index}`} className="motif-pill">
                      {item}
                    </span>
                  ))}
                </div>
                <p>{payload.analysis.genre_profile.rhythm_profile}</p>
                <ul className="plain-list compact-list">
                  {payload.analysis.genre_profile.transfer_risks.map((item, index) => (
                    <li key={`risk-${index}`}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : null}
          {payload?.runs.analysis ? (
            <div className="run-meta">
              <span>{formatPromptVersionLabel(payload.runs.analysis.prompt_version)}</span>
              <span>{payload.runs.analysis.model_used}</span>
              <span>{formatDuration(payload.runs.analysis.duration_ms)}</span>
              <span>{payload.runs.analysis.usage.total_tokens ?? 0} 词元</span>
            </div>
          ) : null}
        </article>

        <article className="workbench-card critique-card surface-red">
          <p className="panel-label">批评</p>
          <h3>{payload?.critique?.overall_verdict ?? "等待批评"}</h3>
          {payload?.critique?.genre_assessment ? (
            <div className="critique-lens-grid">
              <div className="analysis-lens-card">
                <span className="small-label">文体诊断</span>
                <strong>{payload.critique.genre_assessment.genre_alignment_score}/10</strong>
                <p>{payload.critique.genre_assessment.genre_verdict}</p>
              </div>
              <div className="analysis-lens-card">
                <span className="small-label">保留部分</span>
                <ul className="plain-list compact-list">
                  {payload.critique.genre_assessment.preserved_elements.map((item, index) => (
                    <li key={`preserved-${index}`}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="analysis-lens-card">
                <span className="small-label">偏差与压力</span>
                <ul className="plain-list compact-list">
                  {payload.critique.genre_assessment.distorted_elements.map((item, index) => (
                    <li key={`distorted-${index}`}>偏差：{item}</li>
                  ))}
                  {payload.critique.genre_assessment.theatre_pressure_points.map((item, index) => (
                    <li key={`theatre-pressure-${index}`}>舞台：{item}</li>
                  ))}
                  {payload.critique.genre_assessment.screen_pressure_points.map((item, index) => (
                    <li key={`screen-pressure-${index}`}>影像：{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : null}
          <ul className="plain-list">
            {(payload?.critique?.revision_actions ?? []).map((item, index) => (
              <li key={`revision-${index}`}>{item}</li>
            ))}
          </ul>
          {payload?.runs.critique ? (
            <div className="run-meta">
              <span>{formatPromptVersionLabel(payload.runs.critique.prompt_version)}</span>
              <span>{payload.runs.critique.model_used}</span>
              <span>{formatDuration(payload.runs.critique.duration_ms)}</span>
              <span>{payload.runs.critique.usage.total_tokens ?? 0} 词元</span>
            </div>
          ) : null}
        </article>
      </div>

      <div className="section-head compact workbench-head">
        <h2>四版</h2>
      </div>

      <div className="adaptation-grid">
        {adaptationSlots.map(({ key, label, tone }) => {
          const adaptation = payload?.adaptations[key] ?? null;
          const run = payload?.runs.adaptations[key] ?? null;
          const digest = versionDigestMap.get(key) ?? null;

          return (
            <article key={key} className={`adaptation-card surface-${tone}`}>
              <div className="adaptation-topline">
                <p className="panel-label">{label}</p>
                {run ? <span className="version-chip">{formatPromptVersionLabel(run.prompt_version)}</span> : null}
              </div>
              <h3>{adaptation?.strategy_label ?? "等待生成"}</h3>
              <p className="summary-copy">
                {adaptation?.strategy_focus ?? "当前版本还没有生成结果。"}
              </p>
              {adaptation ? (
                <>
                  <p className="signature-copy">{adaptation.signature_choice}</p>
                  <div className="decision-grid">
                    <div>
                      <span>保留</span>
                      <ul>
                        {adaptation.decision_log.retain.map((item, index) => (
                          <li key={`${key}-retain-${index}`}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <span>压缩</span>
                      <ul>
                        {adaptation.decision_log.compress.map((item, index) => (
                          <li key={`${key}-compress-${index}`}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <span>改写</span>
                      <ul>
                        {adaptation.decision_log.rewrite.map((item, index) => (
                          <li key={`${key}-rewrite-${index}`}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                  {adaptation.translation_actions ? (
                    <div className="translation-grid">
                      <div className="translation-card">
                        <span className="small-label">保留</span>
                        <ul className="plain-list compact-list">
                          {adaptation.translation_actions.preserve.map((item, index) => (
                            <li key={`${key}-preserve-${index}`}>{item}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="translation-card">
                        <span className="small-label">扩写</span>
                        <ul className="plain-list compact-list">
                          {adaptation.translation_actions.expand.map((item, index) => (
                            <li key={`${key}-expand-${index}`}>{item}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="translation-card">
                        <span className="small-label">挪移</span>
                        <ul className="plain-list compact-list">
                          {adaptation.translation_actions.shift.map((item, index) => (
                            <li key={`${key}-shift-${index}`}>{item}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="translation-card">
                        <span className="small-label">具象化</span>
                        <ul className="plain-list compact-list">
                          {adaptation.translation_actions.embody.map((item, index) => (
                            <li key={`${key}-embody-${index}`}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  ) : null}
                  <div className="response-panel">
                    <span className="small-label">回应批评</span>
                    <ul className="plain-list compact-list">
                      {adaptation.critique_response.map((item, index) => (
                        <li key={`${key}-response-${index}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <h4 className="mini-title">{adaptation.adaptation_premise}</h4>
                  <p className="summary-copy">{adaptation.adaptation_thesis}</p>
                  <p className="rationale-copy">{adaptation.version_rationale}</p>
                  <div className="tag-row">
                    {adaptation.tone_keywords.map((keyword, index) => (
                      <span key={`${key}-tone-${index}`} className="motif-pill">
                        {keyword}
                      </span>
                    ))}
                  </div>
                  <div className="outline-list">
                    {adaptation.scene_outline.map((scene, index) => (
                      <div key={`${key}-scene-${index}`} className="outline-item">
                        <strong>{scene.heading}</strong>
                        <span>{scene.conflict}</span>
                      </div>
                    ))}
                  </div>
                  <div className="scroll-body screenplay-block">
                    <pre>{adaptation.full_text}</pre>
                  </div>
                  <ul className="plain-list compact-list">
                    {adaptation.production_notes.map((item, index) => (
                      <li key={`${key}-note-${index}`}>{item}</li>
                    ))}
                  </ul>
                </>
              ) : null}
              {run ? (
                <div className="run-meta">
                  <span>{run.model_used}</span>
                  <span>{formatDuration(run.duration_ms)}</span>
                  <span>请求 {formatDuration(run.request_ms)}</span>
                  <span>{run.usage.total_tokens ?? 0} 词元</span>
                  {digest?.repairAttempted ? (
                    <span>修复 {formatDuration(digest.repairRequestMs)}</span>
                  ) : (
                    <span>直接通过</span>
                  )}
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </section>
  );
}
