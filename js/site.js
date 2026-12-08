// Sumer presentation. The pages read fully without this script. It adds the
// motion, names each table cell for the phone layout, follows the reader
// along the section chips and runs the what-if sliders.
(function () {
  var root = document.documentElement;
  var reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  root.classList.add('js');
  var arabic = root.lang === 'ar';

  function each(list, fn) { Array.prototype.forEach.call(list, fn); }

  /* scroll: roll the seal band and fill the reading strip */
  var waiting = false;
  function onScroll() {
    var y = window.scrollY || 0;
    var room = root.scrollHeight - window.innerHeight;
    root.style.setProperty('--roll', String(Math.round(y * 0.6)));
    root.style.setProperty('--read', room > 0 ? Math.min(1, y / room).toFixed(4) : '0');
    waiting = false;
  }
  window.addEventListener('scroll', function () {
    if (!waiting) { waiting = true; window.requestAnimationFrame(onScroll); }
  }, { passive: true });
  onScroll();

  /* tables: copy each column's heading onto its cells, so a phone can show
     one card per row. Roles keep the table a table for screen readers once
     the phone layout turns its parts into blocks. */
  each(document.querySelectorAll('table.ledger:not(.ledger-wide)'), function (table) {
    var heads = [];
    each(table.querySelectorAll('thead th'), function (th) {
      th.setAttribute('role', 'columnheader');
      heads.push({
        text: th.textContent.trim(),
        side: th.classList.contains('th-a') ? 'a' : th.classList.contains('th-b') ? 'b' : ''
      });
    });
    table.setAttribute('role', 'table');
    each(table.querySelectorAll('thead, tbody'), function (group) { group.setAttribute('role', 'rowgroup'); });
    each(table.querySelectorAll('tr'), function (row) { row.setAttribute('role', 'row'); });
    each(table.querySelectorAll('tbody tr'), function (row) {
      each(row.children, function (cell, i) {
        if (cell.tagName === 'TH') { cell.setAttribute('role', 'rowheader'); return; }
        cell.setAttribute('role', 'cell');
        if (heads[i] && heads[i].text) {
          cell.setAttribute('data-label', heads[i].text);
          if (heads[i].side) { cell.setAttribute('data-side', heads[i].side); }
        }
      });
    });
    table.classList.add('ledger-cards');
  });

  /* big figures count up once, when they come into view */
  function countUp(el) {
    var parts = el.textContent.trim().match(/^(\u2066?[$−]*)(\d[\d,]*(?:\.\d+)?)(\D*)$/);
    if (!parts || el.hasAttribute('data-still')) { return; }
    var target = parseFloat(parts[2].replace(/,/g, ''));
    if (!(target >= 3)) { return; }
    var places = (parts[2].split('.')[1] || '').length;
    var grouped = parts[2].indexOf(',') > -1;
    var start = null;
    var final = el.textContent;
    var done = false;
    /* a throttled tab can stall the frames, so a timer always lands the real figure */
    window.setTimeout(function () { done = true; el.textContent = final; }, 1100);
    function frame(now) {
      if (done) { return; }
      if (start === null) { start = now; }
      var t = Math.min(1, (now - start) / 900);
      var value = target * (1 - Math.pow(1 - t, 3));
      var text = grouped
        ? value.toLocaleString('en-US', { minimumFractionDigits: places, maximumFractionDigits: places })
        : value.toFixed(places);
      el.textContent = parts[1] + text + parts[3];
      if (t < 1) { window.requestAnimationFrame(frame); }
    }
    window.requestAnimationFrame(frame);
  }

  /* reveal: add .in when a block comes into view */
  var revealed = '[data-anim], .shout, .chart, .bars, .receipt, .gates, .quarters, .cases, .funnel, .verdict, .facts, .zig';
  function show(el) {
    el.classList.add('in');
    if (!reduce && el.classList.contains('facts')) { each(el.querySelectorAll('.fact-n'), countUp); }
  }
  var targets = document.querySelectorAll(revealed);
  if ('IntersectionObserver' in window) {
    var watcher = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { show(entry.target); watcher.unobserve(entry.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    each(targets, function (el) { watcher.observe(el); });
  } else {
    each(targets, show);
  }

  /* chips: mark the section being read and keep its chip in view */
  var chips = document.querySelectorAll('.chip');
  var strip = document.querySelector('.chips-list');
  if (chips.length && strip && 'IntersectionObserver' in window) {
    var byId = {};
    each(chips, function (chip) { byId[chip.getAttribute('href').slice(1)] = chip; });
    var reader = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        var chip = byId[entry.target.id];
        if (!entry.isIntersecting || !chip) { return; }
        each(chips, function (other) { other.removeAttribute('aria-current'); });
        chip.setAttribute('aria-current', 'true');
        /* measured on screen, so it works in either direction */
        var box = chip.getBoundingClientRect(), frame = strip.getBoundingClientRect();
        var shift = (box.left + box.width / 2) - (frame.left + frame.width / 2);
        if (strip.scrollBy) { strip.scrollBy({ left: shift, behavior: reduce ? 'auto' : 'smooth' }); }
        else { strip.scrollLeft += shift; }
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    each(document.querySelectorAll('main section[id]'), function (section) { reader.observe(section); });
  }

  /* what-if sliders: one month of the business, recomputed on every move */
  function usd(value) {
    var sign = value <= -0.5 ? '−' : '';
    var size = Math.abs(value);
    var text;
    if (arabic) {
      if (size >= 999500) { text = (size / 1e6).toFixed(1).replace(/\.0$/, '') + ' مليون'; }
      else if (size >= 1000) { text = Math.round(size / 1000) + ' ألف'; }
      else { text = String(Math.round(size)); }
      return (sign ? '\u2066' + sign + text.replace(' ', '\u2069 ') : text) + ' دولار';
    }
    if (size >= 999500) { text = (size / 1e6).toFixed(1).replace(/\.0$/, '') + 'M'; }
    else if (size >= 1000) { text = Math.round(size / 1000) + 'K'; }
    else { text = String(Math.round(size)); }
    return sign + '$' + text;
  }
  each(document.querySelectorAll('.calc'), function (calc) {
    var data = calc.dataset;
    var fx = +data.fx, rew = +data.rew, ops = +data.ops, share = +data.share;
    var wallet = data.calc === 'a';
    var inputs = calc.querySelectorAll('input[type=range]');
    function out(key) { return calc.querySelector('[data-o="' + key + '"]'); }
    function update() {
      var v = {};
      each(inputs, function (input) {
        var shown = input.parentNode.querySelector('.calc-val');
        var number = (+input.value).toLocaleString('en-US');
        v[input.dataset.k] = +input.value;
        if (shown.dataset.unit === 'K') { shown.textContent = arabic ? number + ' ألف دولار' : '$' + number + 'K'; }
        else { shown.textContent = number + shown.dataset.unit; }
      });
      var fixed = v.f * 1000;
      var gross = v.n * v.v * (v.r / 100) / fx;            // commission, or the whole fee
      var income = wallet ? gross * share : gross;
      var back = gross * rew;
      var running = wallet ? 0 : v.n * v.v * ops / fx;
      var margin = income - back - running;
      out('income').textContent = usd(income);
      out('back').textContent = usd(-back);
      if (out('ops')) { out('ops').textContent = usd(-running); }
      out('fixed').textContent = usd(-fixed);
      out('result').textContent = usd(margin - fixed);
      out('meter').style.width = Math.max(0, Math.min(100, 100 * margin / fixed)) + '%';
      var even = out('even');
      var noun = even.getAttribute('data-noun');
      var count = margin > 0 ? (Math.ceil(fixed / (margin / v.n) / 500) * 500).toLocaleString('en-US') : '';
      if (arabic) {
        even.textContent = margin > 0
          ? 'التعادل عند ' + count + ' ' + noun + '، مع بقاء المؤشرات الثلاثة الأخرى كما هي.'
          : 'بهذه النسب لا يغطي أي عدد التكاليف.';
        return;
      }
      even.textContent = margin > 0
        ? 'Break-even at ' + (Math.ceil(fixed / (margin / v.n) / 500) * 500).toLocaleString('en-US') + ' ' + noun + ', with the other three sliders left alone.'
        : 'At these rates no number of ' + noun + ' covers the costs.';
    }
    each(inputs, function (input) { input.addEventListener('input', update); });
    update();
  });
})();
