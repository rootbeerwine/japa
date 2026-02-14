function escapeCsv(value) {
  const str = String(value ?? "");
  if (str.includes(",") || str.includes("\n") || str.includes('"')) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function sessionsToCsv(sessions) {
  const header = "id,started_at,ended_at,total_count,rounds,beads";
  const rows = sessions.map((s) => [
    s.id,
    s.startedAt,
    s.endedAt,
    s.totalCount,
    s.rounds,
    s.beads,
  ].map(escapeCsv).join(","));
  return [header, ...rows].join("\n");
}

export function sessionsToDailyCsv(sessions) {
  const buckets = new Map();
  for (const session of sessions) {
    const day = new Date(session.startedAt).toISOString().slice(0, 10);
    buckets.set(day, (buckets.get(day) || 0) + (session.totalCount || 0));
  }

  const header = "date,total_count";
  const rows = [...buckets.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([day, total]) => `${day},${total}`);
  return [header, ...rows].join("\n");
}

export function downloadFile(filename, text, mimeType) {
  const blob = new Blob([text], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}