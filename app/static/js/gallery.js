// Photo viewer for one album: a native <dialog>. Without JS the links simply open the large image.
(function () {
  var dlg = document.getElementById("zoom"), img = document.getElementById("zoom-img"),
      count = document.getElementById("zoom-count"), at = 0, x0 = null,
      set = [].slice.call(document.querySelectorAll("a[data-photo]"));
  if (!dlg || !dlg.showModal) return;

  function show(i) {
    at = (i + set.length) % set.length;
    var thumb = set[at].querySelector("img");
    img.removeAttribute("src"); // don't leave the previous photo up while this one loads
    img.width = thumb.getAttribute("width"); img.height = thumb.getAttribute("height");
    img.alt = thumb.alt; img.src = set[at].href;
    count.textContent = (at + 1) + " / " + set.length;
    if (set.length > 1) new Image().src = set[(at + 1) % set.length].href;
  }

  set.forEach(function (a, i) {
    a.addEventListener("click", function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); show(i); dlg.showModal();
    });
  });
  dlg.querySelector(".zoom-close").addEventListener("click", function () { dlg.close(); });
  dlg.querySelector(".zoom-prev").addEventListener("click", function () { show(at - 1); });
  dlg.querySelector(".zoom-next").addEventListener("click", function () { show(at + 1); });
  dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", function (e) {
    if (e.key === "ArrowLeft") show(at - 1);
    if (e.key === "ArrowRight") show(at + 1);
  });
  dlg.addEventListener("touchstart", function (e) { x0 = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
  dlg.addEventListener("touchend", function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(dx < 0 ? at + 1 : at - 1);
  });
  dlg.addEventListener("close", function () { set[at].focus(); });
})();
