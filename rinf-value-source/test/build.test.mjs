/* The build's contract: every source file is in the build, in a known order, and the built page
   in scripts/assets is exactly what the sources build. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {cpSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import vm from 'node:vm';
import {build, STYLES, SCRIPTS, DATA, TARGET} from '../build.mjs';

const SRC = join(dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = p => readFileSync(p, 'utf8');

test('the committed page is what the sources build', () => {
  assert.ok(read(TARGET) === build(),
    'scripts/assets/era-rinf-value-explorer.html is stale or edited by hand: run `npm run build` in rinf-value-source');
});

test('the build is deterministic', () => {
  assert.equal(build(), build());
});

test('every source file is built, and only once', () => {
  const listed = (dir, names) => assert.deepEqual([...names].sort(), readdirSync(join(SRC, dir)).sort(), dir + ' and the build list differ');
  listed('styles', STYLES);
  listed('js', SCRIPTS);
  listed('data', [DATA]);
  assert.equal(new Set(SCRIPTS).size, SCRIPTS.length);
});

test('each script compiles on its own, so a syntax error names its file', () => {
  for(const f of [join(SRC, 'data', DATA), ...SCRIPTS.map(s => join(SRC, 'js', s))])
    assert.doesNotThrow(() => new vm.Script(read(f), {filename: f}), f);
});

test('no two files declare the same top-level name', () => {
  // The files share one global scope: a second `const x` in another file is a SyntaxError at load,
  // and a second `function x` silently replaces the first.
  const seen = new Map();
  for(const f of [join(SRC, 'data', DATA), ...SCRIPTS.map(s => join(SRC, 'js', s))]){
    for(const m of read(f).matchAll(/^(?:const|let|var|function|async function|class)\s+([A-Za-z_$][\w$]*)/gm)){
      const name = m[1], file = f.replace(SRC + '/', '');
      assert.ok(!seen.has(name), name + ' is declared in ' + seen.get(name) + ' and in ' + file);
      seen.set(name, file);
    }
  }
  assert.ok(seen.size > 100, 'found ' + seen.size + ' declarations');
});

test('the page is one file: styles and scripts inline, nothing left of the template', () => {
  const html = build();
  assert.ok(!/<!-- @(styles|data|scripts) -->/.test(html));
  // the page's own tags sit alone on their line; the pop-out map builds its own inside a string
  assert.equal((html.match(/^<script>$/gm) || []).length, 1, 'one inline script');
  assert.equal((html.match(/^<style>$/gm) || []).length, 1, 'one inline style');
  // the only external code is Leaflet's, in the page and in the pop-out map, pinned by version and integrity hash
  const external = [...html.matchAll(/<(?:script|link)[^>]+(?:src|href)="(https?:[^"]+)"[^>]*>/g)].map(m => m[0]);
  assert.equal(external.length, 4);
  for(const tag of external) assert.match(tag, /unpkg\.com\/leaflet@1\.9\.4\/[\s\S]*integrity="sha256-/);
});

/* The vm tests read the script out of the page with a regular expression; the browser's HTML parser does not.
   Inside a script element it ends the block at the first closing tag, and an HTML comment opener followed by a
   script tag in a string (the pop-out map builds one) makes it skip the real closing tag: the page then loads
   with no error and no script. Both must be impossible in what is built. */
test('the inline script holds nothing the HTML parser would act on', () => {
  const html = build();
  const start = html.search(/^<script>$/m) + '<script>'.length;
  const end = html.indexOf('\n</script>', start);
  const script = html.slice(start, end);
  assert.ok(script.length > 200000, 'the inline script is ' + script.length + ' characters');
  assert.ok(!/<\/script/i.test(script), 'a closing script tag inside the inline script');
  assert.ok(!script.includes('<!--'), 'an HTML comment opener inside the inline script');
});

test('the build refuses a source that would change how the page is parsed', () => {
  const dir = mkdtempSync(join(tmpdir(), 'rinf-value-src-'));
  try{
    cpSync(SRC, dir, {recursive: true});
    const f = join(dir, 'js', 'helpers.js'), clean = read(f);
    for(const bad of ['// a comment with <!-- in it\n', "const x = '</script>';\n", "const y = '</SCRIPT >';\n"]){
      writeFileSync(f, clean + bad);
      assert.throws(() => build(dir), /js\/helpers\.js, line \d+: .* changes how the page is parsed/, JSON.stringify(bad));
    }
    writeFileSync(f, clean + "const z = '</style>';\n");   // only a style block's own closing tag matters there
    assert.doesNotThrow(() => build(dir));
    const css = join(dir, 'styles', 'base.css');
    writeFileSync(css, read(css) + '/* </style> */\n');
    assert.throws(() => build(dir), /styles\/base\.css, line \d+/);
  }finally{ rmSync(dir, {recursive: true, force: true}); }
});
