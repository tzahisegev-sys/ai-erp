# פרומפט לדף נחיתה – ציוד מגן לכל · AI-ERP

את הטקסט מתחת לקו מדביקים כמו שהוא בכלי הבנייה: Lovable, ‏Base44 או Claude. הכתובות כבר בפנים:
- טופס הלידים שולח ל-WF14, ה-webhook הציבורי שמקבל רק לידים. **לא WF13**: ‏WF13 מוגן במפתח, ואת המפתח אסור לשים בדף ציבורי.
- הכפתורים "כניסה למערכת" ו"לצפייה בהדגמה" מובילים לאפליקציה ב-GitHub Pages.

---

Build a single-page marketing landing page (one `index.html`, no backend, no framework required) for **"ציוד מגן לכל"** – an AI-powered ERP that runs a small Israeli B2B store for protective and safety equipment. The page explains the platform and collects leads.

## Language, layout, tone
- Hebrew UI, `dir="rtl"`, `lang="he"`. Currency ₪, dates dd/mm/yyyy.
- Font: **Rubik** (Google Fonts, weights 400/500/600/700).
- Tone: confident, concrete, no hype words. Short sentences. Numbers over adjectives.
- Fully responsive (mobile first). Respect `prefers-reduced-motion`.
- Accessible: semantic sections, visible focus rings, labels on every input, contrast AA.

## Visual style
- **Hero on a dark navy background** `#181b34`, with 3–4 large, soft, blurred colour glows behind the content (indigo `#6161ff`, violet `#8b5cf6`, a touch of rose `#f43f5e` and amber `#f6a43b`, `filter: blur(80px)`, low opacity).
- One key word in the headline gets a **multi-colour gradient text** (indigo → violet → amber).
- Primary accent `#6161ff`. Primary buttons: solid accent, radius 10px, soft accent glow shadow. Secondary buttons: dark-glass outline (white 10% border, white 5% fill).
- Below the hero: **white / very light lavender sections** (`#f5f6fb`). Each section starts with a small rounded "eyebrow" pill (accent text on `#ececff`), then a bold heading (28–36px, weight 700) and a muted one-line subtitle.
- Cards: white, radius 14px, no border, soft shadow `0 1px 3px rgba(24,27,52,.06)`. Each card has a 40px rounded icon tile in a pastel tint (green `#e3f7eb`, orange `#fff1de`, blue `#e6efff`, purple `#efe9ff`).
- Status pills (filled, rounded): New = blue, Sent = orange, Replied = purple, Paid = green, Invalid = red.
- Subtle fade-up on scroll. Nothing flashy.

## Sticky header
Logo (`logo.png` – a line-art helmet with safety goggles, black on white, shown in a white rounded tile) + "ציוד מגן לכל" + small "AI ERP".
Links: סוכנים · אוטומציות · מסמכי מס · ארכיטקטורה · צור קשר. Button: "כניסה למערכת" → `https://tzahisegev-sys.github.io/ai-erp/dashboard/Dashboard.html`.
Transparent over the hero, turns solid `#181b34` after scrolling.

## Sections (in this order)

### 1. Hero
- Eyebrow pill: "פלטפורמת ERP עם סוכני בינה מלאכותית"
- Headline: "העסק שלך עובד, **גם כשאתה בשטח**" (the bold part gets the gradient)
- Subtitle: "מערכת ניהול לחנות ציוד מגן ובטיחות: ארבעה סוכני AI, אחד-עשר תהליכים אוטומטיים ב-n8n, חשבוניות מס ב-PDF ומע״מ ישראלי – בממשק אחד בעברית."
- Buttons: "השאירו פרטים" (scrolls to the lead form) · "לצפייה בהדגמה" → `https://tzahisegev-sys.github.io/ai-erp/dashboard/Dashboard.html?demo=1`
- Stats row (4 items, big number + small label): **4** סוכני AI · **11** תהליכים ב-n8n · **3** סוגי מסמכי מס · **18%** מע״מ מחושב אוטומטית
- On the left (RTL end side): a **floating mock of the dashboard** drawn in HTML/CSS (not an image): a white card with a dark mini-sidebar strip, a KPI "הכנסות החודש ₪20,121 ▲70%", a small area line chart, and a short leads list with coloured status pills. Two small floating cards overlap its corners: "INR-1001 הופקה · PDF נשמר בדרייב" and "סוכן שירות: המחיר של מסכת חצי פנים הוא ₪110". Gentle float animation.

### 2. הסוכנים – "ארבעה עובדים דיגיטליים, לכל אחד תפקיד ברור"
4 cards. Each one has an icon, a name, a channel line, one sentence and a tiny chat bubble example:
1. **סוכן שירות לקוחות** – טלגרם · RAG. עונה ללקוחות על מדיניות, מוצרים, מחירים ומלאי – רק ממה שכתוב בקטלוג ובמדיניות, וזוכר את השיחה. בועה: "יש לכם נעלי בטיחות S3?"
2. **סוכן המנהל** – טלגרם, לבעלים בלבד. מסכם הכנסות, חשבוניות פתוחות ומה עוד לא שולם. בועה: "מה ההכנסות החודש?"
3. **סוכן מכירות** – Gmail. שולח מייל ראשון מותאם לכל ליד חדש, ומזהה כשהליד עונה. בועה: "הליד השיב – הסטטוס עודכן"
4. **העוזר באפליקציה** – צ'אט בתוך מערכת הניהול, על אותו ידע של המדיניות והמוצרים.

### 3. אוטומציות – "אחד-עשר תהליכים שמריצים את העסק"
A grid of compact cards (code badge + name + trigger chip):
- WF1 אימות מסמכי מס ומע״מ – מסמך חדש
- WF2 קליטת לידים וזיהוי כפילויות – ליד חדש
- WF3 מייל ראשון לליד – כל 3 שעות
- WF4 בדיקת תשובות במייל – כל 30 דקות
- WF5 סוכן שירות לקוחות – הודעת טלגרם
- WF6 מדיניות למאגר הידע – ידני
- WF7 קטלוג מוצרים למאגר הידע – ידני
- WF8 הפקת מסמך PDF והעלאה לדרייב – כל דקה
- WF9 סוכן המנהל – הודעת טלגרם
- WF13 ה-API של האפליקציה – Webhook מאובטח
- WF14 טופס הלידים מדף הנחיתה – Webhook ציבורי

### 4. מסמכי מס – "מהזמנה לחשבונית PDF, בלי שאף אחד נוגע"
A horizontal step flow (vertical on mobile) with arrows between 5 steps:
הזמנה עם כמה מוצרים → חשבונית מס / חשבונית מס-קבלה → WF1 מחשב מע״מ 18% → WF8 נותן מספר רץ ומפיק PDF בעברית → הקובץ בדרייב והקישור במערכת.
Below it, 3 small cards for the document types, each with its own running number: חשבונית מס (INV), חשבונית מס/קבלה (INR), קבלה (RCP). Note: "קבלה מסמנת אוטומטית את החשבונית המקורית כשולמה."

### 5. מערכת הניהול – "כל העסק במסך אחד"
A wide screenshot-style mock (HTML/CSS) of the admin app, with 6 feature bullets around it: דשבורד עם הכנסות ומשפך לידים · לקוחות, לידים, הזמנות, מוצרים ומשימות · הפיכת ליד ללקוח בלחיצה · הזמנה עם כמה מוצרים · הפקת חשבונית מתוך הזמנה · עוזר AI צף בכל מסך.

### 6. ארכיטקטורה – "n8n במרכז, והכל מתחבר אליו"
A simple hub diagram: n8n in the middle (on AWS, Docker), connected to: Airtable (6 טבלאות), OpenAI, Qdrant (מאגר ידע), Supabase (זיכרון שיחה), Telegram (2 בוטים), Gmail, Google Drive, Gotenberg (PDF) and the admin app.
A security callout card: "האפליקציה לא מחזיקה אף מפתח. כל קריאה וכתיבה עוברת דרך n8n, וה-webhook מוגן במפתח גישה."

### 7. טופס לידים – id="contact" – "רוצים מערכת כזו לעסק שלכם?"
Two columns: on the right a short pitch with 3 checkmarks (הדגמה חיה של 20 דקות · התאמה לעסק שלכם · בלי התחייבות); on the left the form card.
Fields (all with visible labels):
- שם מלא *  → `name`
- אימייל *  → `email` (type=email, validated)
- חברה      → `company`
- טלפון     → `phone` (type=tel, Israeli format hint 05X-XXXXXXX)
- מה תרצו לשפר בעסק? → `message` (textarea, optional)
- consent checkbox * : "אני מאשר/ת שיחזרו אליי בנוגע לפנייה"
- hidden honeypot field `website` (visually hidden, `tabindex="-1"`, `autocomplete="off"`; always send it in the body – the server drops leads where it is filled)

Submit button "שליחה" → `fetch(https://n8n.16-16-176-66.sslip.io/webhook/lead, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, email, company, phone, message, source: 'landing' }) })`.
- Client-side validation in Hebrew under each field.
- Disable the button and show a spinner while sending.
- The endpoint answers `{ "ok": true }` (HTTP 200), `{ "ok": false, "error": "..." }` with HTTP 400 for missing name / invalid email, or HTTP 500 if saving failed. Show the server's `error` text under the form for 400.
- On success replace the form with: "תודה! קיבלנו את הפרטים ונחזור אליך בהקדם." On failure: "משהו השתבש. אפשר לנסות שוב או לכתוב ל-tzahisegev@gmail.com".
- Do **not** add any API key, token or Airtable call to the page.

### 8. CTA band + footer
A dark band (same glow style as the hero): "רוצים לראות את זה עובד?" + buttons "לצפייה בהדגמה" and "השאירו פרטים".
Footer: logo, "ציוד מגן לכל · AI ERP · 2026", links to the app (https://tzahisegev-sys.github.io/ai-erp/dashboard/Dashboard.html) and to GitHub (`https://github.com/tzahisegev-sys/ai-erp`).

## Do not
- No stock photos and no external images except `logo.png`.
- No lorem ipsum. Use only the copy above.
- No prices, discounts or claims that aren't listed here.
- No cookie banner, no analytics, no third-party scripts except Google Fonts.
