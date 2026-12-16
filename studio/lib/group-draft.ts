import type { FlatAsset } from "@/lib/types";

/** Same file listed under more than one work_id — common after bad merges. */
export function pathsSharedAcrossWorks(assets: FlatAsset[]): Map<string, string[]> {
  const byPath = new Map<string, Set<string>>();
  for (const a of assets) {
    if (!a.path) continue;
    let set = byPath.get(a.path);
    if (!set) {
      set = new Set();
      byPath.set(a.path, set);
    }
    set.add(a.work_id);
  }
  const dups = new Map<string, string[]>();
  for (const [p, ids] of byPath) {
    if (ids.size > 1) dups.set(p, [...ids].sort());
  }
  return dups;
}

export function isAssetSessionBlocked(
  asset: Pick<FlatAsset, "path" | "asset_id">,
  blockedPaths: Set<string>,
  blockedAssetIds: Set<string>
): boolean {
  if (asset.path && blockedPaths.has(asset.path)) return true;
  if (asset.asset_id && blockedAssetIds.has(asset.asset_id)) return true;
  return false;
}

/** Draft keys for a work, skipping session-deselected path / asset_id. */
export function draftKeysForMembers(
  members: FlatAsset[],
  blockedPaths: Set<string> = new Set(),
  blockedAssetIds: Set<string> = new Set()
): string[] {
  return members
    .filter((m) => !isAssetSessionBlocked(m, blockedPaths, blockedAssetIds))
    .map((m) => m.key);
}
