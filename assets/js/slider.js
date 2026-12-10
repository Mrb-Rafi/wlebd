// Full-width bands: measure the scrollbar so they reach exactly to the page edges.
const setScrollbar = () => document.documentElement.style.setProperty("--sbw", `${window.innerWidth - document.documentElement.clientWidth}px`);
setScrollbar();
window.addEventListener("resize", setScrollbar);

// Phone menu: the button opens and closes the page list (see site.css). Without JavaScript the list
// simply stays visible under the logo.
(() => {
  const btn = document.querySelector(".menu-btn");
  if (!btn) return;
  const root = document.documentElement;
  root.classList.add("has-menu");
  btn.hidden = false;
  const label = btn.querySelector(".menu-label");
  const set = (open) => {
    root.classList.toggle("menu-open", open);
    btn.setAttribute("aria-expanded", String(open));
    label.textContent = open ? "Close" : "Menu";
  };
  btn.addEventListener("click", () => set(!root.classList.contains("menu-open")));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && root.classList.contains("menu-open")) { set(false); btn.focus(); } });
  document.querySelectorAll("#site-nav a").forEach((a) => a.addEventListener("click", () => set(false)));
  window.matchMedia("(min-width: 761px)").addEventListener("change", (m) => { if (m.matches) set(false); });
})();

// Winners slider: previous/next buttons, dots and gentle autoplay.
// Without JavaScript the slides still scroll sideways and the dots link to each slide.
document.querySelectorAll("[data-slider]").forEach((slider) => {
  const track = slider.querySelector(".slides");
  const slides = [...track.children];
  const dots = [...slider.querySelectorAll(".dot")];
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let current = 0;
  let timer = null;

  const go = (i) => {
    current = (i + slides.length) % slides.length;
    track.scrollTo({ left: slides[current].offsetLeft - track.offsetLeft, behavior: reduce ? "auto" : "smooth" });
  };
  const mark = () => dots.forEach((d, i) => d.setAttribute("aria-current", i === current ? "true" : "false"));

  slider.querySelector("[data-prev]").addEventListener("click", () => { stop(); go(current - 1); });
  slider.querySelector("[data-next]").addEventListener("click", () => { stop(); go(current + 1); });
  dots.forEach((d, i) => d.addEventListener("click", (e) => { e.preventDefault(); stop(); go(i); }));
  track.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") { e.preventDefault(); stop(); go(current + 1); }
    if (e.key === "ArrowLeft") { e.preventDefault(); stop(); go(current - 1); }
  });

  const seen = new IntersectionObserver((entries) => {
    entries.forEach((en) => { if (en.isIntersecting) { current = slides.indexOf(en.target); mark(); } });
  }, { root: track, threshold: 0.6 });
  slides.forEach((s) => seen.observe(s));

  const start = () => { if (!reduce && !timer) timer = setInterval(() => go(current + 1), 6000); };
  const stop = () => { clearInterval(timer); timer = null; };
  slider.addEventListener("mouseenter", stop);
  slider.addEventListener("focusin", stop);
  slider.addEventListener("mouseleave", start);
  slider.addEventListener("play", stop, true);
  new IntersectionObserver(([en]) => (en.isIntersecting ? start() : stop()), { threshold: 0.3 }).observe(slider);
  mark();
});

// Home hero slideshow. A photo comes on screen only once it has fully loaded and decoded, so the
// hero never shows an empty frame: if the next photo is still on its way, the current one simply
// stays a little longer. While a photo is on screen the next two load, one after the other, not all at once.
(() => {
  const box = document.querySelector(".hero-slides");
  if (!box) return;
  const slides = [...box.querySelectorAll(".hero-slide")];
  const ms = (parseFloat(box.dataset.seconds) || 3.5) * 1000;
  const fade = 900;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ready = new Map();   // slide -> promise that resolves true when its photo can be shown

  const load = (slide) => {
    if (ready.has(slide)) return ready.get(slide);
    const img = slide.querySelector("img");
    if (img.dataset.src) {
      if (img.dataset.srcset) img.srcset = img.dataset.srcset;
      img.src = img.dataset.src;
      img.removeAttribute("data-src");
      img.removeAttribute("data-srcset");
    }
    const p = (img.complete && img.naturalWidth ? Promise.resolve() : new Promise((ok, fail) => {
      img.addEventListener("load", ok, { once: true });
      img.addEventListener("error", fail, { once: true });
    })).then(() => img.decode && img.decode().catch(() => {})).then(() => true, () => false);
    ready.set(slide, p);
    return p;
  };

  let current = 0;
  load(slides[0]);
  if (reduce || slides.length < 2) return;

  const show = (i) => {
    const old = slides[current];
    old.classList.remove("is-on");
    old.classList.add("was-on");
    setTimeout(() => old.classList.remove("was-on"), fade + 50);
    slides[i].classList.add("is-on");
    current = i;
  };

  const step = async () => {
    // find the next photo that loads; skip any that fail
    let i = current;
    for (let tries = 0; tries < slides.length; tries++) {
      i = (i + 1) % slides.length;
      if (await load(slides[i])) break;
    }
    // while this photo is on screen, the next two are already loading
    load(slides[(i + 1) % slides.length]).then(() => load(slides[(i + 2) % slides.length]));
    while (document.hidden) await new Promise((r) => document.addEventListener("visibilitychange", r, { once: true }));
    if (i !== current) show(i);
    setTimeout(step, ms);
  };

  load(slides[0]).then(() => {
    load(slides[1]).then(() => load(slides[2 % slides.length]));
    setTimeout(step, ms);
  });
})();
