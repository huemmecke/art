import { KatalogClient } from "@/components/KatalogClient";
import { Shell } from "@/components/Shell";
import { archiveProfileForUi, loadArchiveProfile } from "@/lib/archive-profile";

export const dynamic = "force-dynamic";

export default function KatalogPage() {
  const profile = archiveProfileForUi(loadArchiveProfile());
  return (
    <Shell>
      <KatalogClient profile={profile} />
    </Shell>
  );
}
