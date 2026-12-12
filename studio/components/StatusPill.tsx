export function StatusPill({ status }: { status: string }) {
  const cls = `status-pill status-${String(status || "todo").replace(/\s+/g, "_")}`;
  return <span className={cls}>{status}</span>;
}
