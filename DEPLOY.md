# دليل النشر المجاني الكامل: GitHub + Render Free + Cloudflare Pages

> **ملحوظة مهمة:** ملف `app/.env` مستبعد تلقائياً من GitHub عبر `.gitignore` لحماية توكن تيليجرام ومفتاح الذكاء الاصطناعي. ستُدخل هذه المتغيرات مباشرة في إعدادات Render.

---

## الخطوة 1: رفع المشروع على GitHub (مستودع خاص Private)

1. ادخل على [GitHub](https://github.com) وأنشئ مستودعاً جديداً (**New Repository**) واختر **Private** (لحماية ملفات المذكرات الأصلية `1.pdf`, `2.pdf`, `3.pdf`).
2. افتح PowerShell داخل مجلد `E:\سلسة المودة` ونفّذ (مع تغيير اسم المستخدم والمستودع):

```powershell
git config --global --add safe.directory 'E:/سلسة المودة'
git add .
git commit -m "Al-Mawadda Notebooks platform ready for Render and Cloudflare Pages"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

---

## الخطوة 2: تشغيل الخادم مجاناً على Render Free

1. افتح [Render Dashboard](https://dashboard.render.com) وسجّل الدخول بحساب GitHub.
2. اضغط **New +** ← **Web Service** (أو **Blueprint** ليقرأ ملف `render.yaml` تلقائياً).
3. اختر مستودعك على GitHub، وتأكد من الإعدادات:
   * **Runtime:** `Docker`
   * **Instance Type:** `Free`
4. من تبويب **Environment Variables** أضف هذه القيم:
   * `TELEGRAM_BOT_TOKEN` = `التوكن الخاص ببوتك`
   * `TELEGRAM_ADMIN_CHAT_ID` = `1142032130`
   * `ADMIN_PIN` = `اختر رمز إدارة سرياً قوياً بدلاً من 1234`
   * `GEMINI_API_KEY` = `مفتاح Gemini لفحص الإيصالات (اختياري، وبتركه فارغاً يعمل الفحص التجريبي)`
   * `DEMO_MODE` = `false` (إذا أضفت `GEMINI_API_KEY`) أو `true`
5. اضغط **Deploy**. بعد انتهاء البناء سيعطيك Render رابطاً مثل:
   `https://almawadda-notebooks.onrender.com`
6. اختبر الرابط بفتح `https://almawadda-notebooks.onrender.com/api/config` في المتصفح.

---

## الخطوة 3: ربط الواجهة على Cloudflare Pages

1. افتح ملف [config.js](file:///e:/سلسة%20المودة/app/static/config.js) وضع فيه رابط Render الذي حصلت عليه:
   ```js
   window.API_BASE = "https://almawadda-notebooks.onrender.com";
   ```
   ثم ارفع التعديل على GitHub:
   ```powershell
   git add app/static/config.js
   git commit -m "Point Cloudflare Pages frontend to Render backend"
   git push
   ```
2. افتح لوحة **Cloudflare Dashboard** ← **Workers & Pages** ← **Create** ← **Pages** ← **Connect to Git**.
3. اختر نفس مستودع GitHub ثم ضع الإعدادات التالية فقط:
   * **Framework preset:** `None`
   * **Build command:** *(اتركه فارغاً)*
   * **Build output directory:** `app/static`
4. اضغط **Save and Deploy**. سيصبح موقعك منشوراً على رابط `*.pages.dev` (ويمكنك ربط دومينك الخاص به مجاناً من تبويب **Custom domains**).

---

## ملاحظات مهمة لخطة Render المجانية (Render Free)
1. **منع سكون السيرفر (Sleep):** خطة Render Free تدخل في وضع السكون بعد 15 دقيقة بدون زيارات (مما يؤخر أول طلب ~40 ثانية، وقد يوقف استقبال أزرار تيليجرام أثناء النوم).
   * **الحل المجاني:** أنشئ حساباً مجانياً على [UptimeRobot](https://uptimerobot.com) وأضف مراقباً (HTTP Monitor) يزور رابط `https://almawadda-notebooks.onrender.com/api/config` كل **10 دقائق** — وبذلك يظل السيرفر مستيقظاً وتصلك أزرار تيليجرام فوراً.
2. **القرص المؤقت (Ephemeral Disk):** على Render Free، عند إعادة تشغيل السيرفر تُمسح الملفات المولّدة مؤقتاً، بينما تبقى ملفات المذكرات الأصلية (`1.pdf`, `2.pdf`, `3.pdf`) سليمة لأنها داخل صورة Docker.
3. **لوحة الإدارة:** بعد النشر، ادخل على `https://رابط-موقعك.pages.dev/admin.html` (أو `/admin` على Render) برمز `ADMIN_PIN` الذي اخترته.
