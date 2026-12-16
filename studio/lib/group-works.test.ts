import assert from "node:assert/strict";
import { flattenAssets, pathsSharedAcrossWorks } from "./group-works";
import type { CatalogFile } from "./types";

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

console.log("group-works.test.ts ok");
