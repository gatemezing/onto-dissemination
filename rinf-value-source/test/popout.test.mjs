/* The pop-out map is a separate page, built as a string and opened from a blob: URL, which runs with
   this page's origin. Everything in it that comes from the data must stay data: a value that holds
   markup or a closing script tag must neither end the inline script nor become HTML. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {loadPage} from './harness.mjs';

const EVIL = '</script><img src=x onerror=alert(1)><!--\u2028';

function popoutWith(mode){
  const {run, ctx} = loadPage();
  ctx.__evil = EVIL;
  run("$('mapNote').innerHTML = 'note'; $('mapBase').checked = false;");
  if(mode === 'single'){
    run(`mapData = {mode: 'single', param: {i: ['1.1.1.1.2.4'], l: 'Speed', n: 'maximumPermittedSpeed'},
      segs: [{A: [50, 10], B: [51, 11], s: 'A', t: 'B', cc: 'DEU', v: __evil}],
      ranked: [[__evil, 1]], colour: new Map([[__evil, '#2a78d6']]), otherCount: 0, noneCount: 0};`);
  } else {
    run(`mapData = {mode: 'multi', params: [{i: ['1.1.1.1.2.4'], l: __evil, n: 'x'}], origIndex: [0],
      segs: [{A: [50, 10], B: [51, 11], s: __evil, t: 'B', cc: 'DEU', vals: new Map([[0, __evil]])}],
      colour: new Map([[0, '#2a78d6']])};`);
  }
  return run('buildPopoutHTML()');
}

for(const mode of ['single', 'multi']){
  test('pop-out map (' + mode + '): a value cannot end the script or become markup', () => {
    const html = popoutWith(mode);
    // Leaflet's tag and the inline script's own end: nothing else closes a script
    assert.equal(html.split('</script>').length - 1, 2, 'a value closed the inline script');
    const start = html.indexOf('var DATA = ') + 'var DATA = '.length;
    const payload = html.slice(start, html.indexOf(';document.getElementById("ttl")', start));
    assert.ok(!payload.includes('<'), 'a raw "<" in the serialised data: ' + payload.slice(0, 200));
    assert.ok(!/[\u2028\u2029]/.test(payload), 'a raw line separator in the serialised data');
    // the payload still carries the value, as data, escaped for the HTML it is put into
    const data = JSON.parse(payload);
    const texts = [...data.legend.map(l => l.label), ...data.segs.map(s => s.tooltip)];
    assert.ok(texts.some(t => t.includes('&lt;/script&gt;&lt;img src=x onerror=alert(1)&gt;')), JSON.stringify(texts));
    assert.ok(texts.every(t => !t.includes('<img')), JSON.stringify(texts));
  });
}
