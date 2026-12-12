import { ProjectBoard } from "@/components/ProjectBoard";
import { Shell } from "@/components/Shell";
import { loadCatalog } from "@/lib/catalog";
import { loadPlan } from "@/lib/plan";

export const dynamic = "force-dynamic";

export default function ProjektPage() {
  const plan = loadPlan();
  const { catalog } = loadCatalog();
  return (
    <Shell workCount={(catalog.works || []).length}>
      <ProjectBoard plan={plan} />
    </Shell>
  );
}
