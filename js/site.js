// Sumer presentation: rolls the seal band with the scroll and starts
// each section's animation when it comes into view. The pages read
// fully without this script.
(function () {
  var root = document.documentElement;
  var waiting = false;

  function roll() {
    root.style.setProperty('--roll', String(Math.round(window.scrollY * 0.6)));
    waiting = false;
  }
  window.addEventListener('scroll', function () {
    if (!waiting) {
      waiting = true;
      window.requestAnimationFrame(roll);
    }
  }, { passive: true });

  var targets = document.querySelectorAll('[data-anim]');
  if (!('IntersectionObserver' in window)) { return; }
  var watcher = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting) {
        entry.target.classList.add('in');
        watcher.unobserve(entry.target);
      }
    });
  }, { rootMargin: '0px 0px -10% 0px' });
  targets.forEach(function (el) { watcher.observe(el); });
})();
