/* The small pure functions the page relies on: escaping, number formats, CSV, the XLSX writer's
   pieces, and the guards that keep anything malformed out of a query. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {loadPage} from './harness.mjs';

const {V} = loadPage();

test('HTML escaping covers the five characters that matter', () => {
  assert.equal(V('esc')(`<a href="x" title='y'>&</a>`), '&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;&amp;&lt;/a&gt;');
  assert.equal(V('esc')(42), '42');
});

test('compact numbers', () => {
  const c = V('compact');
  assert.deepEqual([0, 999, 1000, 1500, 12345, 1e6, 2.5e6, 12e6].map(c), ['0', '999', '1k', '1.5k', '12k', '1M', '2.5M', '12M']);
});

test('local names of IRIs', () => {
  const l = V('localName');
  assert.equal(l('http://data.europa.eu/949/maximumPermittedSpeed'), 'maximumPermittedSpeed');
  assert.equal(l('http://data.europa.eu/949/concepts/gaugings/GC#x'), 'x');
});

test('CSV cells are quoted only when they must be (RFC 4180)', () => {
  const c = V('csvCell');
  assert.equal(c('plain'), 'plain');
  assert.equal(c('a,b'), '"a,b"');
  assert.equal(c('say "hi"'), '"say ""hi"""');
  assert.equal(c('two\nlines'), '"two\nlines"');
  assert.equal(c(null), '');
  assert.equal(c(undefined), '');
  assert.equal(c(0), '0');
});

test('XLSX: column names and XML escaping', () => {
  const col = V('colName');
  assert.deepEqual([0, 25, 26, 51, 52, 701, 702].map(col), ['A', 'Z', 'AA', 'AZ', 'BA', 'ZZ', 'AAA']);
  // control characters are not allowed in XML 1.0 and are dropped; tab, newline and CR are kept
  assert.equal(V('xesc')('a\u0001b\t<&>"\''), 'ab\t&lt;&amp;&gt;&quot;&apos;');
});

test('XLSX: CRC-32 of the standard check string', () => {
  assert.equal(V('crc32')(new TextEncoder().encode('123456789')) >>> 0, 0xCBF43926);
});

test('nothing malformed reaches a query', () => {
  const uri = V('safeUri'), day = V('safeDay');
  assert.equal(uri('http://data.europa.eu/949/x'), 'http://data.europa.eu/949/x');
  for(const bad of ['ftp://x', 'http://x> } DELETE {', 'http://a b', 'http://x"', 42, undefined])
    assert.throws(() => uri(bad), /malformed property URI/);
  assert.equal(day('2026-12-05'), '2026-12-05');
  for(const bad of ['2026-12-5', '05/12/2026', '2026-12-05"^^x', '', undefined])
    assert.throws(() => day(bad), /malformed date/);
});
