import type { Seg } from '../src/core/geom';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { gate } from '../src/core/lint';

test('RTG-13 blocks exact duplicates independently of drawing direction', () => {
	const first: Seg = [0, 0, 0, 1, 0, 0.2, false];
	const normal: Seg[] = [first, [0, 1, 0, 2, 0, 0.2, false], [1, 0, 0, 1, 0, 0.2, false]];
	const hits = (segs: Seg[]) => gate({ layers: ['Top', 'Bottom'], nets: [{ name: 'SDA', segs, pads: [], vias: [] }] }).blocks.filter(v => v.rule === 'RTG-13');
	assert.equal(hits(normal).length, 0);
	assert.equal(hits([...normal, [0, 0.75, 0, 0.25, 0, 0.1, false]]).length, 1);
	assert.equal(hits([...normal, [0, 0.25, 0, 0.75, 0, 0.4, false]]).length, 0);
	assert.equal(hits([...normal, first, [0, 1, 0, 0, 0, 0.2, false]]).length, 1);
});

test('RTW-11 inspects native power tracks per net and per layer', () => {
	const lanes: Seg[] = [];
	for (let j = 0; j < 4; j++) {
		const y = 0.2 * j;
		for (let x = 0; x < 5; x++)
			lanes.push([0, j % 2 ? x + 1 : x, y, j % 2 ? x : x + 1, y, 0.25, false]);
	}
	const blocks = (segs: Seg[], name = 'VDD') => gate({
		layers: ['Top', 'Bottom'], nets: [{ name, pads: [], vias: [], segs, zone: true }],
	}).blocks.filter(v => v.rule === 'RTW-11');
	assert.equal(blocks(lanes)[0].sev, 'P0');
	assert.equal(blocks(lanes, 'USB_DP').length, 0);
	assert.equal(blocks(lanes.map(([l, x, y, x2, y2, w, a]) => [l, x, 10 * y, x2, 10 * y2, w, a])).length, 0);
	assert.equal(blocks([[0, 0, 0, 10, 0, 2, false]]).length, 0);
	assert.equal(blocks([]).length, 0);
});
