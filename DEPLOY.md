# دليل نشر «سلسلة المودة» على Render Free + Cloudflare Workers + الدومين `almawada.online`

> **ملحوظة مهمة:** ملف `app/.env` مستبعد من GitHub تلقائياً عبر `.gitignore` لحماية توكن تيليجرام.

---

## الخطوة 1: رفع التحديثات إلى GitHub

افتح PowerShell داخل مجلد `E:\سلسة المودة` ونفّذ:

```powershell
git config --global --add safe.directory 'E:/سلسة المودة'
git add .
git commit -m "Configure Cloudflare Worker and almawada.online domain"
git push
```

*(إذا لم تكن قد ربطت المستودع بـ GitHub بعد، أنشئ مستودعاً **Private** ثم نفّذ `git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git` قبل `git push -u origin main`).*

---

## الخطوة 2: التأكد من متغيرات البيئة على Render (`https://al-mawada.onrender.com`)

في لوحة [Render Dashboard](https://dashboard.render.com) ← خدمتك `al-mawada` ← **Environment**:
تأكد من وجود هذه المتغيرات:
* `TELEGRAM_BOT_TOKEN` = *(انسخ القيمة الموجودة في `app/.env`)*
* `TELEGRAM_ADMIN_CHAT_ID` = `1142032130`
* `ADMIN_PIN` = اختر رمزاً سرياً قوياً بدلاً من `1234`
* `GEMINI_API_KEY` = مفتاح Gemini (اختياري؛ وبتركه فارغاً يعمل الفحص التجريبي)
* `DEMO_MODE` = `false` (مع Gemini) أو `true`

---

## الخطوة 3: نشر Cloudflare Worker وربطه بنطاق `almawada.online`

ملفا [worker.js](file:///e:/سلسة%20المودة/worker.js) و[wrangler.jsonc](file:///e:/سلسة%20المودة/wrangler.jsonc) جاهزان في جذر المشروع لتقديم الواجهة بسرعة Cloudflare وتمرير `/api/*` و`/media/*` إلى `https://al-mawada.onrender.com`.

### الطريقة أ (من لوحة Cloudflare مباشرة — بدون أوامر):
1. افتح **Cloudflare Dashboard** ← **Workers & Pages** ← **Create** ← اختر **Continue with GitHub** (أو **Import a repository**).
2. اختر مستودعك، وتأكد من الإعدادات:
   * **Deploy command:** `npx wrangler deploy`
   * **Build command:** *(اتركه فارغاً)*
3. اضغط **Save and Deploy**.
4. بعد النشر، افتح العامل **`al-mawada`** ← **Settings** ← **Domains & Routes** ← **+ Add** ← **Custom domain**:
   * أضف `almawada.online`
   * وأضف `www.almawada.online`
   *(ستنشئ Cloudflare سجلات DNS وشهادة SSL تلقائياً لأن الدومين موجود على حسابك).*

### الطريقة ب (من جهازك بسطر واحد):
```powershell
npx wrangler login
npx wrangler deploy
```

---

## الخطوة 4: منع سكون Render Free
خطة Render المجانية تنام بعد 15 دقيقة بدون زيارات؛ لمنع ذلك مجاناً:
* أنشئ مراقباً مجانياً على [UptimeRobot](https://uptimerobot.com) يفحص كل **10 دقائق** الرابط:
  `https://al-mawada.onrender.com/api/config`
  أو `https://almawada.online/api/config`.

---

## الوصول للوحة الإدارة بعد النشر
* افتح: `https://almawada.online/admin` (أو `/admin.html`) وأدخل `ADMIN_PIN`.
