// One album: a wall that scrolls sideways, one scene per screen (wheel, drag, swipe, arrow keys), a car that drives along
// the road and the map as you go, and the photo viewer. Without JS the wall is a plain horizontal scroller.
(function () {
  var strip = document.getElementById("strip"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches,
      touch = matchMedia("(hover: none) and (pointer: coarse)").matches;
  var list = function (sel, from) { return [].slice.call((from || document).querySelectorAll(sel)); };
  document.documentElement.classList.add("js");

  var toyota = null; // the 3D car, once it is ready

  /* ---------------------------------------------------------------- one step, one scene */
  var scenes = list(".scene"), heads = [], here = 0, frame = 0;
  scenes.forEach(function (s, i) { if (s.hasAttribute("data-head")) heads.push(i); });
  function placeOf(i) { return i * strip.clientWidth; } // every scene is exactly one screen wide
  function nearest() { return Math.max(0, Math.min(scenes.length - 1, Math.round(strip.scrollLeft / strip.clientWidth))); }
  function stop() { cancelAnimationFrame(frame); frame = 0; }
  function goTo(i) {
    here = Math.max(0, Math.min(scenes.length - 1, i)); ahead();
    var from = strip.scrollLeft, to = placeOf(here), start = null, screens = Math.abs(to - from) / strip.clientWidth;
    stop();
    if (calm) { strip.scrollLeft = to; return; }
    if (touch) { strip.scrollTo({ left: to, behavior: "smooth" }); return; }
    // slower when the car moves on to the next stop, so there is time to see it drive
    var time = heads.indexOf(here) > 0 && screens <= 1.5 ? 1300 : Math.min(1500, 620 + screens * 90);
    frame = requestAnimationFrame(function move(now) {
      if (start === null) start = now;
      var t = Math.min(1, (now - start) / time), eased = 1 - Math.pow(1 - t, 3);
      strip.scrollLeft = from + (to - from) * eased;
      frame = t < 1 ? requestAnimationFrame(move) : 0;
    });
  }

  // photos of the next scenes load before they are needed, a TV is slow
  function ahead() { scenes.slice(here, here + 4).forEach(function (s) { list("img[loading=lazy]", s).forEach(function (m) { m.loading = "eager"; }); }); }
  // full screen for the film only, or for the whole page as in the slide show?
  function theatre() { var f = document.fullscreenElement || document.webkitFullscreenElement; return !!f && f !== document.documentElement; }

  // a wheel notch is one step; the long tail of a trackpad swipe is not a second one
  var sum = 0, lastWheel = 0, lastSize = 0, lockedUntil = 0;
  strip.addEventListener("wheel", function (e) {
    if (e.ctrlKey) return; // zooming
    e.preventDefault();
    var d = (Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY) * (e.deltaMode === 1 ? 40 : e.deltaMode === 2 ? 400 : 1),
        size = Math.abs(d), now = performance.now(), fresh = now - lastWheel > 180, fading = !fresh && size < 90 && size <= lastSize * 1.2;
    lastWheel = now; lastSize = size;
    if (fresh) sum = 0;
    if (now < lockedUntil) return;
    if (fading && lockedUntil && now - lockedUntil < 900) return;
    sum += d;
    if (Math.abs(sum) < 30) return;
    goTo(here + (sum > 0 ? 1 : -1)); sum = 0; lockedUntil = now + (size >= 90 ? 380 : 620);
  }, { passive: false });
  strip.addEventListener("touchstart", stop, { passive: true });

  document.addEventListener("keydown", function (e) {
    if (e.target.tagName === "VIDEO" && !showing || theatre()) return; // the player's own keys
    if (viewer && viewer.open || e.ctrlKey || e.metaKey || e.altKey) return;
    if (showing && (e.key === "Enter" || e.key === " " || e.key === "Escape")) { e.preventDefault(); endShow(); return; }
    if (/^(INPUT|BUTTON)$/.test(e.target.tagName) && e.key === " ") return;
    var to = { ArrowRight: here + 1, ArrowDown: here + 1, PageDown: here + 1, ArrowLeft: here - 1, ArrowUp: here - 1, PageUp: here - 1,
               Home: 0, End: scenes.length - 1 }[e.key];
    if (e.key === " " && e.target === strip) to = here + (e.shiftKey ? -1 : 1);
    if (to !== undefined) { e.preventDefault(); goTo(to); if (showing) plan(); }
  });
  // Tab lands on a photo off screen: bring its scene in
  strip.addEventListener("focusin", function (e) {
    var i = scenes.indexOf(e.target.closest(".scene"));
    if (i >= 0 && i !== here && !drag) goTo(i);
  });

  var drag = null;
  strip.addEventListener("pointerdown", function (e) {
    if (e.pointerType !== "mouse" || e.button) return;
    drag = { x: e.clientX, from: strip.scrollLeft, moved: false };
  });
  window.addEventListener("pointermove", function (e) {
    if (!drag || !drag.moved && Math.abs(e.clientX - drag.x) < 6) return;
    stop(); drag.moved = true; strip.classList.add("is-dragging");
    strip.scrollLeft = drag.from + (drag.x - e.clientX) * 1.3;
  });
  function drop(e) {
    if (!drag) return;
    var d = drag, dx = d.x - e.clientX; drag = null;
    if (!d.moved) return;
    var i = nearest();
    goTo(i === here && Math.abs(dx) > 60 ? here + (dx > 0 ? 1 : -1) : i);
    setTimeout(function () { strip.classList.remove("is-dragging"); }, 0);
  }
  window.addEventListener("pointerup", drop);
  window.addEventListener("pointercancel", drop);

  /* ---------------------------------------------------------------- steps at the sides, and the slide show */
  var steps = [document.querySelector(".step.is-prev"), document.querySelector(".step.is-next")], start = document.querySelector(".show-start"),
      showing = false, waiting = 0, idle = 0, reading = 0, shown = -1, lock = null, root = document.documentElement;
  steps.forEach(function (b, n) { b.addEventListener("click", function () { goTo(here + (n ? 1 : -1)); if (showing) plan(); }); });

  // how long a scene stays: long enough to read it, or to see its animation through
  function stay(s) {
    if (s === scenes[0]) return 900;
    var text = list("p, h3, .steps li", s).reduce(function (n, p) { return n + p.textContent.length; }, 0), read = s.matches(".is-photo") ? 6500 : Math.min(17000, 4000 + text * 52);
    return Math.max(read, calm ? 0 : s.matches("[data-play]") ? lasts(s) * 1000 + 1800 : s.matches("[data-years]") ? 14500 : s.matches("[data-zoom]") ? 10000 : 0);
  }
  function plan() {
    var s = scenes[here], video = s.matches("[data-film]") && s.querySelector("video");
    clearTimeout(waiting);
    if (!video) { waiting = setTimeout(further, stay(s) + (calm ? 0 : 1000)); return; }
    waiting = setTimeout(function () {
      function skip() { if (showing && scenes[here] === s) waiting = setTimeout(further, 5000); }
      video.onended = function () { if (showing && scenes[here] === s) further(); };
      var played = video.play(); if (played && played.catch) played.catch(skip);
    }, 2500);
  }
  function further() { if (here >= scenes.length - 1) { endShow(); return; } goTo(here + 1); plan(); }
  function rest() { // the pointer and the steps go away when nobody moves
    clearTimeout(idle); root.classList.remove("is-idle");
    if (showing || root.classList.contains("on-photo")) idle = setTimeout(function () { root.classList.add("is-idle"); }, 2500);
  }
  // a photo has the screen to itself: the bar leaves, the caption goes once it has been read, a moving pointer brings it back
  function caption() {
    clearTimeout(reading); root.classList.remove("is-read");
    reading = setTimeout(function () { root.classList.add("is-read"); }, 5000);
  }
  function arrive() {
    if (shown === here) return;
    shown = here; root.classList.toggle("on-photo", scenes[here].matches(".is-photo")); root.classList.remove("is-peek"); caption();
    if (!root.classList.contains("is-idle")) rest();
  }
  function awake() { // keep the screen on
    if (showing && navigator.wakeLock && !document.hidden) navigator.wakeLock.request("screen").then(function (l) { if (showing) lock = l; else l.release(); }, function () {});
  }
  function beginShow() {
    var full = root.requestFullscreen || root.webkitRequestFullscreen, asked;
    showing = true; rest(); awake(); plan();
    try { asked = full && full.call(root); if (asked && asked.catch) asked.catch(function () {}); } catch (err) { /* the show works in the window too */ }
  }
  function endShow() {
    if (!showing) return;
    showing = false; clearTimeout(waiting); rest();
    if (lock) { lock.release(); lock = null; }
    films.forEach(function (f) { f.video.pause(); });
    var leave = document.exitFullscreen || document.webkitExitFullscreen, left;
    if (leave && (document.fullscreenElement || document.webkitFullscreenElement)) { left = leave.call(document); if (left && left.catch) left.catch(function () {}); }
  }
  start.hidden = false; start.addEventListener("click", beginShow);
  ["pointermove", "pointerdown"].forEach(function (type) {
    document.addEventListener(type, function (e) {
      if (type === "pointermove" && !e.movementX && !e.movementY) return; // the page moved, not the pointer
      rest(); caption(); root.classList.toggle("is-peek", !showing && e.clientY > window.innerHeight - (root.classList.contains("is-peek") ? 130 : 60)); // the bar, for whoever reaches for it
    });
  });
  document.addEventListener("visibilitychange", awake);
  ["fullscreenchange", "webkitfullscreenchange"].forEach(function (type) {
    document.addEventListener(type, function () { if (!document.fullscreenElement && !document.webkitFullscreenElement) endShow(); });
  });
  // OK on the remote or a click anywhere stops the show; the steps keep it going
  document.addEventListener("click", function (e) {
    if (!showing || e.target.closest(".step")) return;
    e.preventDefault(); e.stopPropagation(); endShow();
  }, true);

  /* ---------------------------------------------------------------- car, maps and hills follow the wall */
  var marks = list(".dock li"), chapters = list(".chapter"), car = document.getElementById("car"), wheels = list(".wheel"),
      road = document.querySelector(".road i"), queued = false;
  var maps = list(".geo").map(function (svg) { return { done: list(".geo-done", svg), car: svg.querySelector(".geo-car"), body: svg.querySelector(".geo-car g") }; });
  var legs = maps.length ? maps[0].done : [], lengths = legs.map(function (p) { return p.getTotalLength(); });

  // scenes with an animation: played on arrival, once; the button plays it again
  var plays = list("[data-play]").map(function (el) { return { el: el, at: scenes.indexOf(el), seen: false, timer: 0 }; });
  function lasts(el) { return +el.dataset.play || 14.7; } // seconds
  function play(p) {
    clearTimeout(p.timer); p.el.classList.remove("is-playing"); void p.el.offsetWidth; // restarts the CSS animation
    p.seen = true; p.el.classList.add("is-playing", "was-played");
    p.timer = setTimeout(function () { p.el.classList.remove("is-playing"); }, lasts(p.el) * 1000);
  }
  if (!calm) plays.forEach(function (p) {
    var again = p.el.querySelector(".again");
    again.hidden = false; again.addEventListener("click", function () { play(p); });
  });

  // films: a big button to start, and a pause when the wall moves on
  var films = list("[data-film]").map(function (el) {
    var video = el.querySelector("video"), start = el.querySelector(".again");
    start.hidden = false;
    start.addEventListener("click", function () { video.focus({ preventScroll: true }); video.play(); });
    video.addEventListener("play", function () { start.hidden = true; });
    video.addEventListener("ended", function () { start.hidden = false; });
    el.querySelector(".screen").addEventListener("pointerdown", function (e) { e.stopPropagation(); }); // the player's sliders must not drag the wall
    return { video: video, at: scenes.indexOf(el) };
  });

  // maps that zoom in when their scene arrives
  var zooms = calm ? [] : list("[data-zoom]").map(function (el) { el.classList.add("is-far"); return { el: el, at: scenes.indexOf(el) }; });

  function follow() {
    queued = false;
    var x = strip.scrollLeft, w = strip.clientWidth, at = x / w, all = Math.max(1, scenes.length - 1);
    if (!frame) here = nearest();
    arrive(); steps[0].hidden = here === 0; steps[1].hidden = here === scenes.length - 1;
    // the road: from edge to edge over the whole album
    var along = Math.min(1, at / all), px = along * (w - car.clientWidth - 24) + 12;
    car.style.transform = "translate(" + px.toFixed(1) + "px," + (calm ? 0 : Math.sin(x / 40) * 1.2).toFixed(1) + "px)";
    road.style.transform = "scaleX(" + ((px + car.clientWidth / 2) / w).toFixed(4) + ")";
    wheels.forEach(function (g) { g.setAttribute("transform", "rotate(" + (x / 3 % 360).toFixed(1) + ")"); });
    if (toyota) toyota.drive(along, px, at);

    // the map: parked at a stop while its photos go by, driving while the next stop slides in
    var i = 0;
    while (i < heads.length - 1 && at >= heads[i + 1] - .001) i++;
    var part = i + 1 < heads.length ? Math.max(0, at - (heads[i + 1] - 1)) : 0;
    marks.forEach(function (li, n) { li.classList.toggle("is-here", n === Math.min(part > .5 ? i + 1 : i, marks.length - 1)); });
    if (legs.length) {
      var leg = Math.min(i, legs.length - 1), t = i > leg ? 1 : part, len = lengths[leg], path = legs[leg],
          p = path.getPointAtLength(len * t), q = path.getPointAtLength(len * Math.min(1, t + .02)), o = path.getPointAtLength(len * Math.max(0, t - .02));
      maps.forEach(function (m) {
        m.done.forEach(function (d, n) { d.style.strokeDashoffset = n < i ? 0 : n === i ? 1 - part : 1; });
        m.car.setAttribute("transform", "translate(" + p.x + " " + p.y + ")");
        m.body.setAttribute("transform", "scale(" + (q.x < o.x ? -1 : 1) + " 1)");
      });
    }
    films.forEach(function (f) {
      if (Math.abs(at - f.at) > .5 && !f.video.paused && !theatre() && !f.video.webkitDisplayingFullscreen) f.video.pause();
    });
    if (calm) return;
    plays.forEach(function (p) {
      var off = Math.abs(at - p.at);
      if (off < .05 && !p.seen) play(p);
      if (off > .95 && p.seen) { p.seen = false; clearTimeout(p.timer); p.el.classList.remove("is-playing", "was-played"); }
    });
    zooms.forEach(function (z) {
      var off = Math.abs(at - z.at);
      if (off < .05) z.el.classList.remove("is-far");
      if (off > .95) z.el.classList.add("is-far");
    });
    chapters.forEach(function (c) {
      var from = c.offsetLeft - x;
      if (from > w || from + c.offsetWidth < 0) return;
      list("[data-depth]", c).forEach(function (el) {
        el.style.transform = "translateX(" + (Math.max(-1, Math.min(1, (w / 2 - from) * el.dataset.depth / 1200)) * w * .38).toFixed(1) + "px)";
      });
    });
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(follow); } }
  strip.addEventListener("scroll", queue, { passive: true });
  window.addEventListener("resize", function () { stop(); strip.scrollLeft = placeOf(here); queue(); });
  follow();

  /* ---------------------------------------------------------------- the 4Runner: one WebGL model, copied to every place that shows it */
  function garage() {
    var studio = document.createElement("canvas"), runner = null, ratio = Math.min(2, window.devicePixelRatio || 1);
    studio.width = 1600; studio.height = 800;
    try { runner = window.Runner && Runner(studio); } catch (err) { /* the drawings stay */ }
    if (!runner) return;
    function place(el) { return { el: el, pen: el.getContext("2d") }; }
    function picture(p, o) {
      var w = Math.min(1600, Math.round(p.el.clientWidth * ratio / 2) * 2), h = w / 2;
      if (!w || studio.getContext("webgl").isContextLost()) return;
      if (p.el.width !== w) { p.el.width = w; p.el.height = h; }
      o.w = w; o.h = h; runner.draw(o);
      p.pen.clearRect(0, 0, w, h); p.pen.drawImage(studio, 0, 800 - h, w, h, 0, 0, w, h);
    }
    function park(box) { var c = document.createElement("canvas"); box.textContent = ""; box.appendChild(c); return place(c); }
    var small = park(car), el = document.getElementById("model"), big = el && place(el);
    document.documentElement.classList.add("has-3d");
    window.addEventListener("resize", function () { show(); });

    // on the first scene it turns slowly by itself; drag it to look around
    var yaw = -.6, pitch = .15, speed = calm ? 0 : .3, held = null, last = 0, running = false, visible = true;
    function show() { if (big) picture(big, { yaw: yaw, pitch: pitch, spin: .3, steer: .25 }); }
    function turn(now) {
      var dt = Math.min(.05, (now - last) / 1000); last = now;
      if (!held) { yaw += speed * dt; speed += ((calm ? 0 : .3) - speed) * Math.min(1, dt * 1.5); }
      show();
      running = visible && (held || Math.abs(speed) > .01);
      if (running) requestAnimationFrame(turn);
    }
    function wake() { if (big && !running) { running = true; last = performance.now(); requestAnimationFrame(turn); } }
    if (big) {
      el.hidden = false;
      el.addEventListener("pointerdown", function (e) {
        if (e.button) return;
        e.stopPropagation(); // the wall must not move along
        held = { x: e.clientX, y: e.clientY, t: performance.now() }; speed = 0; el.setPointerCapture(e.pointerId); el.classList.add("is-held"); wake();
      });
      el.addEventListener("pointermove", function (e) {
        if (!held) return;
        var now = performance.now(), dx = (e.clientX - held.x) * .011;
        yaw += dx; pitch = Math.max(.02, Math.min(.24, pitch + (e.clientY - held.y) * .003));
        speed = Math.max(-6, Math.min(6, dx / Math.max(.008, (now - held.t) / 1000)));
        held = { x: e.clientX, y: e.clientY, t: now };
      });
      ["pointerup", "pointercancel"].forEach(function (type) {
        el.addEventListener(type, function () { if (held && (calm || performance.now() - held.t > 90)) speed = 0; held = null; el.classList.remove("is-held"); wake(); });
      });
      show(); wake();
    }
    toyota = { drive: function (along, px, at) {
      // seen from the roadside: its nose while it comes, its tail once it has passed; the wheels roll without slipping
      picture(small, { yaw: -.42 + .84 * along, pitch: .05, spin: px / (small.el.clientWidth * .062) + at * 5, steer: 0 });
      var was = visible; visible = at < .98; if (visible && !was) wake();
    } };
    follow();
  }
  setTimeout(garage, 60); // the wall first, building the model takes a moment

  list('a[href^="#etap-"]').forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault(); goTo(heads[+a.getAttribute("href").slice(6)] || 0);
    });
  });

  /* ---------------------------------------------------------------- viewer: a native <dialog> */
  var viewer = document.getElementById("zoom"), img = document.getElementById("zoom-img"), cap = document.getElementById("zoom-cap"),
      when = document.getElementById("zoom-when"), count = document.getElementById("zoom-count"), at = 0, x0 = null,
      set = [].slice.call(document.querySelectorAll("a[data-photo]"));
  if (!viewer.showModal) return;

  function show(i) {
    at = (i + set.length) % set.length;
    var a = set[at], thumb = a.querySelector("img");
    img.removeAttribute("src"); // don't leave the previous photo up while this one loads
    img.width = thumb.getAttribute("width"); img.height = thumb.getAttribute("height");
    img.alt = thumb.alt; img.src = a.href;
    cap.textContent = a.dataset.caption; when.textContent = a.dataset.when;
    count.textContent = (at + 1) + " / " + set.length;
    if (set.length > 1) new Image().src = set[(at + 1) % set.length].href;
  }

  set.forEach(function (a, i) {
    a.addEventListener("click", function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); show(i);
      viewer.classList.add("is-blinking"); viewer.showModal();
      setTimeout(function () { viewer.classList.remove("is-blinking"); }, 700);
    });
  });
  viewer.querySelector(".zoom-close").addEventListener("click", function () { viewer.close(); });
  viewer.querySelector(".zoom-prev").addEventListener("click", function () { show(at - 1); });
  viewer.querySelector(".zoom-next").addEventListener("click", function () { show(at + 1); });
  viewer.addEventListener("click", function (e) { if (e.target === viewer) viewer.close(); });
  viewer.addEventListener("keydown", function (e) {
    if (e.key === "ArrowLeft") show(at - 1);
    if (e.key === "ArrowRight") show(at + 1);
  });
  viewer.addEventListener("touchstart", function (e) { x0 = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
  viewer.addEventListener("touchend", function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(dx < 0 ? at + 1 : at - 1);
  });
  // back on the wall, stand in front of the photo that was open last
  viewer.addEventListener("close", function () {
    var i = scenes.indexOf(set[at].closest(".scene"));
    if (i !== here) goTo(i);
    set[at].focus({ preventScroll: true });
  });
})();
