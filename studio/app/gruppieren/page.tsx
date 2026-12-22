import { GroupBoard } from "@/components/GroupBoard";
import { Shell } from "@/components/Shell";
import { loadCatalog } from "@/lib/catalog";

export const dynamic = "force-dynamic";

export default function GruppierenPage() {
  const { catalog } = loadCatalog();
  return (
    <Shell workCount={(catalog.works || []).length}>
      <GroupBoard />
    </Shell>
  );
}
