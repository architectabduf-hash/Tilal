# 04 — استعلامات البحث الجاهزة (Boolean / X-Ray)

انسخ والصق مباشرة. مصممة لتجاوز مشكلة «مطابقة المسمّى الوظيفي» عبر البحث في **المشاريع والمراحل والجهات** لا في الألقاب.

---

## أ. LinkedIn Recruiter / Sales Navigator

**فلاتر ثابتة في كل بحث:** Location = `United Arab Emirates` (أو Dubai) · Industry = `Architecture & Planning` · Years of experience = `10+`

### A1 — النواة
```
("Senior Architect" OR "Lead Architect" OR "Associate Architect" OR "Project Architect" OR "Design Architect" OR "Design Manager")
AND ("residential tower" OR "high-rise" OR "highrise" OR "high rise")
AND ("concept design" OR "schematic design" OR "design development")
```

### A2 — إشارات الجهات الرقابية (الأقوى تمييزاً)
```
("Dubai Municipality" OR "DDA" OR "Trakhees" OR "Dubai Civil Defence" OR "DCD" OR "Dubai Building Code" OR "authority submission" OR "NOC")
AND ("residential tower" OR "high-rise")
AND (architect)
```

### A3 — Podium & Tower (المهارة الفاصلة)
```
("podium" AND "tower") AND ("residential" OR "mixed-use") AND (architect) AND ("Dubai" OR "UAE")
```

### A4 — الوعي بالكفاءة والجدوى
```
("GFA" OR "BUA" OR "gross floor area" OR "built-up area" OR "efficiency ratio" OR "saleable area" OR "plot ratio" OR "FAR")
AND ("residential tower" OR "high-rise") AND architect
```

### A5 — مزيج الحس التصميمي
```
(massing OR "facade design" OR "façade" OR "concept development" OR "design options")
AND ("residential tower" OR "mixed-use tower") AND (Dubai OR UAE)
```

### A6 — الرسم اليدوي
```
(sketching OR "hand sketching" OR "freehand" OR "concept sketch" OR "hand drawing" OR "design sketching")
AND architect AND (Dubai OR UAE)
```

### A7 — استهداف بأسماء شركات Tier 2 (كرّرها لكل شركة)
```
(current OR past company: "Dewan Architects" OR "U+A" OR "National Engineering Bureau"
OR "Arif & Bintoak" OR "Archgroup" OR "LWK" OR "AE7" OR "NORR" OR "Erga" OR "BSBG")
AND ("Senior Architect" OR "Lead Architect" OR "Associate")
```

### A8 — Alumni Tracing (الملف الأمثل: Tier 1 ثم Tier 2)
```
Past company: ("Atkins" OR "Aedas" OR "Woods Bagot" OR "Gensler" OR "Benoy" OR "RMJM")
AND Current company: (أي شركة Tier 2)
AND Location: UAE
```

### A9 — الاستبعاد (أضفها كـ NOT عند كثرة الضوضاء)
```
NOT ("BIM Coordinator" OR "BIM Manager" OR "Draftsman" OR "Drafter" OR "Draughtsman"
OR "Site Engineer" OR "Resident Engineer" OR "Site Supervision" OR "Interior Designer"
OR "Fit-out" OR "Quantity Surveyor")
```

---

## ب. Google X-Ray (بديل مجاني لـ Recruiter)

### B1 — أساسي
```
site:ae.linkedin.com/in OR site:linkedin.com/in "Dubai" ("Senior Architect" OR "Lead Architect") ("residential tower" OR "high-rise") -"BIM Coordinator" -drafter -"site engineer"
```

### B2 — بالجهات
```
site:linkedin.com/in "Dubai" architect ("Dubai Municipality" OR "Trakhees" OR "DDA") ("authority submission" OR "building permit") ("tower" OR "high-rise")
```

### B3 — بالشركة
```
site:linkedin.com/in "Dubai" ("Senior Architect" OR "Associate Architect") "Dewan Architects"
```
*(بدّل اسم الشركة بكل اسم في ملف 03)*

### B4 — الرسم اليدوي
```
site:linkedin.com/in Dubai architect ("hand sketching" OR "freehand sketching" OR "concept sketching")
```

---

## ج. Portfolios (لبند الرسم اليدوي والحس التصميمي — 25 نقطة مجتمعة)

### Behance
```
site:behance.net Dubai architect "residential tower"
site:behance.net UAE "concept sketch" architecture tower
site:behance.net "Dubai" architecture portfolio "massing" OR "facade study"
```
كذلك بحث Behance الداخلي: `Dubai residential tower` · `UAE architecture portfolio` · `Dubai facade study`
فلتر Behance: **Location = United Arab Emirates** + **Field = Architecture**.

### Instagram
```
site:instagram.com Dubai architect sketch tower
```
هاشتاغات: `#dubaiarchitect` `#uaearchitect` `#architecturesketch` `#dubaisketchers` `#architecturaldrawing` `#conceptsketch`

### مواقع شخصية
```
"architect" "Dubai" "portfolio" ("residential tower" OR "high rise") -jobs -vacancy -hiring filetype:pdf
```

---

## د. البحث عبر المشاريع (الأدق — عكس الاتجاه)

المنهج: خذ برجاً سكنياً حقيقياً في دبي → اعرف الاستشاري → اعرف من عمل عليه.

```
"<اسم البرج>" Dubai "architect" OR "consultant" OR "design consultant"
site:linkedin.com/in "<اسم البرج>" architect
"<اسم البرج>" ("lead architect" OR "design architect" OR "project architect")
```

مناطق تُنتج أبراجاً سكنية بكثافة، استخدمها كمولّد لأسماء المشاريع:
`Business Bay` · `Dubai Marina` · `JLT` · `JVC` · `Downtown Dubai` · `Dubai Creek Harbour` · `Sobha Hartland` · `Dubai Hills` · `Al Furjan` · `Dubai Maritime City` · `Bluewaters` · `Za'abeel` · `MBR City`

---

## هـ. مصادر مهنية إضافية

| المصدر | الاستخدام |
|---|---|
| Middle East Architect / Design Middle East | مقالات ومقابلات وقوائم الجوائز — أسماء أفراد |
| Architecture Leaders Awards (فئات Young Architect / Rising Star) | تصيب شريحة 8–15 سنة بدقة |
| Construction Week / MEED / Zawya Projects | إعلانات ترسية الاستشاري لكل برج |
| Archello / world-architects / e-architect | صفحات الشركات وفرقها |
| Dubai Design Week / d3 / Cityscape | قوائم المتحدثين والعارضين |
| RIBA Middle East / AIA ME / سجل مجلس الإمارات للمهندسين | التسجيل المهني والتحقق |
| صفحات `/team` `/people` `/about` في مواقع Tier 2 | كثير منها يسرد أسماء الـ Associates |
