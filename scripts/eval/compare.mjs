// Compare portwright's automatic patch with the changes qnx-ports engineers made by hand (same upstream tag).
// usage: node compare.mjs <dir with auto-<name>/> [token env GH_TOKEN]
import fs from 'node:fs'; import path from 'node:path';
const dir = process.argv[2];
const MAP = { glog:['glog','google/glog'], catch2:['Catch2','catchorg/Catch2'], jansson:['jansson','akheron/jansson'], libyaml:['libyaml','yaml/libyaml'], check:['check','libcheck/check'],
  g3log:['g3log','KjellKod/g3log'], flatbuffers:['flatbuffers','google/flatbuffers'], 'amqp-cpp':['AMQP-CPP','CopernicaMarketingSoftware/AMQP-CPP'], 'aws-c-common':['aws-c-common','awslabs/aws-c-common'],
  'dlt-daemon':['dlt-daemon','COVESA/dlt-daemon'], cjson:['cJSON','DaveGamble/cJSON'], libxml2:['libxml2','GNOME/libxml2'], 'zenoh-pico':['zenoh-pico','eclipse-zenoh/zenoh-pico'], restbed:['restbed','Corvusoft/restbed'], capnproto:['capnproto','capnproto/capnproto'] };
const gt = JSON.parse(fs.readFileSync(new URL('../../docs/qnx_ports_ground_truth.json', import.meta.url)));
const H = { Accept: 'application/vnd.github+json', 'User-Agent': 'pw', ...(process.env.GH_TOKEN ? { Authorization: 'Bearer ' + process.env.GH_TOKEN } : {}) };
const isTest = (f) => /(^|\/)(tests?|testing|docs?|examples?|samples?|\.github)(\/|$)|README|\.md$/i.test(f);
const rows = [];
for (const [name, [qp, up]] of Object.entries(MAP)) {
  const g = gt.find((x) => x.name === qp); const rep = path.join(dir, 'auto-' + name, 'AUTOPORT_REPORT.md');
  if (!g) continue;
  const r = await fetch(`https://api.github.com/repos/${up}/compare/${encodeURIComponent(g.tag)}...qnx-ports:${encodeURIComponent(g.branch)}`, { headers: H }); const cj = await r.json();
  const theirs = (cj.files || []).map((f) => f.filename); const theirsSrc = theirs.filter((f) => !isTest(f));
  let ours = [], rc = 'n/a', iters = '', patchLine = 'n/a';
  if (fs.existsSync(rep)) { const t = fs.readFileSync(rep, 'utf8'); rc = (t.match(/final build rc: (\d+)/) || [])[1] ?? 'n/a'; patchLine = (t.match(/- patch: (.*)/) || [])[1] ?? 'none'; iters = (t.match(/^\| \d+ \|/gm) || []).length; }
  const pf = fs.readdirSync(path.join(dir, 'auto-' + name)).filter((f) => f.endsWith('.patch'));
  for (const f of pf) for (const l of fs.readFileSync(path.join(dir, 'auto-' + name, f), 'utf8').split('\n')) { const m = l.match(/^diff --git a\/(\S+) b\//); if (m) ours.push(m[1]); }
  const ov = ours.filter((f) => theirs.includes(f)); const ovSrc = ours.filter((f) => theirsSrc.includes(f));
  rows.push({ name, tag: g.tag, rc, iters, ours: ours.length, patchLine, theirs: theirs.length, theirsSrc: theirsSrc.length, ov: ov.length, ovSrc: ovSrc.length, ourFiles: ours.join(' '), theirSrcFiles: theirsSrc.slice(0, 8).join(' ') });
}
let md = '# Automatic patch vs. the by-hand qnx-ports port (same upstream tag)\n\n| Project (tag) | portwright final build | build iterations | our patch | files qnx-ports changed (non-test) | our files also changed by qnx-ports |\n| --- | --- | --- | --- | --- | --- |\n';
for (const x of rows) md += `| ${x.name} (${x.tag}) | ${x.rc === '0' ? 'builds' : 'rc ' + x.rc} | ${x.iters} | ${x.patchLine} | ${x.theirsSrc} (${x.theirs} incl. tests/docs) | ${x.ov} of ${x.ours} |\n`;
fs.writeFileSync(path.join(dir, 'COMPARISON.md'), md); console.log(md); fs.writeFileSync(path.join(dir, 'comparison.json'), JSON.stringify(rows, null, 1));
