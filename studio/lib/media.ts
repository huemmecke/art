export function mediaUrl(filePath: string) {
  return `/api/media?path=${encodeURIComponent(filePath || "")}`;
}
