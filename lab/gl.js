// The few WebGL2 helpers the experiments share.
export function context(canvas, options) {
  const gl = canvas.getContext("webgl2", options);
  if (!gl) {
    unavailable("WebGL2");
  }
  return gl;
}

export function surface(width, height) {
  if (typeof OffscreenCanvas === "function") return new OffscreenCanvas(width, height);
  return Object.assign(document.createElement("canvas"), { width, height });
}

export function unavailable(feature) {
  const note = document.querySelector(".fallback");
  document.querySelector(".controls").hidden = true;
  document.getElementById("view").hidden = true;
  note.querySelector("p").textContent = "this one needs " + feature + ". here’s a still instead.";
  note.hidden = false;
  note.querySelector("img").src = note.querySelector("img").dataset.poster;
}

export function program(gl, vertex, fragment) {
  const made = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, "#version 300 es\nprecision highp float;\n" + source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    gl.attachShader(made, shader);
  }
  gl.linkProgram(made);
  if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(made));
  const names = {};
  for (let i = 0; i < gl.getProgramParameter(made, gl.ACTIVE_UNIFORMS); i++) {
    const { name } = gl.getActiveUniform(made, i);
    names[name] = gl.getUniformLocation(made, name);
  }
  const attributes = {};
  for (let i = 0; i < gl.getProgramParameter(made, gl.ACTIVE_ATTRIBUTES); i++) {
    const { name } = gl.getActiveAttrib(made, i);
    attributes[name] = gl.getAttribLocation(made, name);
  }
  return { id: made, u: names, attrib: (name) => attributes[name] ?? -1 };
}

export function buffer(gl, data, usage = gl.STATIC_DRAW) {
  const made = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, made);
  gl.bufferData(gl.ARRAY_BUFFER, data, usage);
  return made;
}

export function attribute(gl, prog, name, size, stride, offset, divisor = 0) {
  const at = prog.attrib(name);
  if (at < 0) return;
  gl.enableVertexAttribArray(at);
  gl.vertexAttribPointer(at, size, gl.FLOAT, false, stride * 4, offset * 4);
  gl.vertexAttribDivisor(at, divisor);
}

const motion = matchMedia("(prefers-reduced-motion: reduce)");
export let calm = motion.matches;

// Run physics at 60 Hz. Ignore background time and skip duplicate display frames.
// With #film only the recorder steps the simulation or asks for a new frame.
export function run(step, draw, active = () => true) {
  const dt = 1 / 60;
  if (location.hash === "#film") {
    document.querySelector(".controls").hidden = true;
    window.film = (steps) => { for (let i = 0; i < steps; i++) step(dt); draw(); };
    return { paused: false, paint() {}, play() {} };
  }
  const toggle = document.getElementById("motion");
  let paused = calm, last = null, owed = 0, frame = null, dirty = true;
  function cancel() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = last = null;
    owed = 0;
  }
  function queue() {
    if (!document.hidden && frame === null) frame = requestAnimationFrame(loop);
  }
  function paint() {
    dirty = true;
    queue();
  }
  function setPaused(value) {
    paused = value;
    toggle.textContent = paused ? "play" : "pause";
    cancel();
    paint();
  }
  function loop(now) {
    frame = null;
    if (document.hidden) return;
    if (!paused && active()) {
      if (last !== null) owed = Math.min(owed + (now - last) / 1000, 3 * dt);
      last = now;
      while (owed + 1e-9 >= dt) {
        owed -= dt;
        step(dt);
        dirty = true;
      }
    }
    if (dirty) {
      dirty = false;
      draw();
    }
    if (!paused && active()) queue();
    else cancel();
  }
  toggle.addEventListener("click", () => setPaused(!paused));
  motion.addEventListener("change", () => { calm = motion.matches; if (calm) setPaused(true); });
  document.addEventListener("visibilitychange", () => document.hidden ? cancel() : paint());
  addEventListener("pagehide", cancel);
  addEventListener("pageshow", paint);
  addEventListener("resize", paint);
  setPaused(paused);
  return { get paused() { return paused; }, paint, play() { if (paused) setPaused(false); else paint(); } };
}

export function typeInto(field, open = () => {}) {
  // Leave keys on buttons, links and text fields alone, including space and enter.
  addEventListener("keydown", (event) => {
    if (event.target !== document.body || event.key.length !== 1 ||
        event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    open();
    field.focus({ preventScroll: true });
  });
}
