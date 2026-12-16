import assert from "node:assert/strict";
import {
  draftKeysForMembers,
  flattenAssets,
  isAssetSessionBlocked,
  pathsSharedAcrossWorks,
} from "./group-works";
import type { CatalogFile, FlatAsset } from "./types";

const catalog: CatalogFile = {
  works: [
    {
      work_id: "MH-2023-AAAA1111",
      catalog: { title: "A" },
      creation_year: { value: 2023 },
      members: {
        stills: [{ asset_id: "MH-2023-AAAA1111", path: "work/ready/MH-2023-AAAA1111.jpg" }],
        videos: [
          {
            asset_id: "MH-2023-AAAA1111__video1",
            path: "work/ready/MH-2023-AAAA1111.mp4",
            role: "video",
          },
        ],
        framed: [],
      },
    },
    {
      work_id: "MH-2021-XNWJ51K7",
      catalog: { title: "Dup" },
      creation_year: { value: 2021 },
      members: {
        stills: [
          { asset_id: "MH-2021-XNWJ51K7", path: "work/ready/MH-2023-AAAA1111.jpg" },
          { asset_id: "MH-2021-XNWJ51K7__v1", path: "work/ready/MH-2021-XNWJ51K7__v1.jpg" },
        ],
        videos: [],
        framed: [],
      },
    },
  ],
};

const assets = flattenAssets(catalog);
assert.equal(assets.length, 4);
assert.ok(assets.some((a) => a.work_id === "MH-2023-AAAA1111"));
assert.ok(assets.some((a) => a.kind === "video"));
assert.ok(assets.every((a) => a.key.includes("::")));

const dupes = pathsSharedAcrossWorks(assets);
assert.ok(dupes.has("work/ready/MH-2023-AAAA1111.jpg"));
assert.deepEqual(dupes.get("work/ready/MH-2023-AAAA1111.jpg"), [
  "MH-2021-XNWJ51K7",
  "MH-2023-AAAA1111",
]);

const sticky = assets.find((a) => a.asset_id === "MH-2021-XNWJ51K7") as FlatAsset;
const blockedPaths = new Set([sticky.path]);
const blockedIds = new Set([sticky.asset_id]);
assert.equal(isAssetSessionBlocked(sticky, blockedPaths, blockedIds), true);
const xMembers = assets.filter((a) => a.work_id === "MH-2021-XNWJ51K7");
const keys = draftKeysForMembers(xMembers, blockedPaths, blockedIds);
assert.equal(keys.includes(sticky.key), false);
assert.equal(keys.length, 1);

console.log("group-works.test.ts ok");
