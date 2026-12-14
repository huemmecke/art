import assert from "node:assert/strict";
import { flattenAssets } from "./group-works";
import type { CatalogFile } from "./types";

const catalog: CatalogFile = {
  works: [
    {
      work_id: "MH-2023-AAAA1111",
      catalog: { title: "A" },
      creation_year: { value: 2023 },
      members: {
        stills: [{ asset_id: "MH-2023-AAAA1111", path: "work/ready/MH-2023-AAAA1111.jpg" }],
        videos: [{ asset_id: "MH-2023-AAAA1111__video1", path: "work/ready/MH-2023-AAAA1111.mp4", role: "video" }],
        framed: [],
      },
    },
  ],
};

const assets = flattenAssets(catalog);
assert.equal(assets.length, 2);
assert.equal(assets[0].work_id, "MH-2023-AAAA1111");
assert.ok(assets.some((a) => a.kind === "video"));
assert.ok(assets.every((a) => a.key.includes("::")));
console.log("group-works.test.ts ok");
