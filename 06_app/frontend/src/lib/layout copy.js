/**
 * Radial layout for a (mostly tree-shaped) table-relationship graph.
 * Highest-degree node sits in the centre; BFS depth decides the ring; unconnected nodes go on a bottom row.
 * Pure function => unit-testable.
 */
export function radialLayout(nodes, edges, width = 900, height = 560) {
  const pos = {};
  if (!nodes.length) return pos;
  const adj = Object.fromEntries(nodes.map((n) => [n.id, new Set()]));
  edges.forEach((e) => {
    if (adj[e.source] && adj[e.target]) { adj[e.source].add(e.target); adj[e.target].add(e.source); }
  });
  const connected = nodes.filter((n) => adj[n.id].size > 0);
  const isolated = nodes.filter((n) => adj[n.id].size === 0);
  const cx = width / 2;
  const cy = isolated.length && connected.length ? (height - 90) / 2 : height / 2;

  if (connected.length) {
    const root = [...connected].sort((a, b) => adj[b.id].size - adj[a.id].size)[0].id;
    const depth = { [root]: 0 };
    const queue = [root];
    while (queue.length) {
      const cur = queue.shift();
      adj[cur].forEach((nb) => { if (!(nb in depth)) { depth[nb] = depth[cur] + 1; queue.push(nb); } });
    }
    const maxD = Math.max(...Object.values(depth));
    const ringStep = Math.min(width, cy * 2) / 2 / Math.max(maxD + 0.4, 1.4);
    const rings = {};
    Object.entries(depth).forEach(([id, d]) => (rings[d] ||= []).push(id));
    Object.entries(rings).forEach(([d, ids]) => {
      const dd = Number(d);
      if (dd === 0) { pos[ids[0]] = { x: cx, y: cy }; return; }
      const r = ringStep * dd * (dd === 1 ? 1.25 : 1.1);
      ids.forEach((id, i) => {
        const a = (2 * Math.PI * i) / ids.length - Math.PI / 2 + dd * 0.35;
        pos[id] = { x: cx + r * 1.45 * Math.cos(a), y: cy + r * Math.sin(a) };
      });
    });
  }
  isolated.forEach((n, i) => {
    pos[n.id] = { x: ((i + 1) * width) / (isolated.length + 1), y: height - 40 };
  });
  return pos;
}
