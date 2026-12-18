# دليل رفع وتشغيل موقع «سلسلة المودة» على GitHub و Cloudflare

> **تنبيه أمان مهم:** ملف `app/.env` مستبعد تلقائياً في `.gitignore` حتى لا تنكشف بيانات بوت تيليجرام أو مفاتيح الذكاء الاصطناعي على GitHub. عند النشر على السحابة، أضف المتغيرات في إعدادات الاستضافة (Environment Variables).

---

## الخطوة 1: الرفع على GitHub

1. أنشئ مستودعاً جديداً (**New Repository** — يفضل أن يكون **Private** لأن ملفات المذكرات الأصلية `1.pdf` و `2.pdf` و `3.pdf` داخله) على حسابك في GitHub.
2. افتح PowerShell داخل مجلد `E:\سلسة المودة` ونفّذ الأوامر التالية (استبدل `YOUR_USERNAME` و `REPO_NAME`):

```powershell
git add .
git commit -m "Initial commit: Al-Mawadda Notebooks platform"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
git push -u origin main
```

---

## الخطوة 2: النشر والربط مع Cloudflare

لأن الموقع يعالج ملفات PDF ويولّد صوراً عبر `Python + FastAPI + PyMuPDF`، لديك طريقتان ممتازتان لاستخدام **Cloudflare**:

### الخيار الأول (مجاني بالكامل وسريع): Cloudflare Tunnel من جهازك مباشرة
إذا كان جهازك مفتوحاً أثناء ساعات العمل أو تستخدم VPS ويندوز/لينكس:
1. حمّل أداة `cloudflared` من Cloudflare Zero Trust.
2. شغّل الموقع محلياً عبر `app\run.bat` (على المنفذ `8000`).
3. اربط النفق بدومينك على Cloudflare:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8000
   ```
   (أو أنشئ Named Tunnel دائماً من لوحة **Cloudflare Zero Trust -> Networks -> Tunnels** واربطه بدومينك مثل `almawadda.yourdomain.com`).

### الخيار الثاني (شغال 24 ساعة في السحابة + حماية Cloudflare)
1. اربط مستودع GitHub بمنصة تدعم **Docker** (مثل **Render** أو **Railway** أو **Fly.io** — ملف `Dockerfile` و `render.yaml` جاهزان في المشروع).
2. أضف متغيرات البيئة في لوحة الاستضافة (نفس قيم `app/.env`، مع تغيير `ADMIN_PIN` لرمز قوي غير `1234` وإضافة `GEMINI_API_KEY`).
3. من لوحة تحكم **Cloudflare DNS** لدومينك:
   * أضف سجل **CNAME** يشير لرابط الاستضافة مع تفعيل **السحابة البرتقالية (Proxied)** لتحصل على شهادة SSL وحماية Cloudflare وسرعة التصفح.
   * أو إذا أردت رفع مجلد `app/static` كـ **Cloudflare Pages** منفصل، فعّل ملف `app/static/_redirects` بوضع رابط الـ Backend مكان `BACKEND_URL`.

---

## بعد النشر: تذكر تغيير رمز الإدارة
* قبل فتح الموقع للجمهور على الإنترنت، غيّر `ADMIN_PIN=1234` في إعدادات البيئة إلى رمز سري خاص بك وحدك (تصل للوحة الإدارة عبر `/admin`).
