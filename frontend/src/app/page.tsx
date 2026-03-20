import { DashboardExperience } from "@/components/dashboard-experience";
import { getDashboardData } from "@/lib/project-data";
import { getWorkbenchPayload, listSourceOptions } from "@/lib/workspace-data";

export const dynamic = "force-dynamic";

export default async function Home() {
  const data = await getDashboardData();
  const sources = await listSourceOptions();
  const featuredSourceSlug = data.featuredChapters[0]?.analysis.source_slug;
  const preferredSource =
    sources.find((item) => item.slug === featuredSourceSlug) ??
    sources.find((item) => item.slug === "zh-shijing-selected") ??
    sources.find((item) => item.slug === "en-nature") ??
    sources[0] ??
    null;
  const initialSourceSlug = preferredSource?.slug ?? null;
  const initialWorkbench = initialSourceSlug
    ? await getWorkbenchPayload(initialSourceSlug, 1)
    : null;

  return (
    <DashboardExperience data={data} initialSources={sources} initialWorkbench={initialWorkbench} />
  );
}
