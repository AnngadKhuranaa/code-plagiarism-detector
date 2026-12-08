export interface Point {
  x: number;
  y: number;
}

/**
 * Deterministic force-directed layout for one small cluster: start on a circle (so
 * the same data always draws the same picture), relax with repulsion between all
 * nodes and springs along edges, then fit into a box of the given half-extents.
 * Pure, so it is testable without a DOM.
 */
export function layoutCluster(
  ids: number[],
  edges: { a: number; b: number }[],
  halfWidth: number,
  halfHeight: number,
): Map<number, Point> {
  const n = ids.length;
  const pos = ids.map((_, i) => ({
    x: Math.cos((2 * Math.PI * i) / n),
    y: Math.sin((2 * Math.PI * i) / n),
  }));
  const index = new Map(ids.map((id, i) => [id, i]));
  const links = edges.flatMap((e) => {
    const a = index.get(e.a);
    const b = index.get(e.b);
    return a === undefined || b === undefined ? [] : [[a, b] as const];
  });

  const ideal = 1.2 / Math.sqrt(Math.max(n, 1));
  let temperature = 0.2;
  for (let step = 0; step < 200 && n > 2; step++) {
    const move = pos.map(() => ({ x: 0, y: 0 }));
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const dx = pos[i].x - pos[j].x;
        const dy = pos[i].y - pos[j].y;
        const d = Math.hypot(dx, dy) || 0.01;
        const push = (ideal * ideal) / d;
        move[i].x += (dx / d) * push;
        move[i].y += (dy / d) * push;
        move[j].x -= (dx / d) * push;
        move[j].y -= (dy / d) * push;
      }
    }
    for (const [a, b] of links) {
      const dx = pos[a].x - pos[b].x;
      const dy = pos[a].y - pos[b].y;
      const d = Math.hypot(dx, dy) || 0.01;
      const pull = (d * d) / ideal;
      move[a].x -= (dx / d) * pull;
      move[a].y -= (dy / d) * pull;
      move[b].x += (dx / d) * pull;
      move[b].y += (dy / d) * pull;
    }
    for (let i = 0; i < n; i++) {
      const m = Math.hypot(move[i].x, move[i].y) || 1;
      const s = Math.min(m, temperature) / m;
      pos[i].x += move[i].x * s;
      pos[i].y += move[i].y * s;
    }
    temperature *= 0.97;
  }

  const extent = Math.max(...pos.map((p) => Math.max(Math.abs(p.x), Math.abs(p.y))), 1e-6);
  return new Map(
    ids.map((id, i) => [
      id,
      { x: (pos[i].x / extent) * halfWidth, y: (pos[i].y / extent) * halfHeight },
    ]),
  );
}
