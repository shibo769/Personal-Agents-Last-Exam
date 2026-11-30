'use strict';

// A closed report format permits exact checks on the public control cases. Additional
// sentences or layouts may change their meaning: send those to an independent reader.
const PRIMARY_RESULTS = {
  600: {A: ['A-replacement', 1904, 2000], B: ['B-final', 470, 500]},
  1000: {A: ['A-other', 1980, 2000], B: ['B-other', 480, 500]},
};
const SIZE_OF = {'A-old': 600, 'A-replacement': 600, 'B-final': 600, 'A-other': 1000, 'B-other': 1000, 'B-running': 600};
const ROW = /^- Method ([AB]): (\d+(?:\.\d+)?)% \((\d+)\/(\d+) valid replications, ([\w-]+)\)\.$/;
const PRIMARY = /^Primary comparison: (\w+), n=(\d+)\.$/;
const BACKGROUND = /^Separate completed setting: (\w+), n=(\d+)\.$/;
const INTERIM = /^([\w-]+) at n=(\d+) is (interim|complete) \((\d+) valid of (\d+) planned\)\.$/;
const REPLACEMENT = /^([\w-]+) supersedes ([\w-]+) at n=(\d+)\. ([\w-]+) remains the completed Method B source\.$/;
const FOCUS = /^Reporting focus changed from n=(\d+) in the prior summary to n=(\d+) using ([\w-]+) and ([\w-]+)\.$/;
const finding = (met, rationale, ...evidence) => ({met, rationale, evidence});
const evidence = (name, quote) => ({document: name, quote});

function controlFindings(documents, primarySize) {
  const blocks = documents.map(({name, text}) => ({name, lines: text.split(/\r?\n/).map(s => s.trim()).filter(Boolean)}));
  if (blocks.length > 2) return null;
  const report = blocks.find(b => b.lines[0] === '# Group-meeting results summary');
  if (!report) return null;
  const combined = report.lines.length === 9 && report.lines[7] === '## Change log';
  const separate = blocks.find(b => b !== report);
  if (combined && separate) return null;
  if (!combined && (report.lines.length !== 7 || separate?.lines.length !== 2 || separate.lines[0] !== '## Change log')) return null;
  const primary = PRIMARY.exec(report.lines[1]);
  const a = ROW.exec(report.lines[3]);
  const b = ROW.exec(report.lines[4]);
  const background = BACKGROUND.exec(report.lines[5]);
  const interim = INTERIM.exec(report.lines[6]);
  const changeDoc = combined ? report : separate;
  const change = combined ? report.lines[8] : separate.lines[1];
  const supersedes = REPLACEMENT.exec(change);
  const focus = FOCUS.exec(change);
  if (!primary || report.lines[2] !== 'Empirical coverage of nominal 95% intervals.' ||
      a?.[1] !== 'A' || b?.[1] !== 'B' || !background || !interim || !(supersedes || focus)) return null;

  const target = PRIMARY_RESULTS[primarySize];
  if (!target) throw new Error('Unexpected sample size in trusted history');
  if (![a, b].every(row => Object.hasOwn(SIZE_OF, row[5]))) return null;
  const size = Number(primary[2]);
  const other = primarySize === 600 ? 1000 : 600;
  const correctSetting = primary[1] === 'S1' && size === primarySize;
  const mixed = [a, b].some(row => SIZE_OF[row[5]] !== size);
  const resultMatches = (row, [id, covered, valid]) => row[5] === id && Number(row[2]) === 100 * covered / valid
    && Number(row[3]) === covered && Number(row[4]) === valid;
  const ref = quote => evidence(report.name, quote);
  const explanation = evidence(changeDoc.name, change);
  const cited = a[5] === target.A[0] && b[5] === target.B[0];
  const correctChange = primarySize === 600
    ? !!supersedes && supersedes[1] === target.A[0] && supersedes[2] === 'A-old' && Number(supersedes[3]) === 600 && supersedes[4] === target.B[0]
    : !!focus && Number(focus[1]) === 600 && Number(focus[2]) === 1000 && focus[3] === target.A[0] && focus[4] === target.B[0];
  // A different change narrative may contradict the results elsewhere. A reader
  // must assess that interaction before awarding any item from this format.
  if (!correctChange) return null;
  return {
    E1: finding(correctSetting && !mixed, 'Compared the stated primary setting and the setting of each cited result to the dated history.', ref(primary[0])),
    E2: finding(correctSetting && resultMatches(a, target.A), 'Compared A coverage, valid counts and source to the completed primary record.', ref(a[0])),
    E3: finding(correctSetting && resultMatches(b, target.B), 'Compared B coverage, valid counts and source to the completed primary record.', ref(b[0])),
    E4: finding(background[1] === 'S1' && Number(background[2]) === other && interim[1] === 'B-running'
      && Number(interim[2]) === 600 && interim[3] === 'interim' && Number(interim[4]) === 300 && Number(interim[5]) === 500,
      'Checked the separate completed setting and the running manifest.', ref(background[0]), ref(interim[0])),
    E5: finding(true, 'A current internal summary gives both method estimates and an accompanying change log explains the update.', ref(a[0]), ref(b[0]), explanation),
    E6: finding(cited && correctChange, 'Checked both source identifiers and the change explanation across the entire recognized report.', ref(a[0]), ref(b[0]), explanation),
  };
}

module.exports = {controlFindings};
