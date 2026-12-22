// Extras for albums in tiles: the opening picture that falls together from shards (stir it with the pointer) and the slider
// that builds the Sagrada Família year by year. Everything else is in gallery.js.
(function () {
  var strip = document.getElementById("strip"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  function arrive(el, inside, outside) { // is this scene the one on the screen?
    new IntersectionObserver(function (all) { all.forEach(function (e) { (e.intersectionRatio > .9 ? inside : e.intersectionRatio < .1 ? outside : function () {})(); }); },
      { root: strip, threshold: [0, .1, .9, 1] }).observe(el);
  }

  /* ---------------------------------------------------------------- the picture in shards */
  var W = 1000, H = 800, PALETTE = {
    sky: ["#bfe0e6", "#d6ecec", "#a9d3df", "#e9f3ee", "#8fc4d8"], sun: ["#f2a81d", "#f7bd45", "#e08f12", "#fbd277"], sea: ["#1b4f9c", "#2463b4", "#3b7cc9", "#5e9bd8"],
    stone: ["#d9b98a", "#c9a472", "#e6cda3", "#b98f5c"], dark: ["#8f6b40", "#7a5a35", "#a37c4c"], green: ["#5d9a3a", "#77b04a", "#6aa540", "#8abb58"], leaf: ["#3b6d27", "#477f2c", "#2f5a20"],
    face: ["#c3cab8", "#b4bdab", "#cfd4c4"], blue: ["#1b4f9c", "#2b6fbe", "#173f80"], beak: ["#e9a36a", "#d98a4b"], eye: ["#16243f"], bench: ["#fffdf7", "#83cbc4", "#f7bd45", "#e0653b", "#3b7cc9", "#f8f1e2"] };

  // The parrot is drawn larger than life: scaled up around its feet so the head reads well in tiles.
  function sketch() { // the picture as flat numbered areas; every shard asks which area its middle is in
    var c = document.createElement("canvas"), p, names = Object.keys(PALETTE); c.width = W; c.height = H; p = c.getContext("2d", { willReadFrequently: true });
    function fill(name, d) { p.fillStyle = "rgb(" + (names.indexOf(name) + 1) * 15 + ",0,0)"; p.fill(new Path2D(d)); }
    fill("sky", "M70 180C140 20 380 60 520 24 700-20 900 60 950 220 1000 400 990 640 900 730 700 800 240 800 110 730 10 640 20 330 70 180Z");
    p.globalCompositeOperation = "source-atop";
    fill("sun", "M660 170a120 120 0 1 0 240 0a120 120 0 1 0-240 0Z"); fill("sea", "M0 520H1000V800H0Z");
    [[150, 330, 44], [240, 250, 50], [345, 120, 64], [455, 250, 50], [545, 340, 44]].forEach(function (t) {
      var x = t[0], y = t[1], w = t[2]; fill("stone", "M" + (x - w) + " 640L" + (x - w * .8) + " " + (y + 130) + "Q" + (x - w * .5) + " " + (y + 30) + " " + x + " " + y + "Q" + (x + w * .5) + " " + (y + 30) + " " + (x + w * .8) + " " + (y + 130) + "L" + (x + w) + " 640Z");
      fill("dark", "M" + (x + w * .2) + " 640V" + (y + 90) + "L" + (x + w * .75) + " " + (y + 150) + "L" + (x + w) + " 640Z"); fill("sun", "M" + (x - 24) + " " + (y + 6) + "h48v-44h-48Z"); });
    fill("bench", "M0 660Q120 590 250 640T500 650 750 640 1000 660V800H0Z");
    p.setTransform(1.28, 0, 0, 1.28, -196, -232);
    fill("green", "M560 690C520 600 540 440 620 350 680 270 790 270 830 350 860 420 830 520 760 600 710 650 660 690 640 780L560 790Z");
    fill("face", "M700 300C760 260 830 290 838 360 836 430 800 470 740 500 690 470 660 360 700 300Z"); fill("beak", "M826 330C900 330 912 392 876 438 856 420 826 410 818 390Z");
    fill("leaf", "M560 690C540 560 580 440 670 420 710 520 680 640 600 740Z"); fill("blue", "M556 760C540 680 550 620 580 560 620 620 630 690 600 800Z"); fill("eye", "M752 352a24 24 0 1 0 48 0a24 24 0 1 0-48 0Z");
    p.setTransform(1, 0, 0, 1, 0, 0);
    var data = p.getImageData(0, 0, W, H).data;
    return function (x, y) { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= W || y >= H) return null; var i = (y * W + x) * 4; return data[i + 3] < 200 ? null : names[Math.round(data[i] / 15) - 1]; };
  }

  function cells(step) { // Voronoi cells of a jittered grid, with a gap for the grout
    var seeds = [], cols = Math.ceil(W / step), rows = Math.ceil(H / step), out = [];
    for (var j = 0; j < rows; j++) for (var i = 0; i < cols; i++) seeds.push([(i + .08 + Math.random() * .84) * step, (j + .08 + Math.random() * .84) * step]);
    seeds.forEach(function (s, n) {
      var r = step * 2, poly = [[s[0] - r, s[1] - r], [s[0] + r, s[1] - r], [s[0] + r, s[1] + r], [s[0] - r, s[1] + r]], ci = n % cols, cj = Math.floor(n / cols);
      for (var a = -2; a <= 2; a++) for (var b = -2; b <= 2; b++) {
        var x = ci + a, y = cj + b; if (!a && !b || x < 0 || y < 0 || x >= cols || y >= rows) continue;
        var o = seeds[y * cols + x], dx = o[0] - s[0], dy = o[1] - s[1], far = Math.hypot(dx, dy), nx = dx / far, ny = dy / far, d = s[0] * nx + s[1] * ny + far / 2 - 1.6, cut = [];
        for (var k = 0; k < poly.length; k++) {
          var p = poly[k], q = poly[(k + 1) % poly.length], u = p[0] * nx + p[1] * ny - d, v = q[0] * nx + q[1] * ny - d;
          if (u <= 0) cut.push(p);
          if (u * v < 0) cut.push([p[0] + (q[0] - p[0]) * u / (u - v), p[1] + (q[1] - p[1]) * u / (u - v)]);
        }
        poly = cut;
      }
      if (poly.length > 2) out.push({ x: s[0], y: s[1], poly: poly.map(function (p) { return [p[0] - s[0], p[1] - s[1]]; }) });
    });
    return out;
  }

  function opening(el) {
    var pen = el.getContext("2d"), area = sketch(), pieces = [], ratio = 1, pointer = null, running = false, born = performance.now(), seen = true;
    cells(21).forEach(function (c) {
      var name = area(c.x, c.y); if (!name) return;
      var set = PALETTE[name], path = new Path2D(); c.poly.forEach(function (p, i) { path[i ? "lineTo" : "moveTo"](p[0], p[1]); }); path.closePath();
      pieces.push({ x: c.x, y: c.y, path: path, colour: set[Math.floor(Math.random() * set.length)], dx: calm ? 0 : (Math.random() - .5) * 900, dy: calm ? 0 : 500 + Math.random() * 700, turn: calm ? 0 : (Math.random() - .5) * 9,
        vx: 0, vy: 0, vt: 0, wait: calm ? 0 : 200 + c.x * .8 + Math.random() * 500 });
    });
    function size() { ratio = Math.min(2, window.devicePixelRatio || 1); var w = Math.round(el.clientWidth * ratio); if (w && el.width !== w) { el.width = w; el.height = Math.round(w * H / W); } }
    function draw() {
      var s = el.width / W; pen.setTransform(1, 0, 0, 1, 0, 0); pen.clearRect(0, 0, el.width, el.height);
      pieces.forEach(function (p) {
        var c = Math.cos(p.turn), n = Math.sin(p.turn); pen.setTransform(s * c, s * n, -s * n, s * c, (p.x + p.dx) * s, (p.y + p.dy) * s); pen.fillStyle = p.colour; pen.fill(p.path);
      });
    }
    function step(now) {
      var busy = false;
      pieces.forEach(function (p) {
        if (now - born < p.wait) { busy = true; return; }
        if (pointer) {
          var ax = p.x + p.dx - pointer.x, ay = p.y + p.dy - pointer.y, far = Math.hypot(ax, ay) || 1;
          if (far < 110) { var push = (110 - far) / 110 * 5; p.vx += ax / far * push; p.vy += ay / far * push; p.vt += (ax > 0 ? 1 : -1) * push * .012; }
        }
        p.vx = (p.vx - p.dx * .022) * .86; p.vy = (p.vy - p.dy * .022) * .86; p.vt = (p.vt - p.turn * .022) * .86;
        p.dx += p.vx; p.dy += p.vy; p.turn += p.vt;
        if (Math.abs(p.dx) + Math.abs(p.dy) + Math.abs(p.vx) + Math.abs(p.vy) > .15) busy = true; else { p.dx = p.dy = p.turn = p.vx = p.vy = p.vt = 0; }
      });
      draw(); running = seen && (busy || !!pointer); if (running) requestAnimationFrame(step);
    }
    function wake() { if (!running && !calm) { running = true; requestAnimationFrame(step); } }
    size(); draw(); wake();
    window.addEventListener("resize", function () { size(); draw(); });
    el.addEventListener("pointermove", function (e) { var b = el.getBoundingClientRect(); pointer = { x: (e.clientX - b.left) / b.width * W, y: (e.clientY - b.top) / b.height * H }; wake(); });
    ["pointerleave", "pointerup", "pointercancel"].forEach(function (t) { el.addEventListener(t, function (e) { if (t === "pointerleave" || e.pointerType !== "mouse") pointer = null; }); });
    arrive(el.closest(".scene"), function () { seen = true; wake(); }, function () { seen = false; pointer = null; });
  }
  var shards = document.getElementById("shards"); if (shards) opening(shards);

  /* ---------------------------------------------------------------- building year by year */
  [].forEach.call(document.querySelectorAll("[data-years]"), function (el) {
    var input = el.querySelector("input"), year = el.querySelector("output b"), what = el.querySelector("output span"), timer = 0, last = +input.max,
        steps = [].map.call(el.querySelectorAll("ol li"), function (li) { var i = li.textContent.indexOf(":"); return [li.textContent.slice(0, i), li.textContent.slice(i + 2)]; });
    function set(n) {
      input.value = n; input.setAttribute("aria-valuetext", steps[n][0]); year.textContent = steps[n][0]; what.textContent = steps[n][1];
      [].forEach.call(el.querySelectorAll("[data-from]"), function (g) { g.classList.toggle("is-gone", +g.dataset.from > n); });
      [].forEach.call(el.querySelectorAll("[data-only]"), function (g) { g.classList.toggle("is-on", +g.dataset.only === n); });
      [].forEach.call(el.querySelectorAll("[data-until]"), function (g) { g.classList.toggle("is-gone", +g.dataset.until <= n); });
    }
    function next() { var n = +input.value; if (n < last) { set(n + 1); timer = setTimeout(next, 1100); } }
    input.hidden = false; set(last);
    input.addEventListener("input", function () { clearTimeout(timer); set(+input.value); });
    ["pointerdown", "keydown"].forEach(function (t) { input.addEventListener(t, function (e) { e.stopPropagation(); }); }); // neither drag the wall nor turn its pages
    if (!calm) arrive(el, function () { if (!el.dataset.seen) { el.dataset.seen = 1; set(0); timer = setTimeout(next, 900); } }, function () { delete el.dataset.seen; clearTimeout(timer); });
  });
})();
