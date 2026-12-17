import { radialLayout } from "../lib/layout.js";

const nodes = ["fact", "d1", "d2", "d3", "lonely"].map((id) => ({ id }));
const edges = [["fact", "d1"], ["fact", "d2"], ["fact", "d3"]].map(([source, target]) => ({ source, target }));

test("hub node is centred, leaves are on a ring, isolated nodes sit on the bottom row", () => {
  const p = radialLayout(nodes, edges, 900, 560);
  expect(Object.keys(p).sort()).toEqual(["d1", "d2", "d3", "fact", "lonely"]);
  expect(p.fact.x).toBe(450);
  const dist = (a) => Math.hypot((p[a].x - p.fact.x) / 1.45, p[a].y - p.fact.y);
  expect(Math.abs(dist("d1") - dist("d2"))).toBeLessThan(1e-6);
  expect(p.lonely.y).toBeGreaterThan(p.d1.y - 1);
  expect(p.lonely.y).toBe(520);
});

test("no overlapping nodes and all inside the viewbox", () => {
  const p = radialLayout(nodes, edges, 900, 560);
  Object.values(p).forEach(({ x, y }) => { expect(x).toBeGreaterThan(0); expect(x).toBeLessThan(900); expect(y).toBeGreaterThan(0); expect(y).toBeLessThan(560); });
  const pts = Object.values(p);
  for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) expect(Math.hypot(pts[i].x - pts[j].x, pts[i].y - pts[j].y)).toBeGreaterThan(30);
});

test("empty input", () => { expect(radialLayout([], [])).toEqual({}); });
