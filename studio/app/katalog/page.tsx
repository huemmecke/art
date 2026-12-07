import { MotifGrid } from "@/components/MotifGrid";
import { Shell } from "@/components/Shell";
import { loadCatalog } from "@/lib/catalog";

export const dynamic = "force-dynamic";

export default function KatalogPage() {
  const { catalog } = loadCatalog();
  const works = catalog.works || [];
  return (
    <Shell workCount={works.length}>
      <MotifGrid works={works} />
    </Shell>
  );
}
