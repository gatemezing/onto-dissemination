#!/usr/bin/env node
/* Builds the RINF Value Explorer from its sources into one self-contained HTML file.

     node rinf-value-source/build.mjs            write scripts/assets/era-rinf-value-explorer.html
     node rinf-value-source/build.mjs --check    exit 1 if that file is not what the sources build
     node rinf-value-source/build.mjs --out F    write F instead

   The page ships as a single file (GitHub Pages serves it as values.html, and users save it and open
   it offline), so the build only inlines: the styles into <style>, then the generated data and the
   scripts into one classic <script>, in the order below. No transpiling and no minifying: the built
   page is the sources, concatenated, so a line in the browser maps to a line here.

   The scripts share one global scope, as they always have: a later file uses what an earlier one
   declares. Load order is therefore part of the contract, and it is listed here explicitly rather
   than taken from the directory. Zero dependencies: Node 18 or later. */
import {readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, relative} from 'node:path';
import {fileURLToPath} from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = join(HERE, 'src');
export const TARGET = join(HERE, '..', 'scripts', 'assets', 'era-rinf-value-explorer.html');

export const STYLES = ['base.css', 'parameters.css', 'scope.css', 'buttons.css', 'results.css', 'map.css'];
export const DATA = 'catalog.generated.js';      // written by scripts/build-rinf-parameter-catalog.py
export const SCRIPTS = [
  'helpers.js',          // $, esc, fmt, localName; the graph and country lookups
  'state.js',            // the selected parameters and the last run
  'parameter-picker.js', // the parameter combobox and the selected-parameter cards
  'scope.js',            // countries and the options of a run
  'queries.js',          // every SPARQL query the page sends, and the validity rule
  'endpoint.js',         // status line, the SPARQL client, fetch-error diagnosis
  'extract.js',          // runExtract: the queries of a run, pooled
  'results.js',          // the results table, its sorting and coverage
  'export.js',           // CSV and the full-data sheets
  'map.js',              // the network map (Leaflet)
  'map-popout.js',       // the map in its own window
  'xlsx.js',             // a dependency-free XLSX writer
  'share-link.js',       // the URL hash that reopens a run
  'init.js',             // wiring; runs last
];

const read = p => readFileSync(p, 'utf8');

/* The template marks where each part goes with a line of its own. Replacements use a function:
   a replacement string would read `$&`, `$'` and friends in the scripts as patterns. */
function inline(template, marker, text){
  const line = '<!-- @' + marker + ' -->\n';
  const at = template.indexOf(line);
  if(at < 0 || template.indexOf(line, at + 1) >= 0) throw new Error('src/index.html needs exactly one ' + line.trim());
  return template.replace(line, () => text);
}

export function build(){
  // Only the closing tag of its own element ends an inlined block early: </style> in a script string is fine.
  const files = [...STYLES.map(s => [join(SRC, 'styles', s), /<\/style/i]), ...SCRIPTS.map(s => [join(SRC, 'js', s), /<\/script/i])];
  for(const [f, closing] of files){
    const text = read(f);
    if(!text.endsWith('\n')) throw new Error(relative(HERE, f) + ' must end with a newline');
    if(closing.test(text)) throw new Error(relative(HERE, f) + ' contains ' + closing.source.replace(/\\/g, '') + ', which would end the inlined block early');
  }
  let html = read(join(SRC, 'index.html'));
  html = inline(html, 'styles', STYLES.map(s => read(join(SRC, 'styles', s))).join(''));
  html = inline(html, 'data', read(join(SRC, 'data', DATA)));
  html = inline(html, 'scripts', SCRIPTS.map(s => read(join(SRC, 'js', s))).join(''));
  return html;
}

function main(argv){
  const html = build();
  if(argv.includes('--check')){
    let current = '';
    try{ current = read(TARGET); }catch(e){ /* missing counts as different */ }
    if(current === html){ console.log('up to date: ' + relative(process.cwd(), TARGET)); return 0; }
    const a = current.split('\n'), b = html.split('\n');
    let i = 0; while(i < a.length && a[i] === b[i]) i++;
    console.error(relative(process.cwd(), TARGET) + ' differs from what the sources build, from line ' + (i + 1) + '.\n' +
      'Edit rinf-value-source/src, then run: node rinf-value-source/build.mjs');
    return 1;
  }
  const o = argv.indexOf('--out');
  const out = o >= 0 ? argv[o + 1] : TARGET;
  writeFileSync(out, html);
  console.log('wrote ' + relative(process.cwd(), out) + ' (' + html.length + ' characters)');
  return 0;
}

if(process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) process.exit(main(process.argv.slice(2)));
