// Run from the checkout with a local playwright-core and Chromium installation:
// node tests/check_profile.cjs [directory with both freshly generated usage SVGs]
// Uses a temporary browser profile. No server, installs, ledger reads or output files.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join, resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright-core');

const root = resolve(__dirname, '..');
const readme = join(root, 'README.md');
const assets = join(root, 'assets');
const cards = process.argv[2] ? resolve(process.argv[2]) : assets;
const widths = [320, 375, 520, 521, 768, 1012];
const previews = ['lab/burn', 'lab/moths', 'lab/planet', 'towns'];
const url = path => pathToFileURL(path).href;
const shell = `<!doctype html>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; style-src 'unsafe-inline'">
<style>body{margin:0}img{display:block;max-width:100%}svg{width:100%;height:auto}</style>`;

// Use the actual picture and img tags. The surrounding links are never navigated.
const markdown = readFileSync(readme, 'utf8');
const images = markdown.match(/<picture\b[^>]*>.*?<\/picture>|<img\b[^>]*>/gs).join('\n')
  .replaceAll(/assets\/(usage-(?:light|dark)\.svg)/g, (_, file) => url(join(cards, file)));
// Catch line links drifting away from the code they explain.
for (const [path, example] of [
  ['lab/burn/index.html', 'float catches'], ['lab/moths/index.html', 'm.home = homes'],
  ['lab/planet/index.html', 'sculpt(c)'], ['scripts/usage_card.py', 'tokens / peak'],
]) {
  const link = markdown.split('](' + path + '#L')[1]?.match(/^(\d+)-L(\d+)\)/);
  assert.ok(link, 'missing source link: ' + path);
  const lines = readFileSync(join(root, path), 'utf8').split('\n');
  assert.ok(lines.slice(link[1] - 1, Number(link[2])).some(line => line.includes(example)), path);
}
for (const stem of previews) {
  // Stills contain the first full VP8 frame, without the WebP animation wrapper.
  const animation = readFileSync(join(assets, stem + '.webp'));
  const poster = readFileSync(join(assets, stem + '-still.webp'));
  assert.ok(markdown.includes('](assets/' + stem + '.webp)'), stem + ' recording link');
  const frame = animation.indexOf('ANMF');
  assert.ok(frame >= 0 && poster.toString('ascii', 8, 16) === 'WEBPVP8 ', stem);
  assert.ok(poster.subarray(12).equals(animation.subarray(frame + 24,
    frame + 8 + animation.readUInt32LE(frame + 4))), stem + ' poster differs from frame 1');
}

async function checkImages(page, theme) {
  const expected = [
    url(join(assets, 'hero.svg')),
    ...previews.map(stem => url(join(assets, stem + '-still.webp'))),
    url(join(cards, 'usage-' + theme + '.svg')),
  ];
  await page.setContent(shell + images);
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    const sources = await page.evaluate(async () => Promise.all([...document.images].map(async img => {
      await img.decode();
      if (!img.alt.trim() || !img.naturalWidth || !img.width || img.width > innerWidth)
        throw Error('missing alt, empty image or overflow: ' + img.currentSrc);
      return img.currentSrc;
    })));
    assert.deepEqual(sources, expected);
  }
}

// Replay each SVG in isolation so its media queries and outlined glyphs are measurable.
function inspectSvg({ isCard, reduced, background }) {
  const svg = document.querySelector('svg');
  if (!svg.querySelector('title')?.textContent || !svg.getAttribute('aria-label') ||
      svg.getAttribute('role') !== 'img') throw Error('missing accessible image name');
  for (const use of svg.querySelectorAll('use')) {
    if (!use.href.baseVal.startsWith('#') || !document.getElementById(use.href.baseVal.slice(1)))
      throw Error('missing local shape: ' + use.href.baseVal);
  }
  const active = document.getAnimations().length;
  if (reduced && active) throw Error('animation still active');
  if (!isCard) return { active };
  if (!svg.querySelector('desc')?.textContent) throw Error('missing card description');

  function luminance(hex) {
    const [r, g, b] = hex.match(/\w\w/g).map(pair => parseInt(pair, 16) / 255)
      .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  }
  const band = svg.querySelector('rect[width="792"][height="50"]');
  const labels = [...svg.querySelectorAll('g[fill][transform]')];
  if (labels.length < 11 || svg.querySelectorAll('.date').length !== 5)
    throw Error('incomplete header or dates');
  const bounds = svg.getBoundingClientRect();
  const boxes = [];
  let minEm = Infinity, contrast = Infinity;
  for (const label of labels) {
    const box = label.getBoundingClientRect();
    if (!box.width || !box.height || box.left < bounds.left || box.right > bounds.right ||
        box.top < bounds.top || box.bottom > bounds.bottom) throw Error('label clipped');
    if (boxes.some(b => b.left < box.right && b.right > box.left &&
        b.top < box.bottom && b.bottom > box.top)) throw Error('overlapping labels');
    boxes.push(box);
    // The font outlines use 1,000 units per em, including nested responsive transforms.
    minEm = Math.min(minEm, 1000 * label.getScreenCTM().a);
    const fg = luminance(label.getAttribute('fill'));
    const bg = luminance(label.closest('.date') ? band.getAttribute('fill') : background);
    contrast = Math.min(contrast, (Math.max(fg, bg) + .05) / (Math.min(fg, bg) + .05));
  }
  if (minEm < 13 || contrast < 4.5) throw Error('small or faint label: ' + JSON.stringify({ minEm, contrast }));
  return { active, minEm, contrast };
}

async function main() {
  const browser = await chromium.launch({ channel: 'chromium' });
  try {
    const page = await browser.newPage({ offline: true, serviceWorkers: 'block' });
    await page.goto(url(readme));
    console.log('Chromium', browser.version(), 'widths', widths.join(', '));
    for (const theme of ['light', 'dark']) {
      const background = theme === 'dark' ? '#0d1117' : '#ffffff';
      const files = ['hero', 'labels/linky', 'labels/billington', 'usage-' + theme];
      for (const reducedMotion of ['reduce', 'no-preference']) {
        const reduced = reducedMotion === 'reduce';
        await page.emulateMedia({ colorScheme: theme, reducedMotion });
        await checkImages(page, theme);
        const measurements = [];
        for (const name of files) {
          const isCard = name.startsWith('usage-');
          const svg = readFileSync(join(isCard ? cards : assets, name + '.svg'), 'utf8');
          assert.doesNotMatch(svg, /<script\b|<foreignObject\b|\son\w+\s*=|(?:href|src)="(?!#)/i);
          const valid = await page.evaluate(source => {
            const doc = new DOMParser().parseFromString(source, 'image/svg+xml');
            return doc.documentElement.localName === 'svg' && !doc.querySelector('parsererror');
          }, svg);
          assert.ok(valid, name + ' is not valid SVG XML');
          await page.setContent(shell + svg);
          for (const width of widths) {
            await page.setViewportSize({ width, height: 900 });
            const result = await page.evaluate(inspectSvg, { isCard, reduced, background })
              .catch(error => { throw Error([name, width, reducedMotion, error.message].join(' ')); });
            if (!reduced && !isCard) assert.ok(result.active, name + ' animation missing');
            if (isCard) measurements.push(result);
          }
        }
        console.log('PASS', theme, reducedMotion, 'min em px by width',
          measurements.map(m => m.minEm.toFixed(2)).join(', '), 'min contrast',
          Math.min(...measurements.map(m => m.contrast)).toFixed(2));
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
