"use client";

import { startTransition, useDeferredValue, useState } from "react";

import type { DashboardData, FeaturedChapter } from "@/lib/project-data";
import type { SourceOption, WorkbenchPayload } from "@/lib/workspace-data";
import { WorkbenchConsole } from "@/components/workbench-console";

type PathMode = "theatre" | "screen";

const sourceNames: Record<string, string> = {
  "zh-shijing-selected": "诗经选",
  "zh-songci-selected": "宋词选",
  "zh-youmengying-selected": "幽梦影选",
  "en-nature": "Nature",
  "zh-hongloumeng": "红楼梦",
  "en-frankenstein": "Frankenstein",
};

function genreLabel(genre: FeaturedChapter["analysis"]["genre"]) {
  switch (genre) {
    case "poetry":
      return "诗歌";
    case "prose":
      return "散文";
    case "novel":
      return "小说";
    default:
      return "文本";
  }
}

function scoreTone(score: number) {
  if (score >= 8) {
    return "strong";
  }
  if (score >= 6) {
    return "steady";
  }
  return "fragile";
}

function sourceLabel(slug: string) {
  return sourceNames[slug] ?? slug;
}

function sampleTone(genre: FeaturedChapter["analysis"]["genre"]) {
  switch (genre) {
    case "novel":
      return "blue";
    case "prose":
      return "ivory";
    case "poetry":
      return "red";
    default:
      return "ivory";
  }
}

function activePathCopy(sample: FeaturedChapter, pathMode: PathMode) {
  if (pathMode === "theatre") {
    return {
      title: sample.analysis.theatre_adaptation.core_action,
      body: sample.analysis.theatre_adaptation.dialogue_pressure,
      bullets: sample.analysis.theatre_adaptation.playable_units,
      risks: sample.analysis.theatre_adaptation.theatre_risks,
      eyebrow: "舞台",
    };
  }
  return {
    title: sample.analysis.screen_adaptation.sequence_goal,
    body: sample.analysis.screen_adaptation.sound_strategy,
    bullets: sample.analysis.screen_adaptation.cinematic_scenes,
    risks: sample.analysis.screen_adaptation.screen_risks,
    eyebrow: "银幕",
  };
}

export function DashboardExperience({
  data,
  initialSources,
  initialWorkbench,
}: {
  data: DashboardData;
  initialSources: SourceOption[];
  initialWorkbench: WorkbenchPayload | null;
}) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [pathMode, setPathMode] = useState<PathMode>("theatre");
  const deferredIndex = useDeferredValue(selectedIndex);
  const samples = data.featuredChapters;
  const activeSample = samples[deferredIndex] ?? samples[0] ?? null;
  const pathCopy = activeSample ? activePathCopy(activeSample, pathMode) : null;

  return (
    <main className="shell">
      <div className="background-stack" aria-hidden="true">
        <div className="background-noise" />
        <div className="background-grid" />
        <div className="background-dunes" />
        <div className="background-fog" />
      </div>

      <section className="masthead">
        <div className="masthead-copy surface-blue">
          <h1>镜场</h1>
          <p className="hero-lead">
            一个面向戏剧与影视改编的叙事转译系统。它把改编中的判断、偏差、批评与修正显影出来，服务于创作与研究。
          </p>
        </div>

        <div className="survey-panel surface-ivory">
          <p className="panel-label">现场</p>
          <div className="metric-grid">
            <article>
              <span>语料规模</span>
              <strong>{data.corpus ? `${data.corpus.total_mb} MB` : "未加载"}</strong>
            </article>
            <article>
              <span>公版文本</span>
              <strong>{data.corpus?.total_books ?? 0}</strong>
            </article>
            <article>
              <span>结构分析</span>
              <strong>{data.analysisCount}</strong>
            </article>
            <article>
              <span>严苛批评</span>
              <strong>{data.critiqueCount}</strong>
            </article>
          </div>
        </div>
      </section>

      <section className="section scout-section">
        <div className="section-head compact">
          <h2>样本</h2>
        </div>
        <div className="sample-rail" role="tablist" aria-label="文本样本">
          {samples.map((sample, index) => {
            const isActive = index === deferredIndex;
            const critique = sample.critique;
            return (
              <button
                key={`${sample.analysis.source_slug}-${sample.analysis.chapter_index ?? index}-${sample.analysis.chapter_title}`}
                type="button"
                className={`sample-button tone-${sampleTone(sample.analysis.genre)}${isActive ? " active" : ""}`}
                onClick={() =>
                  startTransition(() => {
                    setSelectedIndex(index);
                  })
                }
                role="tab"
                aria-selected={isActive}
              >
                <span className="sample-source">{sourceLabel(sample.analysis.source_slug)}</span>
                <span className="sample-title">
                  {genreLabel(sample.analysis.genre)} / {sample.analysis.unit_title ?? sample.analysis.chapter_title}
                </span>
                <span className="sample-question">{sample.analysis.dramatic_question}</span>
                {critique ? (
                  <span className="sample-score">
                    戏剧 {critique.theatre_score} / 影视 {critique.screen_score}
                  </span>
                ) : (
                  <span className="sample-score">批评结果待生成</span>
                )}
              </button>
            );
          })}
        </div>
      </section>

      {activeSample ? (
        <>
          <section className="section citadel">
            <div className="citadel-copy surface-blue">
              <h2>{activeSample.analysis.unit_title ?? activeSample.analysis.chapter_title}</h2>
              <p className="citadel-question">{activeSample.analysis.dramatic_question}</p>
              <p className="citadel-summary">{activeSample.analysis.summary}</p>
              <div className="tag-row">
                {activeSample.analysis.themes.map((theme) => (
                  <span key={theme} className="tag">
                    {theme}
                  </span>
                ))}
              </div>
            </div>

            <aside className="pressure-panel surface-red">
              <p className="panel-label">压力</p>
              {activeSample.critique ? (
                <>
                  <div className="critique-scores">
                    <div>
                      <span>戏剧</span>
                      <strong>{activeSample.critique.theatre_score}</strong>
                    </div>
                    <div>
                      <span>影视</span>
                      <strong>{activeSample.critique.screen_score}</strong>
                    </div>
                    <div>
                      <span>结构</span>
                      <strong>{activeSample.critique.structural_clarity_score}</strong>
                    </div>
                    <div>
                      <span>解释压力</span>
                      <strong>{activeSample.critique.exposition_pressure_score}</strong>
                    </div>
                  </div>
                  <p className="critique-verdict">{activeSample.critique.overall_verdict}</p>
                  <div className="score-row">
                    <span className={`score-pill ${scoreTone(activeSample.critique.theatre_score)}`}>
                      戏剧 {activeSample.critique.theatre_score}/10
                    </span>
                    <span className={`score-pill ${scoreTone(activeSample.critique.screen_score)}`}>
                      影视 {activeSample.critique.screen_score}/10
                    </span>
                    <span
                      className={`score-pill warning-${scoreTone(
                        11 - activeSample.critique.exposition_pressure_score,
                      )}`}
                    >
                      解释负担 {activeSample.critique.exposition_pressure_score}/10
                    </span>
                  </div>
                </>
              ) : (
                <p className="critique-verdict">该样本尚未生成严苛批评。</p>
              )}
            </aside>
          </section>

          <section className="section duality-section">
            <div className="path-switch" role="tablist" aria-label="改编路径">
              <button
                type="button"
                className={`path-tab${pathMode === "theatre" ? " active" : ""}`}
                onClick={() =>
                  startTransition(() => {
                    setPathMode("theatre");
                  })
                }
                role="tab"
                aria-selected={pathMode === "theatre"}
              >
                戏剧
              </button>
              <button
                type="button"
                className={`path-tab${pathMode === "screen" ? " active" : ""}`}
                onClick={() =>
                  startTransition(() => {
                    setPathMode("screen");
                  })
                }
                role="tab"
                aria-selected={pathMode === "screen"}
              >
                影视
              </button>
            </div>

            {pathCopy ? (
              <div className="duality-grid">
                <article className={`path-card ${pathMode}`}>
                  <p className="panel-label">{pathCopy.eyebrow}</p>
                  <h3>{pathCopy.title}</h3>
                  <p>{pathCopy.body}</p>
                  <div className="dual-columns">
                    <div>
                      <span className="small-label">单元</span>
                      <ul className="plain-list">
                        {pathCopy.bullets.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <span className="small-label">风险</span>
                      <ul className="plain-list">
                        {pathCopy.risks.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </article>

                <article className="judgment-card surface-ivory">
                  <p className="panel-label">取舍</p>
                  <div className="judgment-grid alt">
                    <div>
                      <span>保留</span>
                      <ul>
                        {activeSample.analysis.adaptation_judgment.keep.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <span>压缩</span>
                      <ul>
                        {activeSample.analysis.adaptation_judgment.compress.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <span>重构</span>
                      <ul>
                        {activeSample.analysis.adaptation_judgment.reframe.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </article>
              </div>
            ) : null}
          </section>

          <section className="section findings-grid">
            <article className="findings-card surface-red">
              <p className="panel-label">修订</p>
              <ul className="plain-list">
                {(activeSample.critique?.revision_actions ?? []).map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
            <article className="findings-card surface-ivory">
              <p className="panel-label">人物与意象</p>
              <div className="motif-row">
                {activeSample.analysis.screen_adaptation.visual_motifs.map((item) => (
                  <span key={item} className="motif-pill">
                    {item}
                  </span>
                ))}
              </div>
              <div className="character-stack">
                {activeSample.analysis.characters.slice(0, 4).map((character) => (
                  <div key={character.name} className="character-card">
                    <p>{character.name}</p>
                    <span>{character.role_in_chapter}</span>
                    <small>{character.action}</small>
                  </div>
                ))}
              </div>
            </article>
          </section>

          <section className="section">
            <div className="section-head compact">
              <h2>{activeSample.analysis.genre === "poetry" ? "意象推进" : activeSample.analysis.genre === "prose" ? "段落推进" : "事件推进"}</h2>
            </div>
            <div className="timeline">
              {activeSample.analysis.events.map((event) => (
                <article key={`${event.order}-${event.description}`} className="timeline-item surface-blue">
                  <span className="timeline-index">{String(event.order).padStart(2, "0")}</span>
                  <div>
                    <p className="timeline-title">{event.description}</p>
                    <p className="timeline-meta">
                      {event.location} / {event.time_hint} / 冲突 {event.conflict_level}/5
                    </p>
                    <p className="timeline-value">{event.adaptation_value}</p>
                  </div>
                </article>
              ))}
            </div>
          </section>
        </>
      ) : null}

      <WorkbenchConsole initialSources={initialSources} initialPayload={initialWorkbench} />
    </main>
  );
}
