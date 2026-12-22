// The few WebGL2 helpers the experiments share.
export function context(canvas, options) {
  const gl = canvas.getContext("webgl2", options);
  if (!gl) {
    const note = Object.assign(document.createElement("p"), { className: "fail", textContent: "this one needs WebGL2, and this browser said no." });
    document.body.append(note);
    throw new Error("WebGL2 unavailable");
  }
  return gl;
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
  return { id: made, u: names, attrib: (name) => gl.getAttribLocation(made, name) };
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

export const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Fixed 60 Hz steps. With #film in the URL nothing runs by itself: a recorder calls step().
export function run(step, draw) {
  if (location.hash === "#film") {
    window.film = (steps) => { for (let i = 0; i < steps; i++) step(1 / 60); draw(); };
    return;
  }
  let last = performance.now(), owed = 0;
  const loop = (now) => {
    owed = Math.min(owed + (now - last) / 1000, 0.05);
    last = now;
    for (; owed >= 1 / 60; owed -= 1 / 60) step(1 / 60);
    draw();
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}
