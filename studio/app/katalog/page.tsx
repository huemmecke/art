import { MotifGrid } from "@/components/MotifGrid";
import { Shell } from "@/components/Shell";
import { archiveProfileForUi, loadArchiveProfile } from "@/lib/archive-profile";
import { loadCatalog } from "@/lib/catalog";

export const dynamic = "force-dynamic";

export default function KatalogPage() {
  const { catalog } = loadCatalog();
  const works = catalog.works || [];
  const profile = archiveProfileForUi(loadArchiveProfile());
  return (
    <Shell workCount={works.length}>
      <MotifGrid works={works} profile={profile} />
    </Shell>
  );
}
