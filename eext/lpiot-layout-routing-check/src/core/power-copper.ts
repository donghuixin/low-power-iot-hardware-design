import type { Pt, Seg } from './geom';

// Keep the native-track detector in step with scripts/power_copper.py.
type Interval = [number, number];
function mergedRuns(runs: Interval[], span: number): Interval[] {
	const merged: Interval[] = [];
	for (const [a, b] of runs.sort((u, v) => u[0] - v[0])) {
		const previous = merged.at(-1);
		if (previous && a <= previous[1] + 0.002)
			previous[1] = Math.max(previous[1], b);
		else
			merged.push([a, b]);
	}
	return merged.filter(([a, b]) => b - a >= span);
}

function* commonSpans(rows: Interval[][], span: number): Generator<number> {
	const indices = rows.map(() => 0);
	while (rows.every((row, i) => indices[i] < row.length)) {
		const active = rows.map((row, i) => row[indices[i]]);
		const start = Math.max(...active.map(run => run[0]));
		const end = Math.min(...active.map(run => run[1]));
		if (end - start >= span)
			yield (end + start) / 2;
		active.forEach((run, i) => {
			if (run[1] === end)
				indices[i]++;
		});
	}
}

export function* duplicateTracks(segs: Seg[]): Generator<Pt> {
	type Stroke = { a: number; b: number; w: number; at: Pt };
	const groups = new Map<string, Stroke[]>();
	for (const [layer, x, y, endX, endY, width, arc] of segs) {
		if (arc || width <= 0 || (x === endX && y === endY))
			continue;
		const vertical = Math.abs(endY - y) > Math.abs(endX - x);
		const [a, b, c, d] = vertical ? [y, x, endY, endX] : [x, y, endX, endY];
		const slope = (d - b) / (c - a);
		const key = [layer, vertical, Math.round(slope * 1e10), Math.round((b - slope * a) * 1e8)].join(',');
		if (!groups.has(key))
			groups.set(key, []);
		groups.get(key)!.push({ a: Math.min(a, c), b: Math.max(a, c), w: width, at: [(x + endX) / 2, (y + endY) / 2] });
	}
	for (const group of groups.values()) {
		let active: Stroke[] = [];
		const reported = new Set<string>();
		for (const track of group.sort((u, v) => u.a - v.a || v.b - u.b || v.w - u.w)) {
			active = active.filter(prev => prev.b > track.a);
			if (active.some(prev => prev.b >= track.b && prev.w >= track.w)) {
				const key = [track.a, track.b].join(',');
				if (!reported.has(key)) {
					reported.add(key);
					yield track.at;
				}
			}
			else {
				active.push(track);
			}
		}
	}
}

export function* parallelTrackBands(segs: Seg[]): Generator<Pt> {
	const families = new Map<string, { ux: number; uy: number; width: number; lanes: Map<number, Interval[]> }>();
	for (const [, x, y, endX, endY, w, arc] of segs) {
		const dx = endX - x, dy = endY - y;
		if (arc || w <= 0 || Math.hypot(dx, dy) < 0.001)
			continue;
		const angle = Math.round(((Math.atan2(dy, dx) * 180 / Math.PI + 180) % 180) * 100) % 18000;
		const width = Math.round(w * 1000) / 1000;
		const key = `${angle}/${width}`;
		let family = families.get(key);
		if (!family) {
			const rad = angle * Math.PI / 18000;
			family = { ux: Math.cos(rad), uy: Math.sin(rad), width, lanes: new Map() };
			families.set(key, family);
		}
		const { ux, uy, lanes } = family;
		const lane = Math.round((ux * (y + endY) - uy * (x + endX)) * 500) / 1000;
		if (!lanes.has(lane))
			lanes.set(lane, []);
		const a = ux * x + uy * y, b = ux * endX + uy * endY;
		lanes.get(lane)!.push([Math.min(a, b), Math.max(a, b)]);
	}
	for (const { ux, uy, width, lanes } of families.values()) {
		const span = Math.max(2, 4 * width);
		const rows = [...lanes.entries()].sort(([a], [b]) => a - b)
			.map(([offset, runs]) => ({ offset, runs: mergedRuns(runs, span) })).filter(row => row.runs.length);
		for (let i = 0; i + 3 < rows.length; i++) {
			const band = rows.slice(i, i + 4);
			if (band.some((row, j) => j > 0 && row.offset - band[j - 1].offset > 1.5 * width + 0.002))
				continue;
			const mid = (band[0].offset + band[3].offset) / 2;
			for (const t of commonSpans(band.map(row => row.runs), span))
				yield [ux * t - uy * mid, uy * t + ux * mid];
		}
	}
}
