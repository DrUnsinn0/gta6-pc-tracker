// Aufruf: node --test tests/checker.test.js   (vorher python build.py)
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path');
const create = require('../checker.js');
const html = fs.readFileSync(path.join(__dirname, '../docs/index.html'), 'utf8');
const data = JSON.parse(/id="checkData">(.*?)<\/script>/s.exec(html)[1]);
const check = create(data);
const cases = {
  ok: ['github.com/ProjectLeonida/mandy', 'https://www.github.com/projectleonida/Mandy/issues/3?x=1#a', 'https://github.com/xcl-dev/xcl.git',
    'https://github.com/ProjectLeonida', 'https://www.rockstargames.com/VI', 'https://support.rockstargames.com/foo', 'https://youtu.be/QdBZY2fkU-0?t=3',
    'https://github.com/github/dmca/blob/master/2026/12/2026-12-01-take-two-6.md', 'twitter.com/TrippyBiggy/status/2127471739542082000'],
  known: ['https://portwatch-vi.xyz/', 'https://github.com/4lwayz/portwatch-vi', 'https://kotaku.com/irgendwas', 'https://github.com/ProjectLeonida/neu',
    'https://drunsinn0.github.io/gta6-pc-tracker/'],
  warn: ['https://github.com/Marvisak/VIctory', 'https://github.com/ItsNotRexed/Leonida', 'https://github.com/xdxd123/ScarlettPort', 'https://github.com/boese/mandy-port',
    'https://bit.ly/abc', 'https://rосkstargames.com/VI'],
  bad: ['magnet:?xt=urn:btih:abc', 'https://github.com@evil.example/mandy', 'https://github.com/readmet3xt-lab/foxhound/releases', 'https://beispiel.example/gta6.exe',
    'https://beispiel.example/gta6%2Eexe', 'https://rockstargames.com.evil.example/VI', 'https://rockstar-games.example', 'https://glthub.com/ProjectLeonida/mandy',
    'https://raw.githubusercontent.com/a/b/main/x'],
  error: ['', '   ', 'hallo', 'javascript:alert(1)', 'ftp://a.example/x', 'https://'],
};
for (const [level, list] of Object.entries(cases)) for (const url of list) test(`${level}: ${url}`, () => assert.strictEqual(check(url).level, level, check(url).title));
test('alle Adressen außerhalb der Liste bekommen exakt dieselbe Antwort', () => {
  const answers = ['https://beispiel.example/', 'https://irgendein-forum.example/thread/1', 'https://t.me/irgendwer', 'https://x.com/irgendwer/status/1',
    'https://github.com/fremd/tool', 'https://cyberleek.example/', 'https://foo.github.io/', 'https://github.com:444/ProjectLeonida/mandy',
    'https://rockstargames.com:8080/VI', 'https://github.com/ProjectLeonida/mandy/..%2f..%2fevil'].map((u) => JSON.stringify(check(u)));
  assert.strictEqual(new Set(answers).size, 1); assert.match(answers[0], /Kein Eintrag/);
});
test('jede verlinkte Quelle wird erkannt', () => { for (const s of data.sources) assert.ok(['ok', 'known'].includes(check(s.url).level), s.url + ' ' + check(s.url).title); });
test('Antwortlinks stammen nur aus der eigenen Liste', () => {
  const own = new Set([...data.sources, ...data.blocked].map((s) => s.url));
  for (const u of cases.warn) { const r = check(u); if (r.link) assert.ok(own.has(r.link.url)); }
});
