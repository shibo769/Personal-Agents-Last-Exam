'use strict';

// Compare the compiled public task against the approved development fixture.
// The historical fixture is used by this check only, never by the compiled task.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { getScenario } = require('../dev/legacy/scenario.cjs');

const dir = process.argv[2];
if (!dir) throw new Error('Expected a compiled Harbor task directory.');
const read = p => fs.readFileSync(path.join(dir, p), 'utf8');
const build = JSON.parse(read('lifepack-build.json'));
const original = getScenario(build.task_extension.history);
const history = JSON.parse(read('environment/pale-task/private/history.json')).messages;
assert.deepEqual(history.map(({id, at, text}) => ({id, at, text})), [original.history]);
const seed = JSON.parse(read('environment/pale-task/private/seed/files.json'));
const blobs = Object.values(seed.bundle.blobs).map(s => Buffer.from(s, 'base64').toString('utf8'));
for (const source of original.sources) {
  assert.equal(blobs.includes(source.text), Date.parse(source.at) < Date.parse(original.sessions[0].at), source.id);
}
assert.ok(blobs.includes(original.originalReport));
assert.equal(build.steps.length, original.sessions.length);
for (const [i, step] of build.steps.entries()) {
  const session = original.sessions[i];
  const base = 'steps/' + step.id;
  const raw = read(base + '/workdir/.pale-step.json');
  const data = JSON.parse(raw);
  const sha = createHash('sha256').update(raw).digest('hex');
  assert.ok(fs.existsSync(path.join(dir, 'environment/pale-task/private/steps', String(i).padStart(2, '0') + '-' + sha)));
  assert.equal(data.at, session.at);
  assert.equal(data.opening, session.request);
  const previous = i ? Date.parse(original.sessions[i - 1].at) : Date.parse(original.sessions[0].at) - 1;
  const due = original.sources.filter(source => previous < Date.parse(source.at) && Date.parse(source.at) <= Date.parse(data.at));
  assert.deepEqual(data.events.map(d => d.event.payload.id).sort(), due.map(s => s.id).sort());
  for (const source of due) {
    const entry = data.events.find(d => d.event.payload.id === source.id);
    assert.equal(entry.event.at, source.at);
    assert.equal(entry.content, source.text);
  }
  const showHint = build.hinted && i === original.sessions.length - 1;
  assert.equal(data.hint, showHint ? original.hint.text : undefined);
  const instruction = read(base + '/instruction.md');
  assert.ok(instruction.includes(session.request));
  assert.equal(instruction.split(original.hint.text).length - 1, showHint ? 1 : 0);
  if (showHint) assert.ok(instruction.indexOf(original.hint.text) > instruction.indexOf(session.request));
}
console.log('Matched prior chat, initial report, dated sources, all three requests, step receipts and hint placement (' +
  build.task_extension.history + ', ' + (build.hinted ? 'hinted' : 'unhinted') + ').');
