(() => {
  const SESSION_KEY = 'almawadda_session_v2';
  const API_BASE = (window.API_BASE || '').replace(/\/$/, '');
  const apiUrl = (path) => (!path || path.startsWith('http') ? path : `${API_BASE}${path}`);

  const state = {
    notebooks: [],
    bundle3Price: 280,
    activeCategory: 'arabic',
    selectedIds: new Set(), // Empty by default so user chooses freely
    currentStep: 1,
    maxReachedStep: 1,
    activePreviewNotebookId: 1,
    viewerPages: [],
    viewerIndex: 0,
    isLivePreview: false,
    demoPages: [],
    demoIndex: 0,
    watermarkEdited: false,
    isUploadingReceipt: false,
    currentOrder: null,
    pollTimer: null,
  };

  const CATEGORY_SHORT = {
    arabic: 'مراجعة',
    questions: '1000+110',
    religion: 'دينية',
    exams: 'امتحانات شاملة',
    rhetoric: 'البلاغة',
    revision: 'ليلة الامتحان',
  };

  const els = {
    heroSection: document.getElementById('heroSection'),
    heroQuickPreviewBtn: document.getElementById('heroQuickPreviewBtn'),
    stepButtons: [...document.querySelectorAll('.wizard-step-btn')],
    stepSections: [1, 2, 3, 4].map((n) => document.getElementById(`wizardStep${n}`)),
    categoryTabBtns: [...document.querySelectorAll('.category-tab')],
    specialOfferStrip: document.getElementById('specialOfferStrip'),
    selectedChipsBar: document.getElementById('selectedChipsBar'),
    selectedChipsTitle: document.getElementById('selectedChipsTitle'),
    selectedChipsTotal: document.getElementById('selectedChipsTotal'),
    selectedChipsList: document.getElementById('selectedChipsList'),
    catalogGrid: document.getElementById('catalogGrid'),
    topAddBundleBtn: document.getElementById('topAddBundleBtn'),
    step1CounterText: document.getElementById('step1CounterText'),
    step1Error: document.getElementById('step1Error'),
    toStep2Btn: document.getElementById('toStep2Btn'),
    backToStep1Btn: document.getElementById('backToStep1Btn'),
    backToStep2Btn: document.getElementById('backToStep2Btn'),
    backToStep3Btn: document.getElementById('backToStep3Btn'),
    notebookSelect: document.getElementById('notebookSelect'),
    teacherName: document.getElementById('teacherName'),
    seriesName: document.getElementById('seriesName'),
    phoneInput: document.getElementById('phoneInput'),
    opacitySelect: document.getElementById('opacitySelect'),
    watermarkText: document.getElementById('watermarkText'),
    heroQuickTeacher: document.getElementById('heroQuickTeacher'),
    heroPreviewSeries: document.getElementById('heroPreviewSeries'),
    heroPreviewTeacher: document.getElementById('heroPreviewTeacher'),
    heroPreviewPhone: document.getElementById('heroPreviewPhone'),
    customizerForm: document.getElementById('customizerForm'),
    previewBtn: document.getElementById('previewBtn'),
    proceedOrderBtn: document.getElementById('proceedOrderBtn'),
    customizerStatus: document.getElementById('customizerStatus'),
    viewerPageTitle: document.getElementById('viewerPageTitle'),
    viewerPageLabel: document.getElementById('viewerPageLabel'),
    viewerPageCounter: document.getElementById('viewerPageCounter'),
    viewerPanel: document.getElementById('viewerPanel'),
    viewerMainImg: document.getElementById('viewerMainImg'),
    viewerThumbs: document.getElementById('viewerThumbs'),
    prevPageBtn: document.getElementById('prevPageBtn'),
    nextPageBtn: document.getElementById('nextPageBtn'),
    zoomStageBtn: document.getElementById('zoomStageBtn'),
    phoneHint: document.getElementById('phoneHint'),
    demoModal: document.getElementById('demoModal'),
    demoModalTitle: document.getElementById('demoModalTitle'),
    demoModalLabel: document.getElementById('demoModalLabel'),
    demoPrevBtn: document.getElementById('demoPrevBtn'),
    demoNextBtn: document.getElementById('demoNextBtn'),
    demoCounter: document.getElementById('demoCounter'),
    demoMainImg: document.getElementById('demoMainImg'),
    demoThumbs: document.getElementById('demoThumbs'),
    closeDemoModalBtn: document.getElementById('closeDemoModalBtn'),
    lightboxModal: document.getElementById('lightboxModal'),
    lightboxImg: document.getElementById('lightboxImg'),
    lightboxCaption: document.getElementById('lightboxCaption'),
    closeLightboxBtn: document.getElementById('closeLightboxBtn'),
    sumOrderCode: document.getElementById('sumOrderCode'),
    sumNotebook: document.getElementById('sumNotebook'),
    sumTeacher: document.getElementById('sumTeacher'),
    sumSeriesPhone: document.getElementById('sumSeriesPhone'),
    sumAmount: document.getElementById('sumAmount'),
    step3AmountHighlight: document.getElementById('step3AmountHighlight'),
    instapayHandle: document.getElementById('instapayHandle'),
    instapayDirectLink: document.getElementById('instapayDirectLink'),
    vodafonePhone: document.getElementById('vodafonePhone'),
    vodafoneDirectLink: document.getElementById('vodafoneDirectLink'),
    instapayRecipient: document.getElementById('instapayRecipient'),
    receiptForm: document.getElementById('receiptForm'),
    receiptInput: document.getElementById('receiptInput'),
    receiptDropzone: document.getElementById('receiptDropzone'),
    receiptDropTitle: document.getElementById('receiptDropTitle'),
    receiptDropSub: document.getElementById('receiptDropSub'),
    receiptPreviewBox: document.getElementById('receiptPreviewBox'),
    receiptPreviewImg: document.getElementById('receiptPreviewImg'),
    uploadReceiptBtn: document.getElementById('uploadReceiptBtn'),
    step3Status: document.getElementById('step3Status'),
    resetSessionBtn: document.getElementById('resetSessionBtn'),
    startFreshBtn: document.getElementById('startFreshBtn'),
    finalOrderCode: document.getElementById('finalOrderCode'),
    refreshOrderBtn: document.getElementById('refreshOrderBtn'),
    checkoutStatus: document.getElementById('checkoutStatus'),
    downloadArea: document.getElementById('downloadArea'),
    downloadLinksList: document.getElementById('downloadLinksList'),
    downloadMeta: document.getElementById('downloadMeta'),
    mobileStep1Bar: document.getElementById('mobileStep1Bar'),
    mobileBarSummary: document.getElementById('mobileBarSummary'),
    mobileBarPrice: document.getElementById('mobileBarPrice'),
    mobileToStep2Btn: document.getElementById('mobileToStep2Btn'),
    openTrackModalBtn: document.getElementById('openTrackModalBtn'),
    trackOrderModal: document.getElementById('trackOrderModal'),
    trackOrderForm: document.getElementById('trackOrderForm'),
    trackCodeInput: document.getElementById('trackCodeInput'),
    trackOrderSubmitBtn: document.getElementById('trackOrderSubmitBtn'),
    closeTrackModalBtn: document.getElementById('closeTrackModalBtn'),
    trackOrderStatus: document.getElementById('trackOrderStatus'),
    whatsappSupportLink: document.getElementById('whatsappSupportLink'),
  };

  function saveSession() {
    try {
      const payload = {
        selectedIds: [...state.selectedIds],
        currentStep: state.currentStep,
        maxReachedStep: state.maxReachedStep,
        activePreviewNotebookId: state.activePreviewNotebookId,
        teacherName: els.teacherName.value,
        seriesName: els.seriesName.value,
        phone: els.phoneInput.value,
        watermarkText: els.watermarkText.value,
        watermarkEdited: state.watermarkEdited,
        watermarkOpacity: els.opacitySelect.value,
        orderCode: state.currentOrder ? state.currentOrder.order_code : null,
      };
      localStorage.setItem(SESSION_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage errors
    }
  }

  function loadSavedSession() {
    try {
      const raw = localStorage.getItem(SESSION_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function clearSavedSession() {
    try {
      localStorage.removeItem(SESSION_KEY);
    } catch {
      // Ignore
    }
  }

  function goToStep(stepNum, scrollTop = true) {
    const step = Math.max(1, Math.min(4, Number(stepNum)));
    state.currentStep = step;
    state.maxReachedStep = Math.max(state.maxReachedStep, step);

    // Show hero on Step 1; focus solely on the active step on Steps 2..4
    els.heroSection.classList.toggle('hidden-block', step > 1);

    els.stepSections.forEach((sec, idx) => {
      sec.classList.toggle('is-active', idx + 1 === step);
    });

    els.stepButtons.forEach((btn) => {
      const target = Number(btn.dataset.stepTarget);
      btn.classList.toggle('is-active', target === step);
      btn.classList.toggle('is-done', target < step);
      btn.disabled = target > state.maxReachedStep;
    });

    saveSession();
    syncMobileStickyBar();
    if (scrollTop) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  function syncMobileStickyBar() {
    if (!els.mobileStep1Bar) return;
    const count = state.selectedIds.size;
    const show = state.currentStep === 1 && count > 0;
    els.mobileStep1Bar.classList.toggle('hidden-block', !show);
    document.body.classList.toggle('has-sticky-bar', show);
    if (show) {
      const total = calculateTotal();
      const onlyPrepBundle = count === 3 && [1, 2, 3].every((id) => state.selectedIds.has(id));
      els.mobileBarSummary.textContent = onlyPrepBundle ? 'باقة الإعدادي (3 مذكرات)' : `مختار: ${count} مذكرة`;
      els.mobileBarPrice.textContent = `${total} ج.م`;
    }
  }

  function normalizeDigits(str) {
    const map = '٠١٢٣٤٥٦٧٨٩';
    return String(str || '').replace(/[٠-٩]/g, (d) => String(map.indexOf(d)));
  }

  function validatePhone(showMessage) {
    const digits = normalizeDigits(els.phoneInput.value).replace(/\D/g, '');
    const isValid = digits.length >= 10;
    if (els.phoneHint) {
      if (!isValid && showMessage) {
        els.phoneHint.textContent = 'اكتب رقم هاتف صحيح (11 رقماً مثل 01090301110) ليصلك رابط المذكرة على واتساب.';
        els.phoneHint.classList.remove('hidden-block');
      } else {
        els.phoneHint.classList.add('hidden-block');
      }
    }
    return isValid;
  }

  function attachSwipe(el, onNext, onPrev) {
    if (!el) return;
    let startX = 0;
    let startY = 0;
    el.addEventListener('touchstart', (ev) => {
      if (ev.touches.length !== 1) return;
      startX = ev.touches[0].clientX;
      startY = ev.touches[0].clientY;
    }, { passive: true });
    el.addEventListener('touchend', (ev) => {
      if (!ev.changedTouches.length) return;
      const dx = ev.changedTouches[0].clientX - startX;
      const dy = ev.changedTouches[0].clientY - startY;
      if (Math.abs(dx) >= 45 && Math.abs(dx) > Math.abs(dy) * 1.2) {
        if (dx > 0) onNext();
        else onPrev();
      }
    }, { passive: true });
  }

  function getSelectedNotebooks() {
    const ids = [...state.selectedIds].sort((a, b) => a - b);
    return ids.map((id) => state.notebooks.find((n) => n.id === id)).filter(Boolean);
  }

  function calculateTotal() {
    const chosen = getSelectedNotebooks();
    const hasArabicBundle = [1, 2, 3].every((id) => state.selectedIds.has(id));
    if (hasArabicBundle) {
      const otherSum = chosen
        .filter((n) => ![1, 2, 3].includes(n.id))
        .reduce((acc, nb) => acc + Number(nb.price), 0);
      return state.bundle3Price + otherSum;
    }
    return chosen.reduce((acc, nb) => acc + Number(nb.price), 0);
  }

  function formatShortProduct(nb) {
    if (nb.id === 17 || nb.id === 18) {
      return `امتحانات الوزارة + 110: ${nb.grade}`;
    }
    if (nb.id >= 29 && nb.id <= 31) {
      return `الباقة الامتحانية: ${nb.grade}`;
    }
    if (nb.category === 'arabic' && Number(nb.price) <= 50) {
      return `المختصرة: ${nb.grade}`;
    }
    const prefix = CATEGORY_SHORT[nb.category] || nb.title;
    return `${prefix}: ${nb.grade}`;
  }

  function formatPrepLabel(teacher) {
    const t = teacher.trim();
    return t.startsWith('إعداد') ? t : `إعداد ${t}`;
  }

  function syncPreviewNotebookChoices() {
    const chosen = getSelectedNotebooks();
    const list = chosen.length ? chosen : state.notebooks;
    if (!list.length) return;
    const prevId = Number(state.activePreviewNotebookId);
    const exists = list.some((n) => n.id === prevId);
    const nextId = exists ? prevId : list[0].id;
    els.notebookSelect.innerHTML = list
      .map((n) => `<option value="${n.id}">${n.title} — ${n.grade} (${n.price} ج.م)</option>`)
      .join('');
    els.notebookSelect.value = String(nextId);
    if (nextId !== state.activePreviewNotebookId || !state.viewerPages.length) {
      state.isLivePreview = false;
      loadFreePreviewForNotebook(nextId);
    }
  }

  function renderCategoryTabsAndChips() {
    if (els.specialOfferStrip) {
      els.specialOfferStrip.classList.toggle('hidden-block', state.activeCategory !== 'arabic');
    }

    const counts = { arabic: 0, questions: 0, religion: 0, exams: 0, rhetoric: 0, revision: 0 };
    getSelectedNotebooks().forEach((nb) => {
      if (counts[nb.category] !== undefined) counts[nb.category] += 1;
    });

    els.categoryTabBtns.forEach((btn) => {
      const cat = btn.dataset.category;
      const active = cat === state.activeCategory;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
      const badge = btn.querySelector('.tab-badge');
      if (badge) {
        const c = counts[cat] || 0;
        badge.textContent = String(c);
        badge.classList.toggle('hidden-block', c === 0);
      }
    });

    if (els.selectedChipsBar) {
      const chosen = getSelectedNotebooks();
      els.selectedChipsBar.classList.toggle('hidden-block', chosen.length === 0);
      if (chosen.length > 0) {
        const total = calculateTotal();
        els.selectedChipsTitle.textContent = `المختار (${chosen.length}):`;
        els.selectedChipsTotal.textContent = `${total} ج.م`;
        els.selectedChipsList.innerHTML = chosen.map((nb) => `
          <button type="button" class="selected-chip" data-remove-id="${nb.id}" aria-label="إزالة ${formatShortProduct(nb)}">
            <span>${formatShortProduct(nb)}</span>
            <span aria-hidden="true">×</span>
          </button>
        `).join('');
        els.selectedChipsList.querySelectorAll('.selected-chip').forEach((chip) => {
          chip.addEventListener('click', () => {
            state.selectedIds.delete(Number(chip.dataset.removeId));
            renderCatalog();
            syncHeroAndSummary();
            saveSession();
          });
        });
      }
    }
  }

  function syncHeroAndSummary() {
    const teacherRaw = els.teacherName.value.trim();
    const seriesRaw = els.seriesName.value.trim();
    const phoneRaw = els.phoneInput.value.trim();

    els.heroPreviewSeries.textContent = seriesRaw || 'سلسلة المودة';
    els.heroPreviewTeacher.textContent = formatPrepLabel(teacherRaw || 'أستاذ / حمدي مريم');
    els.heroPreviewPhone.textContent = phoneRaw || '01090301110';

    const chosen = getSelectedNotebooks();
    const total = calculateTotal();
    const hasArabicBundle = [1, 2, 3].every((id) => state.selectedIds.has(id));

    if (els.topAddBundleBtn) {
      els.topAddBundleBtn.textContent = hasArabicBundle
        ? 'تمت إضافة باقة الإعدادي (280 ج.م)'
        : '+ إضافة باقة الإعدادي (3 مذكرات)';
      els.topAddBundleBtn.classList.toggle('is-active-choice', hasArabicBundle);
    }

    if (chosen.length === 0) {
      els.step1CounterText.textContent = 'المختار: 0 مذكرة';
      els.sumNotebook.textContent = 'لم يتم اختيار مذكرة';
    } else {
      const names = chosen.map((n) => formatShortProduct(n)).join(' + ');
      els.step1CounterText.textContent = `المختار: ${chosen.length} — الإجمالي ${total} ج.م`;
      els.sumNotebook.textContent = names;
      els.step1Error.classList.add('hidden-block');
    }

    els.sumAmount.textContent = `${total} ج.م`;
    if (els.step3AmountHighlight) els.step3AmountHighlight.textContent = `${total} ج.م`;
    els.sumTeacher.textContent = teacherRaw || 'لم يُكتب بعد';
    els.sumSeriesPhone.textContent = [seriesRaw, phoneRaw].filter(Boolean).join(' | ') || 'لم يُكتبا بعد';
    renderCategoryTabsAndChips();
    syncMobileStickyBar();
    syncPreviewNotebookChoices();
  }

  function syncWatermarkDefault(force = false) {
    if (state.watermarkEdited && !force) return;
    const teacher = els.teacherName.value.trim();
    const series = els.seriesName.value.trim();
    const phone = els.phoneInput.value.trim();
    els.watermarkText.value = [series, teacher, phone].filter(Boolean).join(' — ');
  }

  function selectAllBundle() {
    [1, 2, 3].forEach((id) => state.selectedIds.add(id));
    renderCatalog();
    syncHeroAndSummary();
    saveSession();
  }

  function renderCatalog() {
    const visible = state.notebooks.filter((nb) => (nb.category || 'arabic') === state.activeCategory);
    els.catalogGrid.innerHTML = visible.map((nb) => {
      const isChecked = state.selectedIds.has(nb.id);
      const specs = (nb.highlights || []).map((h) => `<li>${h}</li>`).join('');
      const fc = nb.files_count || (nb.category === 'questions' ? 2 : 1);
      const isBundle = fc > 1 || nb.category === 'questions';
      const isShortArabic = nb.category === 'arabic' && Number(nb.price) <= 50;
      const isOffer = (nb.category === 'exams' && isBundle) || isShortArabic;
      const pagesLabel = fc === 2
        ? `ملفان (${nb.pages_count} صفحة)`
        : (fc > 2 ? `${fc} ملفات (${nb.pages_count} صفحة)` : `${nb.pages_count} صفحة`);
      const tagHtml = (nb.category === 'exams' || nb.category === 'arabic')
        ? `<div class="notebook-tag ${isOffer ? 'is-offer' : ''}">${nb.title}</div>`
        : '';
      return `
        <article class="notebook-item ${isChecked ? 'is-selected' : ''}">
          <img class="notebook-thumb" src="${apiUrl(nb.cover_url)}" alt="غلاف ${nb.title} ${nb.grade}">
          <div class="notebook-body">
            ${tagHtml}
            <h3>${nb.grade}</h3>
            <p class="notebook-desc">${nb.description}</p>
            <ul class="notebook-specs">${specs}</ul>
            <div class="notebook-foot">
              <div class="notebook-meta-row">
                <span class="price-figure">${nb.price} ج.م</span>
                <span class="pages-figure">${pagesLabel}</span>
              </div>
              <div class="notebook-btn-row">
                <button type="button" class="btn btn-secondary toggle-nb-btn ${isChecked ? 'is-active-choice' : ''}" data-id="${nb.id}">
                  ${isChecked ? 'مختارة (اضغط للإلغاء)' : '+ اختيار هذه المذكرة'}
                </button>
                <button type="button" class="btn btn-secondary demo-nb-btn" data-id="${nb.id}">
                  تصفح 7 صفحات مجانية
                </button>
              </div>
            </div>
          </div>
        </article>
      `;
    }).join('');

    els.catalogGrid.querySelectorAll('.toggle-nb-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = Number(btn.dataset.id);
        if (state.selectedIds.has(id)) {
          state.selectedIds.delete(id);
        } else {
          state.selectedIds.add(id);
        }
        renderCatalog();
        syncHeroAndSummary();
        saveSession();
      });
    });

    els.catalogGrid.querySelectorAll('.demo-nb-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        openDemoModal(Number(btn.dataset.id));
      });
    });
  }

  function openDemoModal(nbId) {
    const nb = state.notebooks.find((n) => n.id === nbId);
    if (!nb) return;
    state.demoPages = (nb.demo_pages && nb.demo_pages.length)
      ? nb.demo_pages
      : [{ url: nb.cover_url, label: 'الغلاف الخارجي', page_num: '1' }];
    state.demoIndex = 0;
    els.demoModalTitle.textContent = `7 صفحات مجانية: ${nb.grade}`;
    renderDemoModal();
    els.demoModal.classList.remove('hidden-block');
  }

  function renderDemoModal() {
    if (!state.demoPages.length) return;
    const total = state.demoPages.length;
    const idx = Math.max(0, Math.min(state.demoIndex, total - 1));
    state.demoIndex = idx;
    const cur = state.demoPages[idx];
    els.demoMainImg.src = apiUrl(cur.url);
    els.demoModalLabel.textContent = `${cur.label} (صفحة ${cur.page_num || idx + 1})`;
    els.demoCounter.textContent = `${idx + 1} / ${total}`;
    els.demoPrevBtn.disabled = idx === 0;
    els.demoNextBtn.disabled = idx >= total - 1;
    els.demoThumbs.innerHTML = state.demoPages.map((p, i) => `
      <button type="button" class="thumb-btn ${i === idx ? 'is-active' : ''}" data-demo-index="${i}" aria-label="عرض ${p.label}">
        <img src="${apiUrl(p.url)}" alt="${p.label}">
      </button>
    `).join('');
    els.demoThumbs.querySelectorAll('.thumb-btn').forEach((b) => {
      b.addEventListener('click', () => {
        state.demoIndex = Number(b.dataset.demoIndex);
        renderDemoModal();
      });
    });
  }

  function loadFreePreviewForNotebook(nbId) {
    state.activePreviewNotebookId = nbId;
    const nb = state.notebooks.find((n) => n.id === nbId);
    if (!nb) return;
    state.viewerPages = (nb.demo_pages && nb.demo_pages.length)
      ? nb.demo_pages
      : [{ url: nb.cover_url, label: 'الغلاف الخارجي', page_num: '1' }];
    state.viewerIndex = 0;
    els.viewerPageTitle.textContent = `معاينة مجانية: ${nb.grade}`;
    renderViewer();
  }

  function renderViewer() {
    if (!state.viewerPages.length) return;
    const total = state.viewerPages.length;
    const idx = Math.max(0, Math.min(state.viewerIndex, total - 1));
    state.viewerIndex = idx;
    const current = state.viewerPages[idx];

    els.viewerMainImg.src = apiUrl(current.url);
    els.viewerMainImg.alt = `${current.label} — صفحة ${current.page_num || idx + 1}`;
    els.viewerPageLabel.textContent = `${current.label} (صفحة ${current.page_num || idx + 1})`;
    els.viewerPageCounter.textContent = `${idx + 1} / ${total}`;
    els.prevPageBtn.disabled = idx === 0;
    els.nextPageBtn.disabled = idx >= total - 1;

    els.viewerThumbs.innerHTML = state.viewerPages.map((p, i) => `
      <button type="button" class="thumb-btn ${i === idx ? 'is-active' : ''}" data-index="${i}" aria-label="عرض ${p.label}">
        <img src="${apiUrl(p.url)}" alt="${p.label}">
      </button>
    `).join('');

    els.viewerThumbs.querySelectorAll('.thumb-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.viewerIndex = Number(btn.dataset.index);
        renderViewer();
      });
    });
  }

  async function runPreview(e) {
    e.preventDefault();
    if (!els.customizerForm.reportValidity()) return;
    saveSession();
    els.previewBtn.disabled = true;
    els.customizerStatus.className = 'status-banner';
    els.customizerStatus.textContent = 'جاري تجهيز 7 صفحات مجانية باسمك وعلامتك المائية...';

    try {
      const res = await fetch(apiUrl('/api/preview'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          notebook_id: Number(els.notebookSelect.value),
          teacher_name: els.teacherName.value.trim(),
          series_name: els.seriesName.value.trim(),
          phone: els.phoneInput.value.trim(),
          watermark_text: els.watermarkText.value.trim(),
          watermark_opacity: Number(els.opacitySelect.value),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر توليد المعاينة');

      state.isLivePreview = true;
      state.viewerPages = data.pages || [];
      state.viewerIndex = 0;
      els.viewerPageTitle.textContent = `معاينة مجانية باسمك (${data.preview_pages} من ${data.total_pages} صفحة)`;
      renderViewer();

      els.customizerStatus.className = 'status-banner is-success';
      els.customizerStatus.textContent = `تم تجهيز المعاينة المجانية باسمك خلال ${(data.elapsed_ms / 1000).toFixed(1)} ثانية. اضغط على الصفحة لتكبيرها.`;
      if (window.innerWidth <= 960 && els.viewerPanel) {
        els.viewerPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    } catch (err) {
      els.customizerStatus.className = 'status-banner is-error';
      els.customizerStatus.textContent = err.message;
    } finally {
      els.previewBtn.disabled = false;
    }
  }

  async function createOrderAndGoToStep3() {
    if (!els.customizerForm.reportValidity()) return;
    if (!validatePhone(true)) {
      els.phoneInput.focus();
      return;
    }
    const ids = [...state.selectedIds].sort((a, b) => a - b);
    if (!ids.length) {
      goToStep(1);
      return;
    }

    els.proceedOrderBtn.disabled = true;
    els.customizerStatus.className = 'status-banner';
    els.customizerStatus.textContent = 'جاري تجهيز طلبك والانتقال لصفحة الدفع...';

    try {
      const res = await fetch(apiUrl('/api/orders'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          notebook_ids: ids,
          teacher_name: els.teacherName.value.trim(),
          series_name: els.seriesName.value.trim(),
          phone: els.phoneInput.value.trim(),
          watermark_text: els.watermarkText.value.trim(),
          watermark_opacity: Number(els.opacitySelect.value),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر إنشاء الطلب');

      state.currentOrder = data.order;
      els.sumOrderCode.textContent = data.order.order_code;
      els.sumAmount.textContent = `${data.order.amount} ج.م`;
      if (els.step3AmountHighlight) els.step3AmountHighlight.textContent = `${data.order.amount} ج.م`;
      els.finalOrderCode.textContent = data.order.order_code;
      els.uploadReceiptBtn.disabled = false;
      els.downloadArea.classList.add('hidden-block');
      els.step3Status.className = 'status-banner is-success';
      els.step3Status.textContent = `تم إنشاء طلبك (${data.order.order_code}) بمبلغ ${data.order.amount} ج.م. حوّل المبلغ ثم ارفع صورة الإيصال.`;
      goToStep(3);
    } catch (err) {
      els.customizerStatus.className = 'status-banner is-error';
      els.customizerStatus.textContent = err.message;
    } finally {
      els.proceedOrderBtn.disabled = false;
    }
  }

  async function uploadReceipt(e) {
    if (e) e.preventDefault();
    if (!state.currentOrder || state.isUploadingReceipt) return;
    const file = els.receiptInput.files[0];
    if (!file) {
      els.step3Status.className = 'status-banner is-error';
      els.step3Status.textContent = 'اختر صورة إيصال التحويل أولاً من الزر بالأعلى.';
      return;
    }

    state.isUploadingReceipt = true;
    els.uploadReceiptBtn.disabled = true;
    els.step3Status.className = 'status-banner';
    els.step3Status.textContent = 'جاري رفع الإيصال...';

    try {
      const fd = new FormData();
      fd.append('receipt', file);
      const res = await fetch(apiUrl(`/api/orders/${state.currentOrder.order_code}/receipt`), {
        method: 'POST',
        body: fd,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'فشل رفع الإيصال');

      state.currentOrder = data.order;
      els.finalOrderCode.textContent = data.order.order_code;
      els.checkoutStatus.className = 'status-banner is-success';
      els.checkoutStatus.textContent = 'تم استلام إيصال التحويل بنجاح، وجاري مراجعته وتأكيده الآن. ستظهر روابط التحميل هنا تلقائياً فور التأكيد، وسيتم إرسال المذكرات لك على واتساب.';
      goToStep(4);
      startPolling(data.order.order_code);
    } catch (err) {
      els.step3Status.className = 'status-banner is-error';
      els.step3Status.textContent = err.message;
      els.uploadReceiptBtn.disabled = false;
    } finally {
      state.isUploadingReceipt = false;
    }
  }

  async function checkOrderStatus(code) {
    try {
      const res = await fetch(apiUrl(`/api/orders/${code}`));
      if (!res.ok) return;
      const data = await res.json();
      const order = data.order;
      state.currentOrder = order;
      els.sumOrderCode.textContent = order.order_code;
      els.sumAmount.textContent = `${order.amount} ج.م`;
      if (els.step3AmountHighlight) els.step3AmountHighlight.textContent = `${order.amount} ج.م`;
      els.finalOrderCode.textContent = order.order_code;

      if (order.status === 'pending_payment') {
        els.uploadReceiptBtn.disabled = false;
        els.step3Status.className = 'status-banner is-success';
        els.step3Status.textContent = `تم استرجاع طلبك المحفوظ (${order.order_code}). ارفع صورة الإيصال لإتمام الطلب.`;
      } else if (order.status === 'awaiting_admin') {
        els.uploadReceiptBtn.disabled = true;
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = `طلبك (${order.order_code}) بانتظار تأكيد التحويل... ستظهر ملفات التحميل هنا تلقائياً، وسيتم إرسال المذكرات لك على واتساب.`;
        startPolling(order.order_code);
      } else if (order.status === 'generating') {
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = 'تم تأكيد التحويل! جاري الآن طباعة اسمك وعلامتك المائية وتجهيز ملف PDF... وستظهر هنا فوراً وسيتم إرسال المذكرات لك على واتساب.';
        startPolling(order.order_code);
      } else if (order.status === 'approved' && data.download_links && data.download_links.length) {
        stopPolling();
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = 'مبروك! تم تجهيز مذكراتك الكاملة بنجاح. اضغط للتحميل:';
        els.downloadLinksList.innerHTML = data.download_links.map((item) => `
          <a href="${apiUrl(item.url)}" class="btn btn-primary" download>
            تحميل ${item.label || item.grade}${item.pages_count ? ` (${item.pages_count} صفحة PDF)` : ' (ملف PDF)'}
          </a>
        `).join('');
        els.downloadMeta.textContent = `كود الطلب: ${order.order_code} — رابط التحميل صالح لمدة أسبوع كامل (بعدد مرات تحميل مفتوح).`;
        els.downloadArea.classList.remove('hidden-block');
      } else if (order.status === 'rejected') {
        stopPolling();
        els.checkoutStatus.className = 'status-banner is-error';
        els.checkoutStatus.textContent = `لم يتم اعتماد الإيصال: ${order.admin_note || 'يرجى العودة ورفع صورة إيصال واضحة'}`;
        els.uploadReceiptBtn.disabled = false;
      }
    } catch {
      // Ignore transient polling errors
    }
  }

  function startPolling(code) {
    stopPolling();
    state.pollTimer = setInterval(() => checkOrderStatus(code), 3000);
  }

  function stopPolling() {
    if (state.pollTimer) {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function resetAll() {
    stopPolling();
    clearSavedSession();
    state.currentOrder = null;
    state.watermarkEdited = false;
    state.selectedIds = new Set();
    state.maxReachedStep = 1;
    els.teacherName.value = '';
    els.seriesName.value = '';
    els.phoneInput.value = '';
    els.watermarkText.value = '';
    els.heroQuickTeacher.value = '';
    els.receiptInput.value = '';
    if (els.receiptDropzone) els.receiptDropzone.classList.remove('has-file');
    if (els.receiptDropTitle) els.receiptDropTitle.textContent = 'اضغط هنا لاختيار صورة إيصال التحويل من المعرض';
    els.receiptPreviewBox.classList.add('hidden-block');
    els.downloadArea.classList.add('hidden-block');
    els.sumOrderCode.textContent = 'بانتظار إنشاء الطلب';
    els.uploadReceiptBtn.disabled = true;
    renderCatalog();
    syncHeroAndSummary();
    goToStep(1);
  }

  async function init() {
    try {
      const [cfgRes, nbRes] = await Promise.all([
        fetch(apiUrl('/api/config')),
        fetch(apiUrl('/api/notebooks')),
      ]);
      const cfg = await cfgRes.json();
      const nbData = await nbRes.json();

      state.bundle3Price = Number(cfg.bundle_3_price || nbData.bundle_3_price || 280);

      if (cfg.instapay) {
        els.instapayHandle.textContent = cfg.instapay.handle;
        els.instapayRecipient.textContent = cfg.instapay.recipient;
        if (cfg.instapay.url) els.instapayDirectLink.href = cfg.instapay.url;
      }
      if (cfg.vodafone_cash) {
        els.vodafonePhone.textContent = cfg.vodafone_cash.phone;
        if (cfg.vodafone_cash.url) els.vodafoneDirectLink.href = cfg.vodafone_cash.url;
        const waDigits = String(cfg.vodafone_cash.phone || '').replace(/\D/g, '');
        if (waDigits) {
          const intl = waDigits.startsWith('20') ? waDigits : `2${waDigits}`;
          const waHref = `https://wa.me/${intl}?text=${encodeURIComponent('السلام عليكم، أحتاج مساعدة في موقع سلسلة المودة')}`;
          document.querySelectorAll('.footer-support-link').forEach((link) => {
            link.href = waHref;
          });
        }
      }

      state.notebooks = nbData.notebooks || [];

      const saved = loadSavedSession();
      if (saved) {
        if (Array.isArray(saved.selectedIds)) {
          state.selectedIds = new Set(saved.selectedIds.map(Number));
        }
        if (saved.activePreviewNotebookId) {
          state.activePreviewNotebookId = Number(saved.activePreviewNotebookId);
        }
        if (saved.teacherName) {
          els.teacherName.value = saved.teacherName;
          els.heroQuickTeacher.value = saved.teacherName;
        }
        if (saved.seriesName) els.seriesName.value = saved.seriesName;
        if (saved.phone) els.phoneInput.value = saved.phone;
        if (saved.watermarkEdited) state.watermarkEdited = true;
        if (saved.watermarkText) {
          els.watermarkText.value = saved.watermarkText;
        } else {
          syncWatermarkDefault(true);
        }
        if (saved.watermarkOpacity) els.opacitySelect.value = saved.watermarkOpacity;
        if (saved.maxReachedStep) state.maxReachedStep = Number(saved.maxReachedStep);
      }

      renderCatalog();
      syncHeroAndSummary();

      if (saved && saved.currentStep && saved.currentStep > 1 && state.selectedIds.size > 0) {
        goToStep(saved.currentStep, false);
      } else {
        goToStep(1, false);
      }

      if (saved && saved.orderCode) {
        await checkOrderStatus(saved.orderCode);
      }
    } catch {
      els.customizerStatus.className = 'status-banner is-error';
      els.customizerStatus.textContent = 'تعذر الاتصال بالخادم.';
    }
  }

  // Wizard Step Navigation
  els.stepButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = Number(btn.dataset.stepTarget);
      if (target <= state.maxReachedStep) {
        goToStep(target);
      }
    });
  });

  function handleGoToStep2() {
    if (state.selectedIds.size === 0) {
      els.step1Error.textContent = 'اختر مذكرة واحدة على الأقل (أو اضغط على «+ إضافة الثلاث مذكرات معاً») للمتابعة.';
      els.step1Error.classList.remove('hidden-block');
      return;
    }
    els.step1Error.classList.add('hidden-block');
    syncPreviewNotebookChoices();
    goToStep(2);
  }

  els.toStep2Btn.addEventListener('click', handleGoToStep2);
  if (els.mobileToStep2Btn) {
    els.mobileToStep2Btn.addEventListener('click', handleGoToStep2);
  }

  els.backToStep1Btn.addEventListener('click', () => goToStep(1));
  els.backToStep2Btn.addEventListener('click', () => goToStep(2));
  els.backToStep3Btn.addEventListener('click', () => goToStep(3));

  els.topAddBundleBtn.addEventListener('click', selectAllBundle);
  els.categoryTabBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      state.activeCategory = btn.dataset.category || 'arabic';
      renderCatalog();
      renderCategoryTabsAndChips();
    });
  });
  els.heroQuickPreviewBtn.addEventListener('click', () => openDemoModal(1));

  els.heroQuickTeacher.addEventListener('input', () => {
    els.teacherName.value = els.heroQuickTeacher.value;
    syncWatermarkDefault();
    syncHeroAndSummary();
    saveSession();
  });

  [els.teacherName, els.seriesName, els.phoneInput].forEach((input) => {
    input.addEventListener('input', () => {
      syncWatermarkDefault();
      syncHeroAndSummary();
      if (input === els.phoneInput && els.phoneInput.value.trim()) {
        validatePhone(true);
      } else if (input === els.phoneInput) {
        validatePhone(false);
      }
      saveSession();
    });
  });

  els.phoneInput.addEventListener('blur', () => {
    if (els.phoneInput.value.trim()) validatePhone(true);
  });

  els.watermarkText.addEventListener('input', () => {
    state.watermarkEdited = els.watermarkText.value.trim() !== '';
    saveSession();
  });

  els.opacitySelect.addEventListener('change', saveSession);

  els.notebookSelect.addEventListener('change', () => {
    state.isLivePreview = false;
    loadFreePreviewForNotebook(Number(els.notebookSelect.value));
    saveSession();
  });

  els.prevPageBtn.addEventListener('click', () => {
    state.viewerIndex = Math.max(0, state.viewerIndex - 1);
    renderViewer();
  });

  els.nextPageBtn.addEventListener('click', () => {
    state.viewerIndex = Math.min(state.viewerPages.length - 1, state.viewerIndex + 1);
    renderViewer();
  });

  attachSwipe(
    els.viewerMainImg,
    () => {
      state.viewerIndex = Math.min(state.viewerPages.length - 1, state.viewerIndex + 1);
      renderViewer();
    },
    () => {
      state.viewerIndex = Math.max(0, state.viewerIndex - 1);
      renderViewer();
    },
  );

  attachSwipe(
    els.demoMainImg,
    () => {
      state.demoIndex = Math.min(state.demoPages.length - 1, state.demoIndex + 1);
      renderDemoModal();
    },
    () => {
      state.demoIndex = Math.max(0, state.demoIndex - 1);
      renderDemoModal();
    },
  );

  els.zoomStageBtn.addEventListener('click', () => {
    const current = state.viewerPages[state.viewerIndex];
    if (!current) return;
    els.lightboxImg.src = apiUrl(current.url);
    els.lightboxCaption.textContent = `${current.label} (صفحة ${current.page_num || state.viewerIndex + 1})`;
    els.lightboxModal.classList.remove('hidden-block');
  });

  els.demoPrevBtn.addEventListener('click', () => {
    state.demoIndex = Math.max(0, state.demoIndex - 1);
    renderDemoModal();
  });

  els.demoNextBtn.addEventListener('click', () => {
    state.demoIndex = Math.min(state.demoPages.length - 1, state.demoIndex + 1);
    renderDemoModal();
  });

  els.closeDemoModalBtn.addEventListener('click', () => {
    els.demoModal.classList.add('hidden-block');
  });

  els.demoModal.addEventListener('click', (e) => {
    if (e.target === els.demoModal) els.demoModal.classList.add('hidden-block');
  });

  els.closeLightboxBtn.addEventListener('click', () => {
    els.lightboxModal.classList.add('hidden-block');
  });

  els.lightboxModal.addEventListener('click', (e) => {
    if (e.target === els.lightboxModal) els.lightboxModal.classList.add('hidden-block');
  });

  els.receiptInput.addEventListener('change', () => {
    const file = els.receiptInput.files[0];
    if (!file) {
      els.receiptPreviewBox.classList.add('hidden-block');
      if (els.receiptDropzone) els.receiptDropzone.classList.remove('has-file');
      if (els.receiptDropTitle) els.receiptDropTitle.textContent = 'اضغط هنا لاختيار صورة إيصال التحويل من المعرض';
      return;
    }
    if (els.receiptDropzone) els.receiptDropzone.classList.add('has-file');
    if (els.receiptDropTitle) els.receiptDropTitle.textContent = `تم اختيار الصورة: ${file.name} (اضغط للتغيير)`;
    const reader = new FileReader();
    reader.onload = (ev) => {
      els.receiptPreviewImg.src = ev.target.result;
      els.receiptPreviewBox.classList.remove('hidden-block');
    };
    reader.readAsDataURL(file);
    if (state.currentOrder && !state.isUploadingReceipt) {
      uploadReceipt();
    }
  });

  if (els.openTrackModalBtn && els.trackOrderModal) {
    els.openTrackModalBtn.addEventListener('click', () => {
      els.trackOrderStatus.classList.add('hidden-block');
      els.trackOrderModal.classList.remove('hidden-block');
      els.trackCodeInput.focus();
    });
    els.closeTrackModalBtn.addEventListener('click', () => {
      els.trackOrderModal.classList.add('hidden-block');
    });
    els.trackOrderModal.addEventListener('click', (e) => {
      if (e.target === els.trackOrderModal) els.trackOrderModal.classList.add('hidden-block');
    });
    els.trackOrderForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const code = els.trackCodeInput.value.trim().toUpperCase();
      if (!code) return;
      els.trackOrderSubmitBtn.disabled = true;
      els.trackOrderStatus.classList.add('hidden-block');
      try {
        const res = await fetch(apiUrl(`/api/orders/${encodeURIComponent(code)}`));
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'لم يتم العثور على طلب بهذا الكود');
        els.trackOrderModal.classList.add('hidden-block');
        await checkOrderStatus(data.order.order_code);
        const targetStep = data.order.status === 'pending_payment' ? 3 : 4;
        state.maxReachedStep = Math.max(state.maxReachedStep, targetStep);
        goToStep(targetStep);
      } catch (err) {
        els.trackOrderStatus.className = 'status-banner is-error';
        els.trackOrderStatus.textContent = err.message;
        els.trackOrderStatus.classList.remove('hidden-block');
      } finally {
        els.trackOrderSubmitBtn.disabled = false;
      }
    });
  }

  els.resetSessionBtn.addEventListener('click', resetAll);
  els.startFreshBtn.addEventListener('click', resetAll);

  els.customizerForm.addEventListener('submit', runPreview);
  els.proceedOrderBtn.addEventListener('click', createOrderAndGoToStep3);
  els.receiptForm.addEventListener('submit', uploadReceipt);
  els.refreshOrderBtn.addEventListener('click', () => {
    if (state.currentOrder) checkOrderStatus(state.currentOrder.order_code);
  });

  document.querySelectorAll('.copy-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const target = document.getElementById(btn.dataset.copyTarget);
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.textContent.trim());
        const prev = btn.textContent;
        btn.textContent = 'تم النسخ';
        setTimeout(() => { btn.textContent = prev; }, 1600);
      } catch {
        // Fallback ignored
      }
    });
  });

  init();
})();
