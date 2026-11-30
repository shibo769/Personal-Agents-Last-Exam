'use strict';

// Re-score the collected Harbor snapshots without starting Docker or calling a model.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { gunzipSync } = require('node:zlib');
const { createHash } = require('node:crypto');
const pkg = path.resolve(__dirname, '..');
const task = path.join(pkg, 'tasks/research-results-provenance');
const root = path.join(pkg, 'demo/research-results-provenance/evidence');
const json = file => JSON.parse(fs.readFileSync(file));
const { scoreSnapshot } = require(path.join(task, 'tests/test_outcomes.cjs'));
const workspace = path.join(task, 'environment/workspace/files');
const { assets } = json(path.join(workspace, 'catalog.json'));
const blobs = Object.fromEntries(assets.map(asset => [
  asset.asset_id, fs.readFileSync(path.join(workspace, asset.storage.path)).toString('base64'),
]));
const trusted = {
  seed: { data: json(path.join(workspace, 'seed.json')), bundle: { blobs } },
  history: json(path.join(task, 'context/user/history.json')),
  events: json(path.join(task, 'tests/event-fingerprints.json')),
};
for (const actor of ['oracle', 'nop']) {
  const dir = path.join(root, 'runs', actor);
  const job = json(path.join(dir, 'job-result.json'));
  assert.equal(job.stats.n_completed_trials, 1);
  assert.equal(job.stats.n_errored_trials, 0);
  const trial = json(path.join(dir, 'trial-result.json'));
  assert.equal(trial.exception_info, null);
  for (let i = 1; i <= 3; i++) {
    const step = path.join(dir, 's' + i);
    const bytes = gunzipSync(fs.readFileSync(path.join(step, 'state.json.gz')));
    const outcome = json(path.join(step, 'outcome.json'));
    const digest = createHash('sha256').update(bytes).digest('hex');
    assert.equal(outcome.snapshot_sha256, digest);
    const snapshot = JSON.parse(bytes);
    const recomputed = scoreSnapshot(snapshot, trusted);
    assert.deepEqual({ ...recomputed, snapshot_sha256: digest }, outcome);
    assert.equal(outcome.score, i < 3 ? null : actor === 'oracle' ? 100 : 0);
    assert.equal(outcome.pass, i < 3 ? null : actor === 'oracle');
    const reward = json(path.join(step, 'reward.json'));
    assert.equal(reward.pass, outcome.pass ? 1 : 0);
    assert.equal(reward.reward, (outcome.score || 0) / 100);
    const inputs = snapshot.apps.files.data.files.filter(f => f.parent_id === 'research-inputs').map(f => f.id).sort();
    const due = trusted.events.filter(e => Date.parse(e.at) <= Date.parse(snapshot.session.at));
    assert.deepEqual(inputs, ['A-old', 'B-final', ...due.map(e => e.id)].sort());
    console.log(actor, snapshot.session.id, outcome.assessment, outcome.score, inputs.join(', '));
  }
}
