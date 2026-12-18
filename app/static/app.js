(() => {
  const SESSION_KEY = 'almawadda_session_v1';
  const API_BASE = (window.API_BASE || '').replace(/\/$/, '');
  const apiUrl = (path) => (!path || path.startsWith('http') ? path : `${API_BASE}${path}`);

  const state = {
    notebooks: [],
    bundle3Price: 280,
    selectedIds: new Set([1]),
    activePreviewNotebookId: 1,
    viewerPages: [],
    viewerIndex: 0,
    isLivePreview: false,
    watermarkEdited: false,
    currentOrder: null,
    pollTimer: null,
  };

  const els = {
    catalogGrid: document.getElementById('catalogGrid'),
    topAddBundleBtn: document.getElementById('topAddBundleBtn'),
    bundleSummaryTitle: document.getElementById('bundleSummaryTitle'),
    bundleSummarySub: document.getElementById('bundleSummarySub'),
    goToCustomizeBtn: document.getElementById('goToCustomizeBtn'),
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
    viewerMainImg: document.getElementById('viewerMainImg'),
    viewerThumbs: document.getElementById('viewerThumbs'),
    prevPageBtn: document.getElementById('prevPageBtn'),
    nextPageBtn: document.getElementById('nextPageBtn'),
    zoomStageBtn: document.getElementById('zoomStageBtn'),
    lightboxModal: document.getElementById('lightboxModal'),
    lightboxImg: document.getElementById('lightboxImg'),
    lightboxCaption: document.getElementById('lightboxCaption'),
    closeLightboxBtn: document.getElementById('closeLightboxBtn'),
    sumOrderCode: document.getElementById('sumOrderCode'),
    sumNotebook: document.getElementById('sumNotebook'),
    sumTeacher: document.getElementById('sumTeacher'),
    sumSeriesPhone: document.getElementById('sumSeriesPhone'),
    sumAmount: document.getElementById('sumAmount'),
    instapayHandle: document.getElementById('instapayHandle'),
    instapayDirectLink: document.getElementById('instapayDirectLink'),
    vodafonePhone: document.getElementById('vodafonePhone'),
    vodafoneDirectLink: document.getElementById('vodafoneDirectLink'),
    instapayRecipient: document.getElementById('instapayRecipient'),
    receiptForm: document.getElementById('receiptForm'),
    receiptInput: document.getElementById('receiptInput'),
    receiptPreviewBox: document.getElementById('receiptPreviewBox'),
    receiptPreviewImg: document.getElementById('receiptPreviewImg'),
    uploadReceiptBtn: document.getElementById('uploadReceiptBtn'),
    refreshOrderBtn: document.getElementById('refreshOrderBtn'),
    resetSessionBtn: document.getElementById('resetSessionBtn'),
    checkoutStatus: document.getElementById('checkoutStatus'),
    aiResultBox: document.getElementById('aiResultBox'),
    downloadArea: document.getElementById('downloadArea'),
    downloadLinksList: document.getElementById('downloadLinksList'),
    downloadMeta: document.getElementById('downloadMeta'),
  };

  function saveSession() {
    try {
      const payload = {
        selectedIds: [...state.selectedIds],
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
      // Ignore storage quota errors
    }
  }

  function loadSavedSession() {
    try {
      const raw = localStorage.getItem(SESSION_KEY);
      if (!raw) return null;
      return JSON.parse(raw);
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

  function getSelectedNotebooks() {
    const ids = [...state.selectedIds].sort((a, b) => a - b);
    return ids.map((id) => state.notebooks.find((n) => n.id === id)).filter(Boolean);
  }

  function calculateTotal() {
    const chosen = getSelectedNotebooks();
    if (chosen.length === 3) return state.bundle3Price;
    return chosen.reduce((acc, nb) => acc + Number(nb.price), 0);
  }

  function formatPrepLabel(teacher) {
    const t = teacher.trim();
    return t.startsWith('إعداد') ? t : `إعداد ${t}`;
  }

  function syncHeroAndSummary() {
    const teacherRaw = els.teacherName.value.trim();
    const seriesRaw = els.seriesName.value.trim();
    const phoneRaw = els.phoneInput.value.trim();

    // Hero live cover shows sample branding until user types their own
    els.heroPreviewSeries.textContent = seriesRaw || 'سلسلة المودة';
    els.heroPreviewTeacher.textContent = formatPrepLabel(teacherRaw || 'أستاذ / حمدي مريم');
    els.heroPreviewPhone.textContent = phoneRaw || '01090301110';

    const chosen = getSelectedNotebooks();
    const total = calculateTotal();
    const isFullBundle = chosen.length === 3;

    if (els.topAddBundleBtn) {
      els.topAddBundleBtn.textContent = isFullBundle
        ? 'تمت إضافة المذكرات الثلاثة (280 ج.م)'
        : '+ إضافة الثلاث مذكرات معاً';
      els.topAddBundleBtn.classList.toggle('is-active-choice', isFullBundle);
    }

    if (chosen.length === 0) {
      els.bundleSummaryTitle.textContent = 'لم تختر أي مذكرة بعد';
      els.bundleSummarySub.textContent = 'اختر مذكرة بـ 100 ج.م أو اختر الثلاث معاً بـ 280 ج.م.';
      els.sumNotebook.textContent = 'لم يتم اختيار مذكرة';
    } else if (isFullBundle) {
      els.bundleSummaryTitle.textContent = `المختار: الباقة الكاملة (3 مذكرات) بسعر ${total} ج.م بدلاً من 300 ج.م`;
      els.bundleSummarySub.textContent = 'تم تفعيل التوفير (20 ج.م) — ستستلم المذكرات الثلاث باسمك.';
      els.sumNotebook.textContent = 'الباقة الكاملة (الأول + الثاني + الثالث الإعدادي)';
    } else {
      const names = chosen.map((n) => n.grade).join(' + ');
      els.bundleSummaryTitle.textContent = `المختار: ${names} (${total} ج.م)`;
      els.bundleSummarySub.textContent = `أضف باقي الصفوف لتحصل على الثلاث معاً بـ ${state.bundle3Price} ج.م بدلاً من 300 ج.م.`;
      els.sumNotebook.textContent = names;
    }

    els.sumAmount.textContent = `${total} ج.م`;
    els.sumTeacher.textContent = teacherRaw || 'لم يُكتب بعد';
    els.sumSeriesPhone.textContent = [seriesRaw, phoneRaw].filter(Boolean).join(' | ') || 'لم يُكتبا بعد';
    els.proceedOrderBtn.disabled = chosen.length === 0;
  }

  function syncWatermarkDefault(force = false) {
    if (state.watermarkEdited && !force) return;
    const teacher = els.teacherName.value.trim();
    const series = els.seriesName.value.trim();
    const phone = els.phoneInput.value.trim();
    els.watermarkText.value = [series, teacher, phone].filter(Boolean).join(' — ');
  }

  function selectAllBundle(scrollToCatalog = false) {
    state.selectedIds = new Set(state.notebooks.map((n) => n.id));
    renderCatalog();
    syncHeroAndSummary();
    saveSession();
    if (scrollToCatalog) {
      document.getElementById('catalog').scrollIntoView({ behavior: 'smooth' });
    }
  }

  function renderCatalog() {
    els.catalogGrid.innerHTML = state.notebooks.map((nb) => {
      const isChecked = state.selectedIds.has(nb.id);
      const specs = (nb.highlights || []).map((h) => `<li>${h}</li>`).join('');
      return `
        <article class="notebook-item ${isChecked ? 'is-selected' : ''}">
          <img class="notebook-thumb" src="${apiUrl(nb.cover_url)}" alt="غلاف مذكرة ${nb.grade}">
          <div class="notebook-body">
            <h3>${nb.grade}</h3>
            <p class="notebook-desc">${nb.description}</p>
            <ul class="notebook-specs">${specs}</ul>
            <div class="notebook-foot">
              <div class="notebook-meta-row">
                <span class="price-figure">${nb.price} ج.م</span>
                <span class="pages-figure">${nb.pages_count} صفحة</span>
              </div>
              <div class="notebook-btn-row">
                <button type="button" class="btn btn-secondary toggle-nb-btn ${isChecked ? 'is-active-choice' : ''}" data-id="${nb.id}">
                  ${isChecked ? 'مختارة في الطلب' : '+ إضافة للطلب'}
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
          if (state.selectedIds.size > 1) {
            state.selectedIds.delete(id);
          }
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
        const id = Number(btn.dataset.id);
        state.selectedIds.add(id);
        state.isLivePreview = false;
        loadFreePreviewForNotebook(id);
        renderCatalog();
        syncHeroAndSummary();
        saveSession();
        document.getElementById('customizer').scrollIntoView({ behavior: 'smooth' });
      });
    });
  }

  function loadFreePreviewForNotebook(nbId) {
    state.activePreviewNotebookId = nbId;
    els.notebookSelect.value = String(nbId);
    const nb = state.notebooks.find((n) => n.id === nbId);
    if (!nb) return;

    state.viewerPages = (nb.demo_pages && nb.demo_pages.length)
      ? nb.demo_pages
      : [{ url: nb.cover_url, label: 'الغلاف الخارجي', page_num: '1' }];
    state.viewerIndex = 0;
    els.viewerPageTitle.textContent = `معاينة مجانية: ${nb.grade} (${state.viewerPages.length} صفحات)`;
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
    } catch (err) {
      els.customizerStatus.className = 'status-banner is-error';
      els.customizerStatus.textContent = err.message;
    } finally {
      els.previewBtn.disabled = false;
    }
  }

  async function createOrderAndScroll() {
    if (!els.customizerForm.reportValidity()) {
      document.getElementById('customizer').scrollIntoView({ behavior: 'smooth' });
      return;
    }
    const ids = [...state.selectedIds].sort((a, b) => a - b);
    if (!ids.length) return;

    els.proceedOrderBtn.disabled = true;
    els.checkoutStatus.className = 'status-banner';
    els.checkoutStatus.textContent = 'جاري تسجيل الطلب...';
    els.aiResultBox.classList.add('hidden-block');
    els.downloadArea.classList.add('hidden-block');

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
      saveSession();
      els.sumOrderCode.textContent = data.order.order_code;
      els.sumAmount.textContent = `${data.order.amount} ج.م`;
      els.uploadReceiptBtn.disabled = false;
      els.refreshOrderBtn.classList.remove('hidden-block');
      els.checkoutStatus.className = 'status-banner is-success';
      els.checkoutStatus.textContent = `تم حفظ طلبك (${data.order.order_code}) بمبلغ ${data.order.amount} ج.م. اضغط على رابط إنستاباي أو فودافون كاش للتحويل ثم ارفع صورة الإيصال.`;
      document.getElementById('checkout').scrollIntoView({ behavior: 'smooth' });
    } catch (err) {
      els.checkoutStatus.className = 'status-banner is-error';
      els.checkoutStatus.textContent = err.message;
    } finally {
      els.proceedOrderBtn.disabled = false;
    }
  }

  async function uploadReceipt(e) {
    e.preventDefault();
    if (!state.currentOrder) return;
    const file = els.receiptInput.files[0];
    if (!file) return;

    els.uploadReceiptBtn.disabled = true;
    els.checkoutStatus.className = 'status-banner';
    els.checkoutStatus.textContent = 'جاري رفع الإيصال وفحصه بالذكاء الاصطناعي...';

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
      saveSession();
      const ai = data.ai_result || {};
      els.aiResultBox.classList.remove('hidden-block');
      els.aiResultBox.className = `status-banner ${ai.accepted_by_ai ? 'is-success' : 'is-error'}`;
      els.aiResultBox.textContent = `نتيجة الفحص الآلي: ${ai.notes || ''} (رقم المرجع: ${ai.reference_number || 'غير متاح'})`;

      if (data.order.status === 'awaiting_admin') {
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = data.telegram_sent
          ? 'تم قبول الإيصال مبدئياً وإرساله للمراجعة عبر تيليجرام. تتحدث الصفحة تلقائياً فور الاعتماد.'
          : 'تم قبول الإيصال مبدئياً وهو بانتظار الاعتماد من لوحة المراجعة (/admin) أو تيليجرام.';
        startPolling(data.order.order_code);
      } else {
        els.checkoutStatus.className = 'status-banner is-error';
        els.checkoutStatus.textContent = 'لم يتم قبول الإيصال. يمكنك التأكد من الصورة وإعادة المحاولة.';
        els.uploadReceiptBtn.disabled = false;
      }
    } catch (err) {
      els.checkoutStatus.className = 'status-banner is-error';
      els.checkoutStatus.textContent = err.message;
      els.uploadReceiptBtn.disabled = false;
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
      els.refreshOrderBtn.classList.remove('hidden-block');

      if (order.status === 'pending_payment') {
        els.uploadReceiptBtn.disabled = false;
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = `تم استرجاع طلبك المحفوظ (${order.order_code}). ارفع صورة إيصال التحويل لإتمام الطلب.`;
      } else if (order.status === 'awaiting_admin') {
        els.uploadReceiptBtn.disabled = true;
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = `طلبك (${order.order_code}) قيد المراجعة النهائية، وسيظهر التحميل هنا تلقائياً.`;
        startPolling(order.order_code);
      } else if (order.status === 'approved' && data.download_links && data.download_links.length) {
        stopPolling();
        els.checkoutStatus.className = 'status-banner is-success';
        els.checkoutStatus.textContent = 'تمت الموافقة وتوليد مذكراتك الكاملة بنجاح!';
        els.downloadLinksList.innerHTML = data.download_links.map((item) => `
          <a href="${apiUrl(item.url)}" class="btn btn-primary" download>
            تحميل مذكرة ${item.grade} (${item.pages_count} صفحة PDF)
          </a>
        `).join('');
        els.downloadMeta.textContent = `كود الطلب: ${order.order_code} — رابط التحميل مؤقت وآمن.`;
        els.downloadArea.classList.remove('hidden-block');
      } else if (order.status === 'rejected') {
        stopPolling();
        els.checkoutStatus.className = 'status-banner is-error';
        els.checkoutStatus.textContent = `تم رفض الطلب: ${order.admin_note || 'يرجى إعادة رفع صورة الإيصال'}`;
        els.uploadReceiptBtn.disabled = false;
      }
    } catch {
      // Ignore transient errors
    }
  }

  function startPolling(code) {
    stopPolling();
    state.pollTimer = setInterval(() => checkOrderStatus(code), 4000);
  }

  function stopPolling() {
    if (state.pollTimer) {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function setupScrollStepHighlight() {
    const sections = ['catalog', 'customizer', 'checkout']
      .map((id) => document.getElementById(id))
      .filter(Boolean);
    const links = document.querySelectorAll('[data-step-link]');
    if (!('IntersectionObserver' in window) || !sections.length) return;

    const obs = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          links.forEach((lnk) => {
            lnk.classList.toggle('is-current-step', lnk.dataset.stepLink === entry.target.id);
          });
        }
      }
    }, { rootMargin: '-30% 0px -55% 0px' });

    sections.forEach((sec) => obs.observe(sec));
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
      }

      state.notebooks = nbData.notebooks || [];
      els.notebookSelect.innerHTML = state.notebooks
        .map((n) => `<option value="${n.id}">${n.grade} (${n.pages_count} صفحة — ${n.price} ج.م)</option>`)
        .join('');

      // Restore only what the user actually entered in this browser session
      const saved = loadSavedSession();
      if (saved) {
        if (Array.isArray(saved.selectedIds) && saved.selectedIds.length) {
          state.selectedIds = new Set(saved.selectedIds.map(Number));
        }
        if (saved.activePreviewNotebookId) {
          state.activePreviewNotebookId = Number(saved.activePreviewNotebookId);
        }
        if (saved.teacherName) els.teacherName.value = saved.teacherName;
        if (saved.seriesName) els.seriesName.value = saved.seriesName;
        if (saved.phone) els.phoneInput.value = saved.phone;
        if (saved.watermarkEdited) state.watermarkEdited = true;
        if (saved.watermarkText) {
          els.watermarkText.value = saved.watermarkText;
        } else {
          syncWatermarkDefault(true);
        }
        if (saved.watermarkOpacity) els.opacitySelect.value = saved.watermarkOpacity;
      }

      loadFreePreviewForNotebook(state.activePreviewNotebookId || state.notebooks[0]?.id || 1);
      renderCatalog();
      syncHeroAndSummary();
      setupScrollStepHighlight();

      if (saved && saved.orderCode) {
        await checkOrderStatus(saved.orderCode);
      }
    } catch {
      els.customizerStatus.className = 'status-banner is-error';
      els.customizerStatus.textContent = 'تعذر الاتصال بالخادم المحلي.';
    }
  }

  // Event bindings
  els.topAddBundleBtn.addEventListener('click', () => selectAllBundle(false));

  els.goToCustomizeBtn.addEventListener('click', () => {
    document.getElementById('customizer').scrollIntoView({ behavior: 'smooth' });
  });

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
      saveSession();
    });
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

  els.zoomStageBtn.addEventListener('click', () => {
    const current = state.viewerPages[state.viewerIndex];
    if (!current) return;
    els.lightboxImg.src = apiUrl(current.url);
    els.lightboxCaption.textContent = `${current.label} (صفحة ${current.page_num || state.viewerIndex + 1})`;
    els.lightboxModal.classList.remove('hidden-block');
  });

  els.closeLightboxBtn.addEventListener('click', () => {
    els.lightboxModal.classList.add('hidden-block');
  });

  els.lightboxModal.addEventListener('click', (e) => {
    if (e.target === els.lightboxModal) {
      els.lightboxModal.classList.add('hidden-block');
    }
  });

  els.receiptInput.addEventListener('change', () => {
    const file = els.receiptInput.files[0];
    if (!file) {
      els.receiptPreviewBox.classList.add('hidden-block');
      return;
    }
    const reader = new FileReader();
    reader.onload = (ev) => {
      els.receiptPreviewImg.src = ev.target.result;
      els.receiptPreviewBox.classList.remove('hidden-block');
    };
    reader.readAsDataURL(file);
  });

  els.resetSessionBtn.addEventListener('click', () => {
    stopPolling();
    clearSavedSession();
    state.currentOrder = null;
    state.watermarkEdited = false;
    state.selectedIds = new Set([1]);
    els.teacherName.value = '';
    els.seriesName.value = '';
    els.phoneInput.value = '';
    els.watermarkText.value = '';
    els.heroQuickTeacher.value = '';
    els.sumOrderCode.textContent = 'اضغط «تأكيد الطلب» بالأعلى';
    els.uploadReceiptBtn.disabled = true;
    els.refreshOrderBtn.classList.add('hidden-block');
    els.aiResultBox.classList.add('hidden-block');
    els.downloadArea.classList.add('hidden-block');
    els.receiptPreviewBox.classList.add('hidden-block');
    els.receiptInput.value = '';
    els.checkoutStatus.className = 'status-banner';
    els.checkoutStatus.textContent = 'تم بدء جلسة جديدة. اختر المذكرات ثم اضغط «تأكيد الطلب».';
    renderCatalog();
    syncHeroAndSummary();
  });

  els.customizerForm.addEventListener('submit', runPreview);
  els.proceedOrderBtn.addEventListener('click', createOrderAndScroll);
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
