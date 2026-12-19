import assert from "node:assert/strict";
import { buildImageGroups } from "./video-assign";
import type { Work } from "./types";

const works: Work[] = [
  {
    work_id: "MH-2021-AAAA1111",
    creation_year: { value: 2021 },
    members: {
      stills: [
        { asset_id: "MH-2021-AAAA1111", path: "work/ready/MH-2021-AAAA1111.jpg", legacy_name: "IMG_1.jpg" },
        { asset_id: "MH-2021-AAAA1111__v1", path: "work/ready/MH-2021-AAAA1111__v1.jpg", legacy_name: "IMG_2.jpg" },
      ],
      framed: [],
      videos: [
        { asset_id: "MH-2021-AAAA1111", path: "work/ready/MH-2021-AAAA1111.mp4", legacy_name: "clip.mp4", role: "video" },
      ],
    },
  },
  {
    work_id: "MH-TEMP-video",
    members: {
      stills: [],
      framed: [],
      videos: [{ asset_id: "MH-TEMP-video", path: "work/ready/clip2.mp4", legacy_name: "clip2.mp4", role: "video" }],
    },
  },
];

const groups = buildImageGroups(works);
assert.equal(groups.length, 1);
assert.equal(groups[0].work_id, "MH-2021-AAAA1111");
assert.equal(groups[0].stills.length, 2);
assert.ok(groups[0].stills.every((s) => !s.path.endsWith(".mp4")));
console.log("video-assign.test.ts ok");
