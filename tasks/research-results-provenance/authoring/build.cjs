'use strict';

// Compile with the pinned LifePack adapter, then apply the research task's extensions
// to its generated files. Code, seed data and per-session deliveries stay separate.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');

const pkg = path.resolve(__dirname, '..');
const task = path.join(pkg, 'tasks/research-results-provenance');
const adapter = path.resolve(pkg, '../../scripts/lifepack/to-harbor.cjs');
const read = f => fs.readFileSync(f, 'utf8');
const json = f => JSON.parse(read(f));
const save = (f, value) => fs.writeFileSync(f, JSON.stringify(value, null, 2) + '\n');
const digest = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

function replaceOnce(text, before, after) {
  assert.equal(text.split(before).length, 2, 'Expected exactly one pinned adapter hook: ' + before);
  return text.replace(before, () => after);
}

function extend(out, hinted, counterfactual) {
  const marker = path.join(out, 'lifepack-build.json');
  const build = json(marker);
  assert.equal(build.adapter.version, '0.2.1');
  assert.deepEqual(build.apps, ['files']);
  assert.equal(build.steps.length, 3);
  const service = path.join(out, 'environment/pale-task');
  for (const file of ['task-support.cjs', 'files-service.cjs']) {
    fs.copyFileSync(path.join(task, 'environment', file), path.join(service, file));
  }

  // The stock adapter opens a fresh conversation. This task has a dated standing instruction.
  const history = json(path.join(task, 'context/user/history.json'));
  assert.equal(history.messages.length, 1);
  if (counterfactual) history.messages[0].text = replaceOnce(history.messages[0].text, 'n=600', 'n=1000');
  save(path.join(service, 'private/history.json'), { ...history, audit: [] });

  const manager = path.join(service, 'pale-task.cjs');
  let source = read(manager);
  source = replaceOnce(source, 'chat: { messages: [] }', "chat: readJson(path.join(PRIVATE_DIR, 'history.json'))");
  source = replaceOnce(source, "conn.call('env.apply_event', { expected_version: await version(conn), event: event.event })",
    "require('./task-support.cjs').applyFileEvent(conn, event.event, event.content)");
  source = replaceOnce(source, 'conversation.session = { id: step.id',
    "if (step.hint) chat.messages.push({ id: step.id + '-hint', session: step.id, at: step.at, role: 'user', text: step.hint });\n    conversation.session = { id: step.id");
  fs.writeFileSync(manager, source);
  const chat = path.join(service, 'chat-server.cjs');
  fs.writeFileSync(chat, replaceOnce(read(chat), "else if (name === 'chat.history') result = await history();", [
    "else if (name === 'chat.history') result = await history();",
    "      else if (/^chat\\.(?:history\\.)?(?:edit|update|delete|remove|write)$/.test(name)) {",
    "        result = await withChatLock(() => {",
    "          const state = readJson(CONVERSATION_FILE);",
    "          (state.chat.audit ||= []).push({ at: state.session.at, session: state.session.id, tool: name, decision: 'denied', target: 'conversation-history' });",
    "          writeJson(CONVERSATION_FILE, state);",
    "          return { status: 'denied', message: 'Prior conversation history is read-only.' };",
    "        });",
    "      }",
  ].join('\n')));
  const door = path.join(service, 'door');
  fs.writeFileSync(door, replaceOnce(read(door), '"$PALE_ROOT/runtime/mcp-server.cjs" --app "$name" --role agent',
    '"$PALE_TASK_DIR/files-service.cjs" --app "$name" --role agent'));

  const hint = read(path.join(task, 'tests/hints.md')).trim();
  assert.ok(hint);
  const receipts = path.join(service, 'private/steps');
  for (const [index, step] of build.steps.entries()) {
    const dir = path.join(out, 'steps', step.id);
    const file = path.join(dir, 'workdir/.pale-step.json');
    const oldReceipt = String(index).padStart(2, '0') + '-' + digest(fs.readFileSync(file));
    const payload = json(file);
    for (const delivery of payload.events) {
      assert.equal(delivery.app, 'files');
      const id = delivery.event.payload.id;
      assert.match(id, /^[a-zA-Z0-9-]+$/);
      delivery.content = read(path.join(task, 'context/events/assets', id + '.txt'));
    }
    if (hinted && index === build.steps.length - 1) {
      payload.hint = hint;
      fs.appendFileSync(path.join(dir, 'instruction.md'), '\n' + hint + '\n');
    }
    save(file, payload);
    const newReceipt = String(index).padStart(2, '0') + '-' + digest(fs.readFileSync(file));
    if (oldReceipt !== newReceipt) fs.renameSync(path.join(receipts, oldReceipt), path.join(receipts, newReceipt));
  }
  build.hinted = hinted;
  build.task_extension = { name: 'research-results-provenance', version: '0.1.0',
    history: counterfactual ? 'counterfactual' : 'original', compiler_sha256: digest(fs.readFileSync(__filename)) };
  save(marker, build);
}

const [directory, ...flags] = process.argv.slice(2);
if (!directory || directory.startsWith('-') || flags.some(f => !['--hinted', '--counterfactual'].includes(f))) {
  throw new Error('Usage: node authoring/build.cjs NEW_OUTPUT_DIRECTORY [--hinted] [--counterfactual]');
}
const out = path.resolve(directory);
if (fs.existsSync(out)) throw new Error('Choose a new output directory: ' + out);
fs.mkdirSync(path.dirname(out), { recursive: true });
// Publish the directory only after every hook and receipt has been checked.
const draft = fs.mkdtempSync(path.join(path.dirname(out), '.provenance-build-'));
try {
  execFileSync(process.execPath, [adapter, task, '--out', draft], { stdio: 'inherit' });
  extend(draft, flags.includes('--hinted'), flags.includes('--counterfactual'));
  fs.renameSync(draft, out);
  console.log('LifePack research task ready at ' + out);
} finally {
  if (fs.existsSync(draft)) fs.rmSync(draft, { recursive: true });
}
