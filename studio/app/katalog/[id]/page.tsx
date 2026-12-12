import { notFound } from "next/navigation";
import { Shell } from "@/components/Shell";
import { WorkDetail } from "@/components/WorkDetail";
import { archiveProfileForUi, loadArchiveProfile } from "@/lib/archive-profile";
import { loadCatalog } from "@/lib/catalog";

export const dynamic = "force-dynamic";

type Params = { params: Promise<{ id: string }> };

export default async function WorkPage({ params }: Params) {
  const { id } = await params;
  const decoded = decodeURIComponent(id);
  const { catalog } = loadCatalog();
  const works = catalog.works || [];
  const work = works.find((w) => w.work_id === decoded);
  if (!work) notFound();
  const profile = archiveProfileForUi(loadArchiveProfile());
  return (
    <Shell workCount={works.length}>
      <WorkDetail initial={work} profile={profile} />
    </Shell>
  );
}
