import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import test from 'node:test';

const skillRoot = new URL('../skills/refas/', import.meta.url);
const read = (path) => fs.readFile(new URL(path, skillRoot), 'utf8');

test('production entry routes native authoring commands without legacy runtime routes', async () => {
  const [skill, project] = await Promise.all([read('SKILL.md'), read('references/production-project.md')]);
  assert.match(skill, /\]\(references\/production-project\.md\)/);
  assert.match(project, /scripts\/produce\.py run/);
  assert.match(project, /scripts\/produce\.py restore/);
  assert.match(skill, /`bpy`/);
  assert.match(skill, /inferred depth and engineered mechanisms/);
  for (const page of [skill, project]) {
    assert.doesNotMatch(page, /node scripts\/refas\.mjs|references\/INDEX\.md/);
  }
  assert.doesNotMatch(skill, /Optional 1\.x project compatibility|scripts\/refas-host\.mjs/);
});

test('single-view worked example demonstrates complete surfaces and functional continuity', async () => {
  const example = await fs.readFile(new URL('../legacy/v1/'+'references/single-view-volumetric-reasoning-example.md', import.meta.url), 'utf8');
  assert.match(example, /continuous front, side, rear, top, and bottom geometry/);
  assert.match(example, /measured shared profiles/);
  assert.match(example, /mesh integrity, per-component closure, and assembly separately/);
});

test('claim provenance stays scoped to explicit semantic propositions', async () => {
  const authority = await fs.readFile(new URL('../legacy/v1/references/inference-authority.md', import.meta.url), 'utf8');
  const workflow = await fs.readFile(new URL('../legacy/v1/references/workflow.md', import.meta.url), 'utf8');
  assert.match(authority, /For an explicitly governed semantic proposition/);
  assert.match(workflow, /Routine surface completion follows the shape hypothesis/);
  assert.match(authority, /\`forbidden\` records contradiction or a hard constraint/);
});
