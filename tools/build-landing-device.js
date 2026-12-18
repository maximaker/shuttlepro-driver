// Copies the device drawing from the settings page (ui.html) into the landing page (docs/index.html),
// so the two always look the same. Run after changing the drawing:  node tools/build-landing-device.js
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'ui.html'), 'utf8');
const lib = src.slice(src.indexOf('const IC={'), src.indexOf('function renderDevice(){'));
const start = src.indexOf('function renderDevice(){');
const fn = src.slice(start, src.indexOf(' $("device").querySelectorAll', start)) + '}';
const p = JSON.parse(fs.readFileSync(path.join(root, 'default_config.json'), 'utf8')).profiles['Riverside (Windows)'];

// render the device markup with the Riverside profile's labels
let html = '';
const ctx = {
  isShift: n => String(p.shift_button) === String(n),
  L: n => (p.labels || {})[n] || '',
  esc: s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])),
  $: () => ({ set innerHTML(v) { html = v; } }),
};
new Function(...Object.keys(ctx), lib + fn + '\nrenderDevice();')(...Object.values(ctx));
// on the landing page it's a picture: no buttons, ids or tooltips
html = html.replace(/<button ([^>]*?) id="d\d+" data-s="[^"]*" title="[^"]*" aria-label="[^"]*"/g, '<span $1')
  .replace(/<\/button>/g, '</span>').replace(/ data-s="[^"]*"| title="[^"]*"| id="(ind|jogw)"/g, '');

// the drawing's CSS, scoped under .sp
const css = src.match(/<style>([\s\S]*?)<\/style>/)[1].split('\n')
  .filter(l => /^\.(device|k[.{: ]|ring|ind|jog|devbrand)/.test(l))
  .map(l => l.replace(/(^|\})\s*([^{}]+)\{/g, (m, b, sel) => b + sel.split(',')
    .map(x => x.trim().startsWith('.device') ? x.trim().replace('.device', '.sp') : '.sp ' + x.trim()).join(',') + '{'))
  .join('\n').replace(/var\(--acc\)/g, 'var(--accent)');

const page = path.join(root, 'docs', 'index.html');
let out = fs.readFileSync(page, 'utf8');
const mark = (name, body) => {
  const re = new RegExp(`(<!-- device:${name} -->|/\\* device:${name} \\*/)[\\s\\S]*?(<!-- /device:${name} -->|/\\* /device:${name} \\*/)`);
  if (!re.test(out)) throw new Error(`docs/index.html is missing the device:${name} markers`);
  out = out.replace(re, (m, a, b) => a + body + b);
};
mark('html', html);
mark('css', '\n' + css + '\n');
fs.writeFileSync(page, out);
console.log('docs/index.html updated');
