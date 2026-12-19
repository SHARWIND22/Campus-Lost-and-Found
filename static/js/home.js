/* MITE Lost & Found — landing page motion + micro-interactions.
   Loaded only by templates/index.html. Everything here is progressive
   enhancement: no effect is required for the page to work or be readable. */
(function () {
    'use strict';

    var doc = document;
    var body = doc.body;
    if (!body || !body.classList.contains('landing-page')) return;

    var root = doc.documentElement;
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var finePointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    var isDesktop = window.matchMedia('(min-width: 992px)').matches;

    function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }
    function round(value) { return Math.round(value * 100) / 100; }

    /* ---------------- Hero headline: word-by-word entrance ---------------- */
    var title = doc.querySelector('.hero-title');
    if (title) {
        if (reduceMotion) {
            title.classList.add('is-in');
        } else {
            var counter = { index: 0 };
            var splitWords = function (node) {
                Array.prototype.slice.call(node.childNodes).forEach(function (child) {
                    if (child.nodeType === 3) {
                        var parts = child.textContent.split(/(\s+)/);
                        var frag = doc.createDocumentFragment();
                        parts.forEach(function (part) {
                            if (!part) return;
                            if (/^\s+$/.test(part)) { frag.appendChild(doc.createTextNode(part)); return; }
                            var word = doc.createElement('span');
                            word.className = 'word';
                            word.style.setProperty('--word-i', counter.index++);
                            word.textContent = part;
                            frag.appendChild(word);
                        });
                        node.replaceChild(frag, child);
                    } else if (child.nodeType === 1 && child.tagName !== 'BR') {
                        // The gradient phrase uses background-clip: text, so it moves as one unit.
                        if (child.classList.contains('text-gradient') || child.classList.contains('word')) {
                            child.classList.add('word');
                            child.style.setProperty('--word-i', counter.index++);
                        } else {
                            splitWords(child);
                        }
                    }
                });
            };
            splitWords(title);
            // Wait for web fonts so the split happens against final glyph widths.
            var startTitle = function () {
                title.classList.add('split-ready');
                window.requestAnimationFrame(function () {
                    window.requestAnimationFrame(function () { title.classList.add('is-in'); });
                });
            };
            if (doc.fonts && doc.fonts.ready) {
                doc.fonts.ready.then(startTitle, startTitle);
            } else {
                window.requestAnimationFrame(startTitle);
            }
        }
    }

    /* ---------------- Scroll-linked motion: hero depth, steps track, CTA parallax ---------------- */
    var hero = doc.querySelector('.hero-landing');
    var heroBg = hero ? hero.querySelector('.hero-bg') : null;
    var cue = doc.querySelector('.hero-scroll-cue');
    var howGrid = doc.querySelector('.how-grid');
    var stepsTrack = doc.querySelector('.steps-track-fill');
    var ctaPanel = doc.querySelector('.cta-panel');
    var scrolling = false;

    function onScroll() {
        scrolling = false;
        var y = window.scrollY || window.pageYOffset;
        var vh = window.innerHeight || 1;

        if (hero) {
            var heroHeight = hero.offsetHeight || 1;
            var heroTop = hero.getBoundingClientRect().top;
            // Only animate the hero while any part of it is on screen.
            if (heroTop + heroHeight > 0 && !reduceMotion) {
                hero.style.setProperty('--hero-scroll', String(Math.min(y, heroHeight * 1.3)));
                hero.style.setProperty('--hero-progress', clamp(y / (heroHeight * 0.9), 0, 1).toFixed(3));
                if (heroBg) heroBg.style.backgroundPosition = '50% calc(42% + ' + round(y * 0.16) + 'px)';
            }
            if (cue) cue.classList.toggle('is-hidden', y > 90);
        }

        if (howGrid && stepsTrack && !reduceMotion) {
            var rect = howGrid.getBoundingClientRect();
            var distance = rect.height + vh * 0.35;
            var progress = (vh * 0.9 - rect.top) / Math.max(1, distance);
            stepsTrack.style.setProperty('--track', clamp(progress, 0, 1).toFixed(3));
        }

        if (ctaPanel && !reduceMotion) {
            var panel = ctaPanel.getBoundingClientRect();
            var p = clamp((vh - panel.top) / (vh + panel.height), 0, 1);
            ctaPanel.style.backgroundPosition = '50% calc(48% + ' + round((p - 0.5) * 44) + 'px)';
        }
    }

    if (!reduceMotion) {
        window.addEventListener('scroll', function () {
            if (!scrolling) { window.requestAnimationFrame(onScroll); scrolling = true; }
        }, { passive: true });
        window.addEventListener('resize', function () {
            if (!scrolling) { window.requestAnimationFrame(onScroll); scrolling = true; }
        }, { passive: true });
        onScroll();
    } else if (cue) {
        cue.classList.add('is-hidden');
    }

    /* ---------------- Section dot navigation ---------------- */
    var dotsNav = doc.querySelector('[data-section-dots]');
    if (dotsNav) {
        var sections = Array.prototype.slice.call(doc.querySelectorAll('.landing-page section[id]'));
        var dots = Array.prototype.slice.call(dotsNav.querySelectorAll('a[href^="#"]'));
        var setActive = function (id) {
            dots.forEach(function (dot) {
                var active = dot.getAttribute('href') === '#' + id;
                dot.classList.toggle('is-active', active);
                if (active) { dot.setAttribute('aria-current', 'true'); } else { dot.removeAttribute('aria-current'); }
            });
        };

        if ('IntersectionObserver' in window && sections.length) {
            var visibleSections = {};
            var dotsObserver = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) { visibleSections[entry.target.id] = entry.isIntersecting; });
                for (var i = 0; i < sections.length; i++) {
                    if (visibleSections[sections[i].id]) { setActive(sections[i].id); break; }
                }
            }, { rootMargin: '-45% 0px -45% 0px', threshold: 0 });
            sections.forEach(function (section) { dotsObserver.observe(section); });
        }

        var toggleDots = function () {
            var threshold = hero ? hero.offsetHeight * 0.55 : 420;
            dotsNav.classList.toggle('is-visible', (window.scrollY || window.pageYOffset) > threshold);
        };
        window.addEventListener('scroll', toggleDots, { passive: true });
        window.addEventListener('resize', toggleDots, { passive: true });
        toggleDots();
    }

    /* ---------------- Pointer glow for cards (any pointer type except touch) ---------------- */
    var glowCards = doc.querySelectorAll('.feature-card, .category-tile');
    glowCards.forEach(function (card) {
        card.addEventListener('pointermove', function (event) {
            if (event.pointerType === 'touch') return;
            var r = card.getBoundingClientRect();
            if (!r.width || !r.height) return;
            card.style.setProperty('--mx', (((event.clientX - r.left) / r.width) * 100).toFixed(1) + '%');
            card.style.setProperty('--my', (((event.clientY - r.top) / r.height) * 100).toFixed(1) + '%');
        });
    });

    /* ---------------- Reusable 3D tilt ---------------- */
    function attachTilt(el, options) {
        if (!el || !finePointer || reduceMotion) return;
        var max = options.max || 6;
        var lift = options.lift || 0;
        var glow = options.glow || null;
        var rect = null;
        var frame = null;
        var last = null;

        function apply() {
            frame = null;
            if (!rect || !last) return;
            var px = (last.clientX - rect.left) / rect.width;
            var py = (last.clientY - rect.top) / rect.height;
            var rx = (0.5 - py) * max * 2;
            var ry = (px - 0.5) * max * 2;
            el.style.transform = 'perspective(1000px) rotateX(' + rx.toFixed(2) + 'deg) rotateY(' + ry.toFixed(2) + 'deg) translateY(' + (-lift) + 'px)';
            if (glow) {
                glow.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
                glow.style.setProperty('--my', (py * 100).toFixed(1) + '%');
            }
        }

        el.addEventListener('pointerenter', function (event) {
            if (event.pointerType === 'touch') return;
            rect = el.getBoundingClientRect();
            el.classList.add('is-tilting');
        });
        el.addEventListener('pointermove', function (event) {
            if (event.pointerType === 'touch' || !rect || !rect.width || !rect.height) return;
            last = event;
            if (!frame) frame = window.requestAnimationFrame(apply);
        });
        var reset = function () {
            rect = null;
            last = null;
            if (frame) { window.cancelAnimationFrame(frame); frame = null; }
            el.classList.remove('is-tilting');
            el.style.transform = '';
        };
        el.addEventListener('pointerleave', reset);
        el.addEventListener('pointercancel', reset);
    }

    var boardShell = doc.querySelector('.live-board-shell');
    if (boardShell) attachTilt(boardShell, { max: 5, glow: boardShell.querySelector('.live-board') });
    doc.querySelectorAll('.feature-card').forEach(function (card) { attachTilt(card, { max: 5, lift: 4 }); });
    doc.querySelectorAll('.category-tile').forEach(function (tile) { attachTilt(tile, { max: 6, lift: 4 }); });

    /* ---------------- Magnetic buttons ---------------- */
    if (finePointer && !reduceMotion) {
        doc.querySelectorAll('.hero-actions .btn, .cta-actions .btn').forEach(function (btn) {
            var rect = null;
            btn.classList.add('is-magnetic');
            btn.addEventListener('pointerenter', function (event) {
                if (event.pointerType === 'mouse') rect = btn.getBoundingClientRect();
            });
            btn.addEventListener('pointermove', function (event) {
                if (event.pointerType !== 'mouse' || !rect || !rect.width) return;
                var dx = (event.clientX - (rect.left + rect.width / 2)) / (rect.width / 2);
                var dy = (event.clientY - (rect.top + rect.height / 2)) / (rect.height / 2);
                btn.style.transform = 'translate(' + (dx * 6).toFixed(1) + 'px, ' + (dy * 4 - 2).toFixed(1) + 'px)';
            });
            var reset = function () { rect = null; btn.style.transform = ''; };
            btn.addEventListener('pointerleave', reset);
            btn.addEventListener('pointercancel', reset);
            btn.addEventListener('blur', reset);
        });
    }

    /* ---------------- Ripple ink on buttons and weight chips ---------------- */
    doc.addEventListener('pointerdown', function (event) {
        if (reduceMotion || !event.target.closest) return;
        var target = event.target.closest('.landing-page .btn, .weight-chip');
        if (!target) return;
        var rect = target.getBoundingClientRect();
        var size = Math.max(rect.width, rect.height) * 1.1;
        var ink = doc.createElement('span');
        ink.className = 'ripple-ink';
        ink.style.width = ink.style.height = size + 'px';
        ink.style.left = (event.clientX - rect.left - size / 2) + 'px';
        ink.style.top = (event.clientY - rect.top - size / 2) + 'px';
        target.appendChild(ink);
        window.setTimeout(function () { if (ink.parentNode) ink.parentNode.removeChild(ink); }, 700);
    });

    /* ---------------- Interactive: what the matcher weighs ----------------
       Values mirror services/matching.py (_weighted_document):
       name ×4, category ×3, colour ×2, location ×2, description ×2;
       private identifying details are never used. */
    var explorer = doc.querySelector('[data-weight-explorer]');
    if (explorer) {
        var chips = Array.prototype.slice.call(explorer.querySelectorAll('[data-weight]'));
        var fill = explorer.querySelector('[data-weight-fill]');
        var note = explorer.querySelector('[data-weight-note]');
        var notes = {
            'Name': '<strong>Name ×4</strong> — the strongest signal. Words shared by both item names count the most.',
            'Category': '<strong>Category ×3</strong> — a shared category, such as Electronics, adds the next largest weight.',
            'Colour': '<strong>Colour ×2</strong> — matching colours strengthen the similarity score.',
            'Location': '<strong>Location ×2</strong> — the same campus spot in both reports adds weight.',
            'Description': '<strong>Description ×2</strong> — overlapping detail words in the two descriptions add weight.'
        };
        var privateNote = '<strong>Never used.</strong> Private identifying details stay out of matching and are visible only to you and administrators.';
        var autoTimer = null;
        var current = -1;

        var selectChip = function (index, manual) {
            current = index;
            chips.forEach(function (chip, i) {
                var on = i === index;
                chip.classList.toggle('is-active', on);
                chip.setAttribute('aria-pressed', on ? 'true' : 'false');
            });
            var chip = chips[index];
            var weight = parseFloat(chip.getAttribute('data-weight')) || 0;
            var field = chip.getAttribute('data-field');
            if (field === 'Private details') {
                fill.classList.add('is-zero');
                fill.style.width = '0%';
                note.innerHTML = privateNote;
            } else {
                fill.classList.remove('is-zero');
                fill.style.width = ((weight / 4) * 100) + '%';
                note.innerHTML = notes[field] || '';
            }
            if (manual && autoTimer) { window.clearInterval(autoTimer); autoTimer = null; }
        };

        chips.forEach(function (chip, i) {
            chip.style.setProperty('--chip-i', i);
            chip.addEventListener('click', function () { selectChip(i, true); });
        });
        explorer.addEventListener('focusin', function () {
            if (autoTimer) { window.clearInterval(autoTimer); autoTimer = null; }
        });

        if (chips.length) {
            selectChip(0, false);
            if (!reduceMotion) {
                autoTimer = window.setInterval(function () {
                    selectChip((current + 1) % chips.length, false);
                }, 2800);
            }
        }
    }
})();
