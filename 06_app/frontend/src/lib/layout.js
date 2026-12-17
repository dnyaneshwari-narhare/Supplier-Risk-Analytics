/**
 * Layered (top-down tree) layout for a table-relationship graph.
 *  - Root = highest-degree node (fact tables win ties); BFS depth decides the row.
 *  - Within a row, nodes are ordered by their parent's position so children sit under their parent (no crossings in a tree).
 *  - Unconnected nodes go on their own bottom row.
 * Returns { pos: {id:{x,y}}, width, height } - the caller sizes the SVG viewBox from these. Pure => unit-testable.
 */
export function layeredLayout(nodes, edges, { nodeW = 160, nodeH = 42, gapX = 36, gapY = 84, pad = 28 } = {}) {
  if (!nodes.length) return { pos: {}, width: 2 * pad, height: 2 * pad };
  const ids = nodes.map((n) => n.id);
  const adj = Object.fromEntries(ids.map((id) => [id, []]));
  edges.forEach((e) => {
    if (adj[e.source] && adj[e.target] && e.source !== e.target) { adj[e.source].push(e.target); adj[e.target].push(e.source); }
  });
  const connected = ids.filter((id) => adj[id].length > 0);
  const isolated = ids.filter((id) => adj[id].length === 0);
  const rank = (id) => [-adj[id].length, id.startsWith("fact_") ? 0 : 1, id];
  const cmp = (a, b) => { const x = rank(a), y = rank(b); for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1; return 0; };

  const layers = [];               // array of arrays of ids
  const depth = {}, parent = {};
  [...connected].sort(cmp).forEach((root) => {
    if (root in depth) return;
    depth[root] = 0; const queue = [root];
    while (queue.length) {
      const cur = queue.shift();
      [...adj[cur]].sort(cmp).forEach((nb) => {
        if (!(nb in depth)) { depth[nb] = depth[cur] + 1; parent[nb] = cur; queue.push(nb); }
      });
    }
  });
  connected.forEach((id) => { (layers[depth[id]] ||= []).push(id); });
  // order each layer by parent's index in the previous layer (children grouped under parents)
  const order = {};
  layers.forEach((layer, d) => {
    if (d > 0) layer.sort((a, b) => (order[parent[a]] - order[parent[b]]) || cmp(a, b));
    else layer.sort(cmp);
    layer.forEach((id, i) => { order[id] = i; });
  });
  if (isolated.length) layers.push([...isolated].sort());

  const rowW = (n) => n * nodeW + (n - 1) * gapX;
  const inner = Math.max(...layers.map((l) => rowW(l.length)));
  const width = inner + 2 * pad;
  const height = layers.length * nodeH + (layers.length - 1) * gapY + 2 * pad;
  const pos = {};
  layers.forEach((layer, d) => {
    const start = pad + (inner - rowW(layer.length)) / 2;
    layer.forEach((id, i) => { pos[id] = { x: start + i * (nodeW + gapX) + nodeW / 2, y: pad + d * (nodeH + gapY) + nodeH / 2 }; });
  });
  return { pos, width, height, nodeW, nodeH };
}