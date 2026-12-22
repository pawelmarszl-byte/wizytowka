// The red Toyota 4Runner of the Georgia trip, as a small WebGL model without any library.
// The body is one mesh: a side outline (x, y) given a width at every point, so it curves like sheet metal. Windows, lamps,
// grille and door gaps are painted on a canvas (side, top, front and rear views) that is projected onto the mesh.
// Units are metres: x forward, y up, z to the side; the origin is on the ground between the axles.
// Runner(canvas) returns { draw({ yaw, pitch, spin, steer, w, h }) } or null when WebGL is missing. The picture is w x h
// pixels (2:1) in the lower left corner of the canvas, so one canvas can serve pictures of several sizes.
window.Runner = function (canvas) {
  var gl = canvas.getContext("webgl", { antialias: true, alpha: true, premultipliedAlpha: true });
  if (!gl) return null;
  var AXLE = 1.395, WHEEL = .39, ARCH = .475, PX = 380;
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function smooth(a, b, v) { v = clamp((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); }
  function along(points, v) { // piecewise linear, points sorted by falling first value
    for (var i = 1; i < points.length; i++) if (v >= points[i][0]) {
      var a = points[i - 1], b = points[i]; return b[1] + (a[1] - b[1]) * clamp((v - b[0]) / (a[0] - b[0] || 1), 0, 1);
    }
    return points[points.length - 1][1];
  }

  /* ---------------------------------------------------------------- paint: one 2048 x 2048 canvas */
  // side view 0,0 / top view 0,627 / front view 0,1387 / rear view 760,1387 / wheel 1530,1400
  var RED = "#cf2c1c", DARK = "#15120f", GLASS = "#1c2a33", CHROME = "#e6e1d6";
  function paint() {
    var c = document.createElement("canvas"), g = c.getContext("2d"); c.width = c.height = 2048;
    g.fillStyle = RED; g.fillRect(0, 0, 2048, 2048); g.lineJoin = g.lineCap = "round";
    function view(ox, oy, w, h, fx, fy, fn) {
      g.save(); g.beginPath(); g.rect(ox, oy, w, h); g.clip();
      var at = function (p) { return [ox + fx(p[0]) * PX, oy + fy(p[1]) * PX]; };
      var path = function (pts, open) { g.beginPath(); pts.forEach(function (p, i) { p = at(p); g[i ? "lineTo" : "moveTo"](p[0], p[1]); }); if (!open) g.closePath(); };
      fn({
        fill: function (color, pts, round) { path(pts); g.fillStyle = color; g.fill(); if (round) { g.strokeStyle = color; g.lineWidth = round * PX; g.stroke(); } },
        line: function (color, width, pts) { path(pts, true); g.strokeStyle = color; g.lineWidth = width * PX; g.stroke(); },
        oval: function (color, x, y, rx, ry, width) { var p = at([x, y]); g.beginPath(); g.ellipse(p[0], p[1], rx * PX, ry * PX, 0, 0, 7); if (width) { g.strokeStyle = color; g.lineWidth = width * PX; g.stroke(); } else { g.fillStyle = color; g.fill(); } },
        text: function (color, size, x, y, s) { var p = at([x, y]); g.fillStyle = color; g.font = "800 " + size * PX + "px Arial, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(s, p[0], p[1]); }
      });
      g.restore();
    }
    var up = function (y) { return 1.85 - y; }, across = function (z) { return z + 1; };
    function both(fn) { fn(1); fn(-1); }
    function badge(v, x, y, r) { v.oval(DARK, x, y, r * 1.12, r * .8); v.oval(CHROME, x, y, r, r * .66, .013); v.oval(CHROME, x, y + r * .22, r * .55, r * .24, .012); v.oval(CHROME, x, y, r * .26, r * .62, .012); }
    function plate(v, y) { v.fill("#f7f5ee", [[-.25, y - .05], [.25, y - .05], [.25, y + .05], [-.25, y + .05]], .012); v.fill("#2f5fa8", [[-.25, y - .05], [-.205, y - .05], [-.205, y + .05], [-.25, y + .05]], .012); v.text(DARK, .098, .02, y - .003, "OMALO"); }

    view(0, 0, 1862, 627, function (x) { return x + 2.57; }, up, function (v) {
      v.fill(DARK, [[2.4, .2], [2.4, .43], [-2.6, .47], [-2.6, .2]]);                       // sills
      v.fill("#a82113", [[.86, .43], [.86, .50], [-.86, .50], [-.86, .43]]);
      [AXLE, -AXLE].forEach(function (x) { v.oval("#a82113", x, WHEEL, ARCH + .075, ARCH + .075); v.oval("#e0412e", x, WHEEL, ARCH + .07, ARCH + .07, .012); v.oval(DARK, x, WHEEL, ARCH + .012, ARCH + .012); });
      v.fill(DARK, [[.66, 1.18], [.08, 1.635], [-1.13, 1.645], [-1.16, 1.18]], .04);         // both doors share one dark band
      v.fill(GLASS, [[.55, 1.205], [.06, 1.60], [-.40, 1.612], [-.40, 1.20]], .02);
      v.fill(GLASS, [[-.52, 1.20], [-.52, 1.612], [-1.10, 1.612], [-1.12, 1.20]], .02);
      v.fill(DARK, [[-1.40, 1.20], [-1.39, 1.625], [-1.98, 1.60], [-2.10, 1.23]], .06);      // the separate rear window
      v.fill(GLASS, [[-1.43, 1.22], [-1.42, 1.60], [-1.96, 1.575], [-2.06, 1.25]], .03);
      v.fill(DARK, [[-2.21, 1.62], [-2.25, 1.62], [-2.42, 1.18], [-2.27, 1.18]]);
      var gap = "#7d160c";
      v.line(gap, .011, [[.70, 1.15], [.78, .95], [.74, .52]]); v.line(gap, .011, [[-.46, 1.17], [-.46, .52]]);
      v.line(gap, .011, [[-1.19, 1.17], [-1.17, .95], [-.93, .72], [-.86, .52]]); v.line(gap, .011, [[2.2, 1.0], [1.5, 1.06], [.86, 1.10]]);
      v.line("#e9543f", .014, [[1.9, .985], [.7, 1.045], [-1.2, 1.055], [-2.2, 1.04]]); v.line("#a82113", .02, [[.80, .60], [-.84, .62]]);
      v.line(DARK, .05, [[-.22, .985], [-.36, .985]]); v.line("#e9543f", .03, [[-.21, .995], [-.37, .995]]);
      v.line(DARK, .05, [[-.90, .985], [-1.04, .985]]); v.line("#e9543f", .03, [[-.89, .995], [-1.05, .995]]);
      v.fill(DARK, [[2.4, .80], [2.02, .87], [1.86, .985], [2.1, .995], [2.4, .98]]); v.fill("#dfe6e6", [[2.4, .84], [2.06, .89], [1.95, .965], [2.4, .96]]); v.fill("#f2b22e", [[2.05, .895], [1.98, .955], [2.06, .955]]);
      v.fill(DARK, [[-2.22, .85], [-2.6, .82], [-2.6, 1.15], [-2.25, 1.15]], .02); v.fill("#e9e4da", [[-2.27, 1.03], [-2.6, 1.03], [-2.6, 1.11], [-2.28, 1.11]]); v.fill("#ff3b26", [[-2.26, .95], [-2.6, .95], [-2.6, .99], [-2.26, .99]]);
      v.line(gap, .012, [[-2.2, .76], [-2.6, .745]]);
    });
    view(0, 627, 1862, 760, function (x) { return x + 2.57; }, across, function (v) {
      v.fill(DARK, [[.90, -.83], [.90, .83], [.15, .70], [.15, -.70]], .02);
      v.fill(GLASS, [[.84, -.79], [.84, .79], [.20, .665], [.20, -.665]], .02);
      v.line(DARK, .02, [[.80, .62], [.74, .02]]); v.line(DARK, .02, [[.80, -.08], [.74, -.68]]);
      both(function (s) { v.line("#a82113", .02, [[2.15, .50 * s], [1.4, .60 * s], [.95, .66 * s]]); v.line("#e9543f", .02, [[2.15, .47 * s], [1.4, .57 * s], [.95, .63 * s]]); v.line("#b8271a", .02, [[0, .42 * s], [-2.0, .42 * s]]); v.line("#7d160c", .012, [[2.2, .87 * s], [.9, .87 * s]]); });
      v.fill("#b8271a", [[-.10, -.36], [-.10, .36], [-.72, .36], [-.72, -.36]], .03); v.fill("#c22a1b", [[-.13, -.33], [-.13, .33], [-.69, .33], [-.69, -.33]], .03);
    });
    view(0, 1387, 760, 627, across, up, function (v) {
      v.fill(DARK, [[-1, .2], [1, .2], [1, .465], [-1, .465]]); v.fill("#8f8a80", [[-.42, .36], [.42, .36], [.36, .43], [-.36, .43]]);
      v.fill(DARK, [[-.56, .905], [-.50, .985], [.50, .985], [.56, .905]], .02);              // slim upper grille
      v.line("#4a443c", .008, [[-.53, .945], [.53, .945]]);
      v.fill(DARK, [[-.58, .635], [-.50, .825], [.50, .825], [.58, .635]], .03);              // big lower grille
      [.67, .71, .75, .79].forEach(function (y) { v.line("#4a443c", .009, [[-.55, y], [.55, y]]); });
      badge(v, 0, .935, .10); plate(v, .555);
      both(function (s) {
        v.fill(DARK, [[.54 * s, .87], [.62 * s, .985], [1 * s, 1.0], [1 * s, .80], [.72 * s, .80]], .02);
        v.fill("#dfe6e6", [[.59 * s, .885], [.65 * s, .965], [1 * s, .975], [1 * s, .835], [.74 * s, .83]]);
        v.oval(DARK, .76 * s, .90, .052, .052); v.oval("#ffffff", .76 * s, .90, .034, .034); v.fill("#f2b22e", [[.88 * s, .86], [.88 * s, .95], [1 * s, .95], [1 * s, .86]]);
        v.fill(DARK, [[.68 * s, .76], [.80 * s, .77], [.86 * s, .52], [.70 * s, .50]], .03); v.oval("#8f8a80", .765 * s, .60, .06, .06); v.oval("#fff6d8", .765 * s, .60, .042, .042);
      });
    });
    view(760, 1387, 760, 627, across, up, function (v) {
      v.fill(DARK, [[-1, .2], [1, .2], [1, .43], [-1, .43]]);
      v.fill(DARK, [[-.80, 1.20], [-.67, 1.63], [.67, 1.63], [.80, 1.20]], .05); v.fill("#33454d", [[-.70, 1.215], [-.60, 1.60], [.60, 1.60], [.70, 1.215]], .02);
      v.fill("#55686f", [[-.55, 1.215], [-.30, 1.60], [-.05, 1.60], [-.32, 1.215]]); v.line(DARK, .018, [[0, 1.215], [.36, 1.30]]);
      both(function (s) {
        v.fill(DARK, [[.72 * s, .84], [1 * s, .84], [1 * s, 1.15], [.72 * s, 1.15]], .025); v.fill("#e9e4da", [[.74 * s, 1.03], [1 * s, 1.03], [1 * s, 1.12], [.74 * s, 1.12]]);
        v.fill("#ff3b26", [[.74 * s, .945], [1 * s, .945], [1 * s, .995], [.74 * s, .995]]); v.fill("#8c1509", [[.74 * s, .86], [1 * s, .86], [1 * s, .92], [.74 * s, .92]]);
        v.line("#7d160c", .012, [[.69 * s, 1.17], [.69 * s, .76]]); v.fill("#7d160c", [[.62 * s, .56], [.84 * s, .57], [.84 * s, .62], [.62 * s, .61]]);
      });
      v.fill("#a82113", [[-.44, .985], [-.36, 1.075], [.36, 1.075], [.44, .985]], .02); v.text(CHROME, .083, 0, 1.03, "4RUNNER"); badge(v, 0, 1.135, .078);
      plate(v, .905); v.line("#7d160c", .014, [[-.92, .755], [.92, .755]]); v.fill("#b9ab92", [[-.66, .725], [.66, .725], [.66, .745], [-.66, .745]]);
      v.fill(DARK, [[-.20, .44], [.20, .44], [.17, .54], [-.17, .54]], .02);
    });
    // six-spoke wheel
    g.save(); g.translate(1780, 1650); var R = 240;
    g.fillStyle = "#26221d"; g.beginPath(); g.arc(0, 0, R, 0, 7); g.fill(); g.fillStyle = "#0f0d0b"; g.beginPath(); g.arc(0, 0, R * .73, 0, 7); g.fill();
    g.strokeStyle = "#c9c4b8"; g.lineWidth = 14; g.beginPath(); g.arc(0, 0, R * .70, 0, 7); g.stroke();
    for (var i = 0; i < 6; i++) { g.save(); g.rotate(i * Math.PI / 3); g.fillStyle = "#d6d1c5"; g.beginPath(); g.moveTo(-20, 20); g.lineTo(-38, -R * .70); g.lineTo(38, -R * .70); g.lineTo(20, 20); g.fill(); g.fillStyle = "#77716a"; g.fillRect(-6, -R * .66, 12, R * .40); g.restore(); }
    g.fillStyle = "#d6d1c5"; g.beginPath(); g.arc(0, 0, 46, 0, 7); g.fill(); g.fillStyle = "#3a342d"; g.beginPath(); g.arc(0, 0, 26, 0, 7); g.fill(); g.restore();
    // plain patches for small parts
    [[DARK, 1900], [RED, 1940], ["#8f8a80", 1980], [CHROME, 2020]].forEach(function (p) { g.fillStyle = p[0]; g.fillRect(p[1] - 20, 0, 40, 400); });
    return c;
  }
  var INK = 1900, BODY = 1940, GREY = 1980, SHINE = 2020;

  /* ---------------------------------------------------------------- mesh */
  var tris = []; // [ax,ay,az,au,av, b..., c...]
  function tri(a, b, c) { tris.push([a, b, c]); }
  function quad(a, b, c, d) { tri(a, b, c); tri(a, c, d); }
  var OUTLINE = [[2.32, .40], [2.318, .50], [2.31, .65], [2.30, .80], [2.27, .95], [2.22, 1.02], [2.08, 1.065], [1.7, 1.11], [1.3, 1.145], [.95, 1.17], [.86, 1.185],
    [.70, 1.305], [.50, 1.455], [.30, 1.60], [.17, 1.685], [.05, 1.725], [-.3, 1.757], [-.8, 1.77], [-1.3, 1.765], [-1.8, 1.745], [-2.12, 1.715], [-2.22, 1.69],
    [-2.27, 1.60], [-2.34, 1.40], [-2.41, 1.18], [-2.44, 1.05], [-2.465, .85], [-2.475, .755], [-2.53, .735], [-2.552, .66], [-2.558, .55], [-2.562, .44]];
  var FLOOR = [[2.32, .40], [1.9, .36], [.9, .36], [-.9, .37], [-1.9, .42], [-2.562, .44]];
  var WIDTH = [[1.80, .70], [1.72, .725], [1.17, .895], [1.08, .935], [.80, .955], [.55, .945], [.36, .90], [.2, .88]];
  function floorAt(x) {
    var y = along(FLOOR, x), dx = Math.min(Math.abs(x - AXLE), Math.abs(x + AXLE));
    return dx < ARCH ? Math.max(y, WHEEL + Math.sqrt(ARCH * ARCH - dx * dx)) : y;
  }
  function half(x, y) {
    var w = along(WIDTH, y), d = Math.min(Math.hypot(x - AXLE, y - WHEEL), Math.hypot(x + AXLE, y - WHEEL));
    w += .035 * smooth(ARCH + .13, ARCH + .05, d) * smooth(1.05, .9, y);                      // flared arches
    w -= .13 * Math.pow(smooth(1.75, 2.34, x), 2) + .07 * Math.pow(smooth(-2.2, -2.57, x), 2);
    return w;
  }
  function bend(x, y, z) { // plan-view curve of nose, windscreen and tail, and a slight crown on the roof
    var k = z * z;
    return [x - k * (.13 * smooth(1.6, 2.3, x) + .10 * smooth(1.18, 1.4, y) * smooth(-.1, .5, x)) + k * .06 * smooth(-2.1, -2.5, x), y - .045 * k * smooth(.95, 1.1, y), z];
  }
  function uvSide(x, y) { return [(x + 2.57) * PX, (1.85 - y) * PX]; }
  function vert(x, y, z, uv) { var p = bend(x, y, z); return [p[0], p[1], p[2], uv[0], uv[1]]; }

  var xs = OUTLINE.map(function (p) { return p[0]; });
  [AXLE, -AXLE].forEach(function (a) { for (var i = 0; i <= 20; i++) xs.push(a + ARCH * Math.cos(Math.PI * i / 20)); });
  for (var q = 2.2; q > -2.2; q -= .09) xs.push(q);
  xs.sort(function (a, b) { return b - a; });
  xs = xs.filter(function (x, i) { return !i || xs[i - 1] - x > .0015; });
  var ROWS = [0, .12, .24, .36, .48, .6, .7, .8, .88, .94, .975, 1], SPAN = 10, ROUND = .055;
  function column(x) {
    var lo = floorAt(x), hi = Math.max(along(OUTLINE, x), lo + .01), r = Math.min(ROUND, (hi - lo) / 2);
    return ROWS.map(function (t) {
      var y = lo + (hi - lo) * t, e = clamp((y - (hi - r)) / r, 0, 1);
      return [y, half(x, y) - r * (1 - Math.sqrt(1 - e * e))];
    });
  }
  function skin(x, y, z) { // which painting the strip across the car takes its colour from
    if (x > 2.2) return [(1 - z) * PX, 1387 + (1.85 - y) * PX];
    if (x < -2.2) return [760 + (1 + z) * PX, 1387 + (1.85 - y) * PX];
    return [(x + 2.57) * PX, 627 + (z + 1) * PX];
  }
  for (var i = 0; i + 1 < xs.length; i++) {
    var x0 = xs[i], x1 = xs[i + 1], c0 = column(x0), c1 = column(x1), s, j;
    for (s = -1; s <= 1; s += 2) for (j = 0; j + 1 < ROWS.length; j++) {
      var P = [[x0, c0[j]], [x1, c1[j]], [x1, c1[j + 1]], [x0, c0[j + 1]]].map(function (p) { return vert(p[0], p[1][0], p[1][1] * s, uvSide(p[0], p[1][0])); });
      if (s > 0) quad(P[0], P[3], P[2], P[1]); else quad(P[0], P[1], P[2], P[3]);
    }
    var a = c0[ROWS.length - 1], b = c1[ROWS.length - 1], mid = (x0 + x1) / 2, zone = mid > 2.2 ? 2.25 : mid < -2.2 ? -2.25 : 0;
    for (j = 0; j < SPAN; j++) {
      var u = j / SPAN * 2 - 1, w = (j + 1) / SPAN * 2 - 1;
      var top = [[x0, a, u], [x0, a, w], [x1, b, w], [x1, b, u]].map(function (p) {
        var z = p[1][1] * p[2]; var t = skin(zone || p[0], p[1][0], z);
        if (!zone) t = [(p[0] + 2.57) * PX, 627 + (z + 1) * PX];
        return vert(p[0], p[1][0], z, t);
      });
      quad(top[0], top[3], top[2], top[1]);
    }
    var f0 = c0[0], f1 = c1[0], ink = [INK, 200];
    quad(vert(x0, f0[0], -f0[1], ink), vert(x0, f0[0], f0[1], ink), vert(x1, f1[0], f1[1], ink), vert(x1, f1[0], -f1[1], ink));
  }
  // closed nose and tail
  [[xs[0], 1], [xs[xs.length - 1], -1]].forEach(function (e) {
    var c = column(e[0]), lo = c[0], hi = c[ROWS.length - 1];
    var p = [[lo, -1], [hi, -1], [hi, 1], [lo, 1]].map(function (q) { return vert(e[0], q[0][0], q[0][1] * q[1], [INK, 200]); });
    if (e[1] > 0) quad(p[0], p[1], p[2], p[3]); else quad(p[0], p[3], p[2], p[1]);
  });
  // a box given by its two ends along x: [x, y0, y1, z0, z1]
  function box(e, f, color) {
    var c = [color, 200], v = function (p, y, z) { return [p[0], p[y], p[z], c[0], c[1]]; };
    var A = [v(e, 1, 3), v(e, 2, 3), v(e, 2, 4), v(e, 1, 4)], B = [v(f, 1, 3), v(f, 2, 3), v(f, 2, 4), v(f, 1, 4)];
    quad(A[0], A[1], A[2], A[3]); quad(B[3], B[2], B[1], B[0]);
    for (var k = 0; k < 4; k++) { var n = (k + 1) % 4; quad(A[k], B[k], B[n], A[n]); }
  }
  [1, -1].forEach(function (s) {
    var z = function (a, b) { return s > 0 ? [a, b] : [-b, -a]; }, r = z(.585, .635), m = z(.90, 1.11), n = z(.86, .96), d = z(.70, .94);
    box([.02, 1.815, 1.855, r[0], r[1]], [-1.72, 1.815, 1.855, r[0], r[1]], GREY);            // roof rails on their feet
    box([.16, 1.70, 1.745, r[0], r[1]], [-.12, 1.72, 1.856, r[0], r[1]], INK); box([-1.58, 1.72, 1.856, r[0], r[1]], [-1.90, 1.70, 1.74, r[0], r[1]], INK);
    box([.70, 1.145, 1.30, m[0], m[1]], [.55, 1.135, 1.325, m[0], m[1]], BODY); box([.549, 1.15, 1.31, m[0], m[1]], [.54, 1.155, 1.305, m[0], m[1]], SHINE);
    box([.71, 1.12, 1.17, n[0], m[1]], [.56, 1.115, 1.165, n[0], m[1]], INK);
    box([-1.86, .20, .50, d[0], d[1]], [-1.885, .19, .50, d[0], d[1]], GREY); box([.90, .22, .46, d[0], d[1]], [.88, .21, .46, d[0], d[1]], GREY);
    box([.85, .30, .38, z(.80, .93)[0], z(.80, .93)[1]], [-.85, .30, .38, z(.80, .93)[0], z(.80, .93)[1]], INK);
  });
  box([-2.08, 1.70, 1.735, -.66, .66], [-2.40, 1.655, 1.70, -.64, .64], BODY);                // spoiler
  box([-2.40, 1.66, 1.695, -.14, .14], [-2.405, 1.665, 1.69, -.14, .14], INK);
  box([-2.50, .40, .47, -.06, .06], [-2.66, .40, .47, -.06, .06], INK);                       // tow hitch
  box([-1.95, 1.72, 1.80, .30, .33], [-2.06, 1.70, 1.73, .30, .33], INK);
  box([1.95, .30, .97, -.66, .66], [-2.1, .30, .97, -.66, .66], INK);                         // chassis, fills the wheel arches
  var bodyCount = tris.length * 3;

  // a wheel around the z axis, drawn four times
  (function () {
    var N = 36, ring = [[.27, -.125], [.36, -.125], [WHEEL, -.085], [WHEEL, .085], [.36, .125], [.285, .125], [.27, .095]];
    for (var i = 0; i < N; i++) {
      var a = i / N * 2 * Math.PI, b = (i + 1) / N * 2 * Math.PI;
      var at = function (r, z, t, rim) { return [r * Math.cos(t), r * Math.sin(t), z, rim ? 1780 + r / .39 * 240 * Math.cos(t) : INK, rim ? 1650 - r / .39 * 240 * Math.sin(t) : 200]; };
      for (var k = 0; k + 1 < ring.length; k++) quad(at(ring[k][0], ring[k][1], a), at(ring[k + 1][0], ring[k + 1][1], a), at(ring[k + 1][0], ring[k + 1][1], b), at(ring[k][0], ring[k][1], b));
      tri(at(0, .10, 0, true), at(.285, .10, a, true), at(.285, .10, b, true)); tri(at(0, -.1, 0), at(.29, -.1, b), at(.29, -.1, a));
    }
  })();

  // normals: averaged where faces meet at a shallow angle, so panels are smooth and real edges stay sharp
  function build() {
    var map = {}, normals = tris.map(function (t) {
      var a = t[0], b = t[1], c = t[2], u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    });
    var unit = function (n) { var l = Math.hypot(n[0], n[1], n[2]) || 1; return [n[0] / l, n[1] / l, n[2] / l]; }, flat = normals.map(unit);
    var key = function (p, i) { return (i * 3 < bodyCount ? "b" : "w") + Math.round(p[0] * 2000) + "," + Math.round(p[1] * 2000) + "," + Math.round(p[2] * 2000); };
    tris.forEach(function (t, i) { t.forEach(function (p) { var k = key(p, i); (map[k] = map[k] || []).push(i); }); });
    var out = new Float32Array(tris.length * 24), o = 0;
    tris.forEach(function (t, i) {
      t.forEach(function (p) {
        var n = [0, 0, 0], f = flat[i];
        map[key(p, i)].forEach(function (j) { var g = flat[j]; if (f[0] * g[0] + f[1] * g[1] + f[2] * g[2] > .72) for (var k = 0; k < 3; k++) n[k] += normals[j][k]; });
        n = unit(n); out.set([p[0], p[1], p[2], n[0], n[1], n[2], p[3] / 2048, p[4] / 2048], o); o += 8;
      });
    });
    return out;
  }

  /* ---------------------------------------------------------------- WebGL */
  function shader(type, src) { var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; }
  var program = gl.createProgram();
  gl.attachShader(program, shader(gl.VERTEX_SHADER, "attribute vec3 p,n;attribute vec2 t;uniform mat4 view,model;varying vec3 vn,vp;varying vec2 vt;" +
    "void main(){vec4 w=model*vec4(p,1.);vp=w.xyz;vn=mat3(model)*n;vt=t;gl_Position=view*w;}"));
  gl.attachShader(program, shader(gl.FRAGMENT_SHADER, "precision mediump float;varying vec3 vn,vp;varying vec2 vt;uniform sampler2D paint;uniform vec3 eye;" +
    "void main(){vec3 c=texture2D(paint,vt).rgb,n=normalize(vn),e=normalize(eye-vp);if(dot(n,e)<0.)n=-n;" +
    "vec3 l=normalize(vec3(.35,.85,.55));float d=max(dot(n,l),0.),sky=.5+.5*n.y,glass=smoothstep(.02,.07,c.b-c.r);" +
    "vec3 r=reflect(-e,n);float s=pow(max(dot(r,l),0.),36.),bright=max(c.r,max(c.g,c.b));" +
    "vec3 o=c*(.42+.30*sky+.55*d)+vec3(1.,.93,.8)*s*(.10+.30*bright);" +
    "o+=glass*(vec3(.36,.52,.56)*smoothstep(-.1,.75,r.y)*.62+s*.4);gl_FragColor=vec4(o,1.);}"));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, build(), gl.STATIC_DRAW);
  [["p", 3, 0], ["n", 3, 12], ["t", 2, 24]].forEach(function (a) { var l = gl.getAttribLocation(program, a[0]); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, a[1], gl.FLOAT, false, 32, a[2]); });
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, paint()); gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  var sharp = gl.getExtension("EXT_texture_filter_anisotropic"); if (sharp) gl.texParameteri(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
  gl.enable(gl.DEPTH_TEST);
  var U = {}; ["view", "model", "eye"].forEach(function (n) { U[n] = gl.getUniformLocation(program, n); });
  function mul(a, b) { var o = []; for (var c = 0; c < 4; c++) for (var r = 0; r < 4; r++) { var v = 0; for (var k = 0; k < 4; k++) v += a[k * 4 + r] * b[c * 4 + k]; o.push(v); } return o; }
  function turnY(t) { var c = Math.cos(t), s = Math.sin(t); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; }
  function turnX(t) { var c = Math.cos(t), s = Math.sin(t); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; }
  function turnZ(t) { var c = Math.cos(t), s = Math.sin(t); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; }
  function move(x, y, z) { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]; }

  // the canvas is 2:1; the wheels stand near its lower edge at every angle
  function draw(o) {
    var far = 13, zoom = 7.8, n = 5, f = 25;
    var lens = [zoom / 2, 0, 0, 0, 0, zoom, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0];
    var tilt = o.pitch, spread = Math.sin(tilt) * (.95 * Math.abs(Math.cos(o.yaw)) + 2.5 * Math.abs(Math.sin(o.yaw)));
    var view = mul(lens, mul(move(0, -1.30 + spread * .98, -far), turnX(tilt)));
    gl.viewport(0, 0, o.w || canvas.width, o.h || canvas.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniformMatrix4fv(U.view, false, view); gl.uniform3f(U.eye, 0, Math.sin(tilt) * far, Math.cos(tilt) * far);
    var car = mul(turnY(o.yaw), move(.12, 0, 0));
    gl.uniformMatrix4fv(U.model, false, car); gl.drawArrays(gl.TRIANGLES, 0, bodyCount);
    [[1, 1], [1, -1], [-1, 1], [-1, -1]].forEach(function (w) {
      var m = mul(car, move(AXLE * w[0], WHEEL, .815 * w[1]));
      if (w[0] > 0) m = mul(m, turnY(o.steer || 0));
      if (w[1] < 0) m = mul(m, turnY(Math.PI));
      gl.uniformMatrix4fv(U.model, false, mul(m, turnZ(-o.spin * w[1]))); gl.drawArrays(gl.TRIANGLES, bodyCount, tris.length * 3 - bodyCount);
    });
  }
  return { draw: draw };
};
