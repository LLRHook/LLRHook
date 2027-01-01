// From the checkout with playwright-core and Chromium available. No service needed.
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { chromium } = require("playwright-core");

async function pageFor(browser, name, hash = "", noGL = false) {
  const page = await browser.newPage({ viewport: { width: 440, height: 340 }, reducedMotion: "no-preference" });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.setDefaultTimeout(8000);
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    const allowed = /^\/(lab\/(\w+\/index\.html|gl\.js|lab\.css|barlow\.woff2)|assets\/lab\/\w+-still\.webp)$/;
    if (url.hostname !== "lab.test" || !allowed.test(url.pathname)) return route.abort();
    return route.fulfill({ path: resolve(__dirname, "..", "." + url.pathname) });
  });

  await page.addInitScript((noGL) => {
    if (noGL) {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type === "webgl2" ? null : original.call(this, type, ...args);
      };
      return;
    }
    const queue = new Map();
    let now = 0, id = 0;
    window.requestAnimationFrame = f => { queue.set(++id, f); return id; };
    window.cancelAnimationFrame = n => queue.delete(n);
    window.advance = (count, ms = 1000 / 60) => {
      while (count--) {
        now += ms;
        const callbacks = Array.from(queue.values());
        queue.clear();
        for (const f of callbacks) f(now);
      }
      return queue.size;
    };
    window.gpu = {};
    for (const key of ["drawArrays", "createTexture", "deleteTexture", "texSubImage2D"]) {
      const proto = WebGL2RenderingContext.prototype, original = proto[key];
      proto[key] = function (...args) {
        gpu[key] = (gpu[key] || 0) + 1;
        return original.apply(this, args);
      };
    }
  }, noGL);
  await page.goto("http://lab.test/lab/" + name + "/index.html" + hash);
  return { page, errors };
}

async function testScene(browser, name) {
  const { page, errors } = await pageFor(browser, name);
  try {
    const result = await page.evaluate(name => {
      const view = document.getElementById("view");
      const motion = document.getElementById("motion");
      const info = { motion: motion.textContent, first: advance(1), initialDraws: gpu.drawArrays };
      window.gpu = {};
      advance(12, 1000 / 120);
      info.fastScreenDraws = gpu.drawArrays || 0;
      if (name === "burn") {
        const entry = document.getElementById("words");
        for (let i = 0; i < 6; i++) {
          entry.value = "ink " + i;
          entry.dispatchEvent(new Event("input"));
        }
        info.maskUploads = gpu.texSubImage2D || 0;
        info.afterTyping = advance(1);
        document.getElementById("light").click();
        info.afterStrike = advance(2);
      }
      motion.click();
      info.paused = advance(1);
      info.button = motion.textContent;
      const before = gpu.drawArrays;
      advance(12);
      info.pausedDraws = gpu.drawArrays - before;
      motion.click();
      info.playing = advance(2);
      Object.defineProperty(document, "hidden", { configurable: true, value: true });
      document.dispatchEvent(new Event("visibilitychange"));
      info.hidden = advance(3, 5000);
      window.gpu = {};
      delete document.hidden;
      document.dispatchEvent(new Event("visibilitychange"));
      info.restarted = advance(1);
      info.firstAfterResume = gpu.drawArrays;
      if (name === "burn") {
        document.getElementById("reset").click();
        info.reset = advance(1);
      }
      info.error = view.getContext("webgl2").getError();
      return info;
    }, name);
    if (name !== "planet") {
      await page.keyboard.press("x");
      const field = page.locator(name === "moths" ? "#word" : "#words");
      assert.ok((await field.inputValue()).includes("x"));
      assert.equal(await field.evaluate(el => document.activeElement === el), true);
    } else {
      await page.keyboard.press("ArrowUp");
    }
    assert.equal(result.error, 0);
    assert.equal(result.motion, "pause");
    assert.equal(result.initialDraws > 0, true);
    assert.equal(result.first, name === "burn" ? 0 : 1);
    assert.equal(result.fastScreenDraws, name === "burn" ? 0 : 6 * result.initialDraws);
    if (name === "burn") {
      assert.equal(result.maskUploads, 0);
      assert.equal(result.afterTyping, 0);
      assert.equal(result.afterStrike, 1);
      assert.equal(result.reset, 0);
      await page.setViewportSize({ width: 480, height: 370 });
      await page.waitForFunction(() => gpu.deleteTexture > 0, null, { polling: 40 });
      assert.equal(await page.evaluate(() => gpu.deleteTexture), 4);
    }
    assert.equal(result.button, "play");
    assert.equal(result.paused, 0);
    assert.equal(result.pausedDraws, 0);
    assert.equal(result.playing, 1);
    assert.equal(result.hidden, 0);
    assert.equal(result.restarted, 1);
    assert.equal(result.firstAfterResume, result.initialDraws);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.waitForFunction(() => document.getElementById("motion").textContent === "play", null, { polling: 50 });
    assert.equal(await page.evaluate(() => advance(2)), 0);
    await page.locator("#motion").focus();
    await page.keyboard.press("Space");
    assert.equal(await page.locator("#motion").textContent(), "pause");
    assert.deepEqual(errors, []);
    console.log(name, JSON.stringify(result));
  } finally { await page.close(); }

  const film = await pageFor(browser, name, "#film");
  try {
    assert.deepEqual(await film.page.evaluate(() => {
      const queued = advance(5);
      const before = gpu.drawArrays || 0;
      window.film(2);
      return [queued, before, gpu.drawArrays > 0, advance(1)];
    }), [0, 0, true, 0]);
    assert.deepEqual(film.errors, []);
  } finally { await film.page.close(); }

  const fallback = await pageFor(browser, name, "", true);
  try {
    await fallback.page.locator(".fallback img").evaluate(img => img.decode());
    assert.ok(await fallback.page.locator(".fallback").isVisible());
    assert.ok(await fallback.page.locator(".controls").isHidden());
    assert.deepEqual(fallback.errors, []);
  } finally { await fallback.page.close(); }
}

async function main() {
  const browser = await chromium.launch({ args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] });
  try {
    for (const scene of ["burn", "moths", "planet"]) await testScene(browser, scene);
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
