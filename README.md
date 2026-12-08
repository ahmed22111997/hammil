# حمّل / Hammil — موقع تحميل الفيديوهات والأغاني (16 لغة)

## اللغات
العربية · English · Español · Português · Français · Deutsch · Русский · Türkçe · Bahasa Indonesia · हिन्दी · 日本語 · 한국어 · 中文 · Italiano · Tiếng Việt · فارسی

كل زائر يتحول تلقائياً للغة جهازه، ويقدر يغيرها من القائمة أعلى الصفحة.

## صفحات السيو (112 صفحة = 16 لغة × 7 صفحات)
لكل لغة:
- `/{lang}/` الرئيسية
- `/{lang}/youtube-downloader/`
- `/{lang}/youtube-to-mp3/` (تفتح على وضع الصوت مباشرة)
- `/{lang}/tiktok-downloader/`
- `/{lang}/instagram-downloader/`
- `/{lang}/facebook-downloader/`
- `/{lang}/twitter-video-downloader/`

كل صفحة لها: عنوان ووصف بكلمات البحث المشهورة بلغتها، hreflang لكل اللغات، canonical،
Open Graph، وبيانات منظمة (WebApplication + HowTo + FAQPage) تظهر في نتائج جوجل،
بالإضافة إلى sitemap.xml و robots.txt.

## إضافة لغة أو تعديل النصوص
كل النصوص في `i18n.py`. عدّل أو أضف لغة ثم شغّل `python build.py`.
لإضافة صفحة لمنصة جديدة (مثلاً Pinterest) أضف سطر في `PAGES`.

## التشغيل
```
pip install -r requirements.txt   # ويلزم ffmpeg
SITE_URL=http://localhost:8000 python build.py
uvicorn app:app --port 8000
```

## النشر (Render / Railway / Koyeb — Docker)
1. ارفع المجلد على GitHub واربطه بالاستضافة واختر Docker.
2. **مهم:** أضف متغير البيئة `SITE_URL` = رابط موقعك الحقيقي (مثلاً https://hammil.com)
   عشان روابط السيو و sitemap تكون صحيحة.
3. سجّل الموقع في Google Search Console و Bing Webmaster Tools وارفع `/sitemap.xml`.

## إعدادات أخرى
- MAX_FILESIZE_MB (افتراضي 500) · WORKERS (افتراضي 3) · JOB_TTL_MIN (افتراضي 30)
- حدّث yt-dlp باستمرار: `pip install -U yt-dlp`
