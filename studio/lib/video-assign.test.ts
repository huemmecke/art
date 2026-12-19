import assert from "node:assert/strict";
import { buildImageGroupsFromNames, effectiveImageGroup, filenameGroupKey } from "./video-assign";

assert.equal(filenameGroupKey("IMG_0614.jpg"), "IMG_0614");
assert.equal(filenameGroupKey("IMG_0614 (2).jpg"), "IMG_0614");
assert.equal(filenameGroupKey("IMG_0614__v2.jpg"), "IMG_0614");
assert.equal(filenameGroupKey("IMG_0615.jpg"), "IMG_0615");
assert.notEqual(filenameGroupKey("IMG_0614.jpg"), filenameGroupKey("IMG_0615.jpg"));

const groups = buildImageGroupsFromNames([
  "IMG_0614.jpg",
  "IMG_0614 (2).jpg",
  "IMG_0999.jpg",
  "MH_print_fall01.jpg",
]);
assert.equal(groups.length, 3);
const cam = groups.find((g) => g.work_id === "IMG_0614");
assert.ok(cam);
assert.equal(cam!.stills.length, 2);
assert.ok(cam!.stills.every((s) => s.legacy_name.startsWith("IMG_0614")));
assert.equal(effectiveImageGroup("IMG_0614.jpg", {}), "IMG_0614");
assert.equal(effectiveImageGroup("IMG_0614.jpg", { "IMG_0614.jpg": null }), null);
assert.equal(effectiveImageGroup("IMG_0614.jpg", { "IMG_0614.jpg": "IMG_0999" }), "IMG_0999");
console.log("video-assign.test.ts ok");
