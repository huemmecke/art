/** Studio-Media-URL. thumb=true → WebP-Preview unter derivatives/ wenn vorhanden. */
export function mediaUrl(
  filePath: string,
  opts?: { thumb?: boolean; assetId?: string }
) {
  const q = new URLSearchParams();
  q.set("path", filePath || "");
  if (opts?.thumb) q.set("thumb", "1");
  if (opts?.assetId) q.set("asset", opts.assetId);
  return `/api/media?${q.toString()}`;
}
