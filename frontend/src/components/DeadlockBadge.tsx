const TEXT: Record<string, string> = {
  none: "No deadlock",
  suspected: "Deadlock suspected",
  confirmed: "Deadlock confirmed",
};

export default function DeadlockBadge({ status }: { status: string }) {
  return <span className={`badge ${status}`}>{TEXT[status] ?? status}</span>;
}
