/* Draws the ASCII knight into the hero. Runs only while visible, at a modest frame rate. */
(function () {
  "use strict";
  var canvas = document.querySelector("[data-knight]");
  if (!canvas || !window.Figure) return;
  var screen = new Figure.Screen(canvas);
  // ?still=1.2 shows a single frame at that angle, for screenshots and artwork
  var pose = /[?&]still=(-?[\d.]+)/.exec(location.search);
  var still = pose || matchMedia("(prefers-reduced-motion: reduce)").matches;
  var knight, tint = [0, 0], aim = [0, 0], visible = true, last = 0, angle = pose ? +pose[1] : -0.62;

  function layout() {
    var hero = canvas.parentNode, dpr = Math.min(window.devicePixelRatio || 1, 2);
    var text = document.querySelector("[data-hero-text]").getBoundingClientRect().bottom - hero.getBoundingClientRect().top;
    var piece = Math.max(Math.min((innerHeight - text - 30) / 1.12, hero.clientWidth * 0.40), hero.clientWidth < 760 ? 210 : 290);
    hero.style.height = Math.round(text + 30 + piece * 2.02) + "px";
    var box = { width: hero.clientWidth, height: hero.clientHeight };
    var small = box.width < 760, size = small ? 8 : 10;
    var cw = Math.round(size * 0.61 * dpr), ch = Math.round(size * 1.05 * dpr);
    screen.fit(Math.ceil(box.width * dpr / cw), Math.ceil(box.height * dpr / ch), cw, ch, size * dpr);
    canvas.style.width = canvas.width / dpr + "px"; canvas.style.height = canvas.height / dpr + "px";
    // The piece stands under the text, sized so that its whole head shows above the fold
    view.scale = piece * dpr / cw;
    view.aspect = ch / cw;
    view.cx = screen.cols / 2 - view.scale * 0.05;
    view.cy = (text + 30 + piece) * dpr / ch;
    view.fade = piece * 0.62 * dpr / ch;
    view.points = small ? 34000 : 0;
  }

  var view = { tilt: 0.19, board: 6.4, light: [-0.62, 0.62, 0.62] };

  function draw() {
    view.angle = angle;
    view.light[0] = -0.62 + tint[0] * 0.35; view.light[1] = 0.62 - tint[1] * 0.2;
    knight.frame(screen.cols, screen.rows, view);
    screen.show(knight.light, knight.glyph);
  }

  function tick(now) {
    if (visible && !document.hidden && now - last > 32) {
      var dt = Math.min(now - last, 80) / 1000;
      last = now;
      // Linger near the profile, where the silhouette is clearest
      angle += dt * (0.115 + 0.10 * Math.sin(angle) * Math.sin(angle));
      if (view.gain < 1) view.gain = Math.min(1, view.gain + dt * (0.25 + view.gain));
      tint[0] += (aim[0] - tint[0]) * 0.05; tint[1] += (aim[1] - tint[1]) * 0.05;
      draw();
    }
    requestAnimationFrame(tick);
  }

  var fonts = document.fonts ? document.fonts.load('400 9px "IBM Plex Mono"', "KQN#1a") : Promise.resolve();
  Promise.all([fetch(canvas.dataset.knight).then(function (r) { return r.arrayBuffer(); }), fonts]).then(function (got) {
    knight = new Figure(got[0]);
    view.gain = still ? 1 : 0;
    layout(); draw();
    if (!still) requestAnimationFrame(tick);
    var wait;
    addEventListener("resize", function () { clearTimeout(wait); wait = setTimeout(function () { layout(); draw(); }, 120); });
  }).catch(function () {});

  new IntersectionObserver(function (e) { visible = e[0].isIntersecting; }).observe(canvas);
  addEventListener("pointermove", function (e) { aim = [e.clientX / innerWidth * 2 - 1, e.clientY / innerHeight * 2 - 1]; }, { passive: true });
})();
