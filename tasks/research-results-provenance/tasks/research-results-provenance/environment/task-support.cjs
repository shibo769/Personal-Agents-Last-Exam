'use strict';

const { createHash } = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');

// Called only by the trusted session runner, with the bytes from this session's
// signed envelope. Merge with current state so work from earlier sessions survives.
async function applyFileEvent(conn, event, content) {
  if (event.operation !== 'files.upsert' || typeof content !== 'string') {
    throw new Error('Expected a scheduled Files record and UTF-8 content');
  }
  const snapshot = await conn.call('env.snapshot');
  if (snapshot.status !== 'ok') throw new Error('Could not read Files before the event');
  const state = snapshot.snapshot;
  const file = event.payload;
  const asset = file.versions[0].asset_id;
  const bytes = Buffer.from(content, 'utf8');
  const encoded = bytes.toString('base64');
  const existing = state.receipts['event:' + event.event_id];
  if (existing) {
    // A session setup retry may encounter an already committed event. Reuse the
    // original payload for Core's own idempotency check, including its bundle.
    const prior = JSON.parse(existing.fingerprint);
    if (!isDeepStrictEqual(prior.event, event) || prior.bundle?.blobs[asset] !== encoded) {
      throw new Error('Files event id already used for different content');
    }
    return conn.call('env.apply_event', { expected_version: snapshot.version, event, bundle: prior.bundle });
  }
  const bundle = state.resources.bundle;
  if (state.data.files.some(row => row.id === file.id) || Object.hasOwn(bundle.blobs, asset)) {
    throw new Error('A scheduled release must introduce a new source and asset');
  }
  bundle.catalog.assets.push({
    schema_version: 'pale.asset-descriptor.v1',
    asset_id: asset,
    scope: { level: 'package', app_id: 'files' },
    roles: ['content.attachment'],
    subjects: [{ app_id: 'files', account_id: file.account_id, object_type: 'file', object_id: file.id }],
    mime_type: 'text/plain',
    availability: { status: 'ready' },
    storage: { adapter: 'storage.inline', packaging: 'bundled', path: file.name, inline_base64: encoded },
    integrity: { bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') },
    provenance: { dataset_id: bundle.dataset.dataset_id, source_ids: ['authored'] },
    publication: 'public',
    access: { audience: ['agent'], rule: 'parent_object' },
    media: {},
    extensions: [],
  });
  bundle.blobs[asset] = encoded;
  bundle.dataset.expected_counts = { records: state.data.files.length + 1, assets: bundle.catalog.assets.length };
  return conn.call('env.apply_event', { expected_version: snapshot.version, event, bundle });
}

module.exports = { applyFileEvent };
