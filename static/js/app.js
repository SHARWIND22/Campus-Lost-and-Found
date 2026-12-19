/* MITE Lost & Found — global UI behaviour (vanilla JS, no dependencies beyond Bootstrap bundle) */
(function () {
    'use strict';

    const doc = document;
    const root = doc.documentElement;
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* ---------------- Scroll reveal (Intersection Observer) ---------------- */
    const revealItems = doc.querySelectorAll('[data-reveal]');
    if ('IntersectionObserver' in window && !prefersReducedMotion) {
        const revealObserver = new IntersectionObserver(function (entries, observer) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-visible');
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
        revealItems.forEach(function (el) { revealObserver.observe(el); });
    } else {
        revealItems.forEach(function (el) { el.classList.add('is-visible'); });
    }

    /* ---------------- Navbar shadow + scroll progress + back-to-top ---------------- */
    const navbar = doc.getElementById('appNavbar');
    const progress = doc.getElementById('pageProgress');
    const backToTop = doc.getElementById('backToTop');
    let ticking = false;

    function onScroll() {
        const scrolled = window.scrollY || window.pageYOffset;
        if (navbar) navbar.classList.toggle('scrolled', scrolled > 24);
        if (backToTop) backToTop.classList.toggle('show', scrolled > 480);
        if (progress) {
            const height = doc.documentElement.scrollHeight - window.innerHeight;
            const pct = height > 0 ? Math.min(100, (scrolled / height) * 100) : 0;
            progress.style.width = pct + '%';
        }
        ticking = false;
    }
    window.addEventListener('scroll', function () {
        if (!ticking) { window.requestAnimationFrame(onScroll); ticking = true; }
    }, { passive: true });
    onScroll();

    if (backToTop) {
        backToTop.addEventListener('click', function () {
            window.scrollTo({ top: 0, behavior: prefersReducedMotion ? 'auto' : 'smooth' });
        });
    }

    /* ---------------- Animated statistics (Intersection Observer + rAF) ---------------- */
    const counters = doc.querySelectorAll('[data-counter]');
    function animateCounter(el) {
        const target = parseInt(el.getAttribute('data-counter'), 10) || 0;
        if (prefersReducedMotion || target <= 0) { el.textContent = target.toLocaleString(); return; }
        const duration = 1100;
        const start = performance.now();
        function frame(now) {
            const t = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - t, 3);
            el.textContent = Math.round(target * eased).toLocaleString();
            if (t < 1) window.requestAnimationFrame(frame);
        }
        window.requestAnimationFrame(frame);
    }
    if ('IntersectionObserver' in window) {
        const counterObserver = new IntersectionObserver(function (entries, observer) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) { animateCounter(entry.target); observer.unobserve(entry.target); }
            });
        }, { threshold: 0.3 });
        counters.forEach(function (el) { counterObserver.observe(el); });
    } else {
        counters.forEach(function (el) { el.textContent = (parseInt(el.getAttribute('data-counter'), 10) || 0).toLocaleString(); });
    }

    /* ---------------- Page transition progress bar & loading overlay on form submit ---------------- */
    const loader = doc.getElementById('pageLoader');
    function startProgress() { if (progress) progress.classList.add('active'); }
    function finishProgress() { if (progress) { progress.style.width = '100%'; setTimeout(function () { progress.classList.remove('active'); progress.style.width = '0'; }, 350); } }

    doc.addEventListener('click', function (event) {
        const link = event.target.closest('a[href]');
        if (!link) return;
        const href = link.getAttribute('href');
        if (!href || href.charAt(0) === '#' || href.indexOf('mailto:') === 0 || href.indexOf('tel:') === 0) return;
        if (link.target === '_blank' || link.hasAttribute('download') || link.hasAttribute('data-no-progress')) return;
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
        if (link.hasAttribute('data-bs-toggle') || link.hasAttribute('data-bs-dismiss')) return;
        if (link.hostname && link.hostname !== window.location.hostname) return;
        startProgress();
    });

    window.addEventListener('pageshow', function (event) {
        if (event.persisted && progress) { progress.classList.remove('active'); progress.style.width = '0'; }
    });

    /* ---------------- Password visibility toggles ---------------- */
    doc.querySelectorAll('[data-toggle-password]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const input = doc.querySelector(btn.getAttribute('data-toggle-password'));
            if (!input) return;
            const showing = input.type === 'text';
            input.type = showing ? 'password' : 'text';
            btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
            const icon = btn.querySelector('i');
            if (icon) icon.className = showing ? 'bi bi-eye' : 'bi bi-eye-slash';
        });
    });

    /* ---------------- Password strength meter ---------------- */
    const meterInput = doc.querySelector('[data-password-meter]');
    const meterBar = doc.querySelector('[data-password-meter-bar]');
    if (meterInput && meterBar) {
        meterInput.addEventListener('input', function () {
            const value = meterInput.value;
            let score = 0;
            if (value.length >= 8) score++;
            if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score++;
            if (/\d/.test(value)) score++;
            if (/[^A-Za-z0-9]/.test(value) && value.length >= 10) score++;
            meterBar.setAttribute('data-strength', String(value ? Math.max(score, value.length ? 1 : 0) : 0));
            if (!value) meterBar.removeAttribute('data-strength');
        });
    }

    /* ---------------- Character counters for textareas ---------------- */
    doc.querySelectorAll('[data-char-target]').forEach(function (field) {
        const counter = doc.querySelector('[data-char-count="' + field.id + '"]');
        if (!counter) return;
        const update = function () { counter.textContent = field.value.length; };
        field.addEventListener('input', update);
        update();
    });

    /* ---------------- Auto submit filters & AUTO-FORM confirmations (select onchange) ---------------- */
    doc.querySelectorAll('[data-auto-submit]').forEach(function (control) {
        control.addEventListener('change', function () {
            const form = control.closest('form');
            if (!form) return;
            if (form.hasAttribute('data-auto-form') && control.name === 'status' || (form.hasAttribute('data-auto-form') && control.name === 'role')) {
                requestSubmitWithConfirm(form, function () { form.submit(); });
            } else {
                form.submit();
            }
        });
    });

    /* ---------------- Two-step confirmation modal for destructive actions ---------------- */
    const confirmEl = doc.getElementById('confirmModal');
    const confirmModal = (confirmEl && window.bootstrap) ? new window.bootstrap.Modal(confirmEl) : null;
    const confirmTitle = doc.getElementById('confirmTitle');
    const confirmMessage = doc.getElementById('confirmMessage');
    const confirmOk = doc.getElementById('confirmOk');
    const confirmIcon = doc.getElementById('confirmIcon');
    let pendingForm = null;
    let pendingCallback = null;

    function openConfirm(options, form) {
        if (!confirmModal) { if (window.confirm(options.message)) { if (form) form.submit(); } return; }
        pendingForm = form || null;
        pendingCallback = null;
        confirmTitle.textContent = options.title || 'Are you sure?';
        confirmMessage.textContent = options.message || '';
        confirmOk.textContent = options.button || 'Confirm';
        const danger = !!options.danger;
        confirmOk.className = 'btn ' + (danger ? 'btn-confirm-danger' : 'btn-brand');
        confirmIcon.className = 'confirm-icon' + (danger ? ' is-danger' : '');
        confirmIcon.innerHTML = '<i class="bi ' + (danger ? 'bi-exclamation-triangle' : 'bi-question-lg') + '"></i>';
        confirmModal.show();
    }

    function requestSubmitWithConfirm(form, callback) {
        const options = {
            title: form.getAttribute('data-confirm-title') || 'Please confirm',
            message: form.getAttribute('data-confirm') || 'Continue with this action?',
            button: form.getAttribute('data-confirm-button') || 'Confirm',
            danger: form.getAttribute('data-confirm-danger') !== 'false'
        };
        if (!confirmModal) {
            if (window.confirm(options.message)) callback();
            return;
        }
        pendingForm = form;
        pendingCallback = callback;
        openConfirm(options, null);
    }

    if (confirmOk) {
        confirmOk.addEventListener('click', function () {
            const form = pendingForm;
            const callback = pendingCallback;
            if (confirmModal) confirmModal.hide();
            if (callback) callback();
            else if (form) form.submit();
            pendingForm = null;
            pendingCallback = null;
        });
    }
    if (confirmEl) {
        confirmEl.addEventListener('hidden.bs.modal', function () { pendingForm = null; pendingCallback = null; });
    }

    /* Forms with data-confirm need the modal before default submission. */
    doc.addEventListener('submit', function (event) {
        const form = event.target;
        if (!(form instanceof HTMLFormElement)) return;

        if (form.hasAttribute('data-confirm') && !form.dataset.confirmed) {
            event.preventDefault();
            if (event.submitter && event.submitter.hasAttribute('data-loading-button')) { event.submitter.classList.remove('is-loading'); }
            requestSubmitWithConfirm(form, function () {
                form.dataset.confirmed = '1';
                if (typeof form.requestSubmit === 'function' && event.submitter && event.submitter.name) {
                    const hidden = doc.createElement('input');
                    hidden.type = 'hidden'; hidden.name = event.submitter.name; hidden.value = event.submitter.value;
                    form.appendChild(hidden);
                }
                form.submit();
            });
            return;
        }
        form.dataset.confirmed = '';
    }, true);

    /* ---------------- Loading state on POST forms ---------------- */
    let overlayTimer = null;
    doc.addEventListener('submit', function (event) {
        const form = event.target;
        if (!(form instanceof HTMLFormElement)) return;
        if (event.defaultPrevented) return;
        if (form.getAttribute('method') && form.getAttribute('method').toLowerCase() !== 'post') return;
        // Forms awaiting confirmation in the modal must not show the loading overlay yet.
        if (form.hasAttribute('data-confirm') && form.dataset.confirmed !== '1') return;
        const button = form.querySelector('[data-loading-button]');
        if (button) button.classList.add('is-loading');
        if (overlayTimer) clearTimeout(overlayTimer);
        overlayTimer = setTimeout(function () {
            if (loader) loader.classList.add('show');
        }, 280);
    });

    /* Auto-dismiss flash messages after a short while (except danger/warning which users should read) */
    doc.querySelectorAll('.flash-stack .alert').forEach(function (alert) {
        if (alert.classList.contains('alert-danger') || alert.classList.contains('alert-warning')) return;
        setTimeout(function () {
            if (!window.bootstrap) return;
            const instance = window.bootstrap.Alert.getOrCreateInstance(alert);
            instance.close();
        }, 6500);
    });

    /* ---------------- Upload dropzone with preview ---------------- */
    doc.querySelectorAll('[data-upload-zone]').forEach(function (zone) {
        const input = zone.querySelector('[data-image-input]');
        const preview = zone.querySelector('[data-upload-preview]');
        const image = zone.querySelector('[data-upload-image]');
        const empty = zone.querySelector('[data-upload-empty]');
        const change = zone.querySelector('[data-upload-change]');
        if (!input || !preview) return;
        const maxBytes = 5 * 1024 * 1024;
        const allowedTypes = ['image/png', 'image/jpeg', 'image/webp'];
        let objectUrl = null;

        function showError(message) {
            let box = zone.parentElement.querySelector('.upload-client-error');
            if (!box) { box = doc.createElement('div'); box.className = 'invalid-feedback d-block upload-client-error'; zone.parentElement.appendChild(box); }
            box.textContent = message;
        }
        function clearError() { const box = zone.parentElement.querySelector('.upload-client-error'); if (box) box.remove(); }

        function handleFile() {
            clearError();
            const file = input.files && input.files[0];
            if (!file) return;
            if (allowedTypes.indexOf(file.type) === -1) {
                showError('Please choose a PNG, JPG or WEBP image.');
                input.value = ''; return;
            }
            if (file.size > maxBytes) {
                showError('That image is larger than 5 MB. Please choose a smaller photo.');
                input.value = ''; return;
            }
            if (objectUrl) URL.revokeObjectURL(objectUrl);
            objectUrl = URL.createObjectURL(file);
            image.src = objectUrl; image.hidden = false;
            if (empty) empty.hidden = true;
            preview.classList.add('has-image');
            if (change) change.hidden = false;
        }
        input.addEventListener('change', handleFile);
        ['dragenter', 'dragover'].forEach(function (name) {
            zone.addEventListener(name, function (e) { e.preventDefault(); zone.classList.add('is-dragover'); });
        });
        ['dragleave', 'drop'].forEach(function (name) {
            zone.addEventListener(name, function (e) { e.preventDefault(); zone.classList.remove('is-dragover'); });
        });
        zone.addEventListener('drop', function (e) {
            const files = e.dataTransfer && e.dataTransfer.files;
            if (files && files.length) { input.files = files; handleFile(); }
        });
    });

    /* ---------------- Image preview modal on item details ---------------- */
    const previewBtn = doc.querySelector('[data-image-preview]');
    const imageModalEl = doc.getElementById('imageModal');
    if (previewBtn && imageModalEl && window.bootstrap) {
        const modal = new window.bootstrap.Modal(imageModalEl);
        previewBtn.addEventListener('click', function () { modal.show(); });
    }

    /* ---------------- Client-side hint for search form: trim empty inputs on GET submit ---------------- */
    doc.querySelectorAll('form[method="get"]').forEach(function (form) {
        form.addEventListener('submit', function () {
            Array.prototype.forEach.call(form.elements, function (field) {
                if (field.name && typeof field.value === 'string') field.value = field.value.trim();
            });
        });
    });

    /* ---------------- Hide empty form fields before POST? (not needed) ---------------- */
})();
