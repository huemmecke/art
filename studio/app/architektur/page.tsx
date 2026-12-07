import { Shell } from "@/components/Shell";
import { loadCatalog } from "@/lib/catalog";

export const dynamic = "force-dynamic";

export default function ArchitekturPage() {
  const { catalog } = loadCatalog();
  return (
    <Shell workCount={(catalog.works || []).length}>
      <div className="board-section">
        <h2>Systemarchitektur</h2>
        <p>
          Interaktive Planungs-Grafik mit Detailinfos und Erweiterbarkeitspfaden liegt als
          Cursor-Canvas neben dem Chat. Im Repo: <code>studio/docs/architecture.md</code> und
          Pipeline-Specs unter <code>catalog/docs/</code>.
        </p>
        <div className="lanes" style={{ marginTop: "1.5rem" }}>
          <div className="lane">
            <h3>Lokaler Kern (Mac)</h3>
            <div className="item">
              <p>Ingest → Cluster → Vision (MLX) → IDs → Frontal → Studio (Next.js)</p>
            </div>
          </div>
          <div className="lane">
            <h3>Daten</h3>
            <div className="item">
              <p>
                <code>~/CatalogData/werkarchiv</code> · flat <code>work/ready/</code> · eine{" "}
                <code>catalog.json</code>
              </p>
            </div>
          </div>
          <div className="lane">
            <h3>Erweiterbar</h3>
            <div className="item">
              <p>WebP-Ableitungen · Hetzner ohne MLX · Website-Export · Artprints</p>
            </div>
          </div>
        </div>
      </div>
    </Shell>
  );
}
