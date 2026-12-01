# ציוד מגן לכל · AI-ERP

מערכת ERP קטנה לחנות ציוד מגן ובטיחות (B2B), שבנויה על n8n, סוכני AI, ‏RAG ו-Airtable.
סוכנים ותהליכים אוטומטיים עונים ללקוחות, שולחים מיילים ללידים, מפיקים חשבוניות ומנתחים את העסק. מעל הכל יושבת אפליקציית ניהול.

## הארכיטקטורה

| רכיב | מה הוא עושה |
|---|---|
| **n8n** (self-hosted, AWS EC2, Docker + Caddy) | מריץ את כל התהליכים ומחזיק את כל ה-credentials |
| **Airtable** | מקור הנתונים: Customers, Leads, Orders, Invoices, Products, Tasks |
| **OpenAI** (gpt-5-mini, text-embedding-3-small) | המודלים של הסוכנים וה-embeddings |
| **Qdrant Cloud** | מאגר וקטורי ל-RAG: אוספים `policy` ו-`products` |
| **Supabase Postgres** | זיכרון השיחה של הסוכנים |
| **Telegram** | בוט לקוחות ובוט מנהל |
| **Gmail / Google Drive** | מיילים ללידים, ומסמכי חשבונית |
| **Gotenberg** (קונטיינר בשרת) | המרת תבנית החשבונית מ-HTML ל-PDF, ברשת הפנימית בלבד |
| **האפליקציה** (`dashboard/Dashboard.html`) | ממשק הניהול: כל קריאה וכתיבה עוברות דרך webhook של n8n (WF13) |

## התהליכים (`workflows/`)

| # | שם | טריגר |
|---|---|---|
| WF1 | אימות מסמך מס, חישוב מע"מ 18% (בקבלה בלי מע"מ), כניסה לתור | מסמך חדש בטבלת Invoices |
| WF2 | קליטת לידים וסינון כפילויות לפי אימייל | ליד חדש ב-Airtable |
| WF3 | סוכן מכירות: מייל ראשון לליד חדש | כל 3 שעות |
| WF4 | סוכן מכירות: זיהוי תשובות במייל | Gmail, כל 30 דקות |
| WF5 | סוכן שירות לקוחות עם RAG וזיכרון | Telegram (לקוחות) |
| WF6 | טעינת מסמך המדיניות ל-Qdrant | ידני |
| WF7 | טעינת קטלוג המוצרים ל-Qdrant | ידני |
| WF8 | מסמכי מס PDF (חשבונית מס INV, חשבונית מס/קבלה INR, קבלה RCP – מספור רץ נפרד לכל סוג, כמה שורות פריטים), המרה ב-Gotenberg, העלאה ל-Drive; קבלה מסמנת את החשבונית המקורית כשולמה | כל דקה (מסמכים בתור) |
| WF9 | סוכן המנהל: ניתוח הכנסות | Telegram (מנהל בלבד) |
| WF13 | ה-API של האפליקציה: chat / list / create / update | Webhook ‏POST `/webhook/erp` |
| WF14 | טופס לידים ציבורי מדף הנחיתה: ניקוי ובדיקה, honeypot נגד בוטים, ליד חדש ב-Airtable והתראה בטלגרם | Webhook ‏POST `/webhook/lead` |

את קובצי ה-JSON מייצר `build_workflows.py`. תבנית החשבונית ופרטי החברה נמצאים ב-`invoice_template.py`, ותצוגה מקדימה שלה נכתבת ל-`dashboard/invoice-design.html`. מזהי ה-credentials שבו שייכים לשרת שלי: בהתקנה אחרת מחליפים אותם בראש הקובץ ומריצים:

```
python workflows/build_workflows.py
docker compose exec n8n n8n import:workflow --separate --input=/tmp/wf
```

## האפליקציה

קובץ HTML אחד, בלי build ובלי backend. בו:

- דשבורד: הכנסות החודש, חשבוניות פתוחות, לידים לפי סטטוס ומשימות.
- 6 מסכי טבלה, עם חיפוש, סינון ומיון.
- טפסי יצירה ועריכה.
- צ'אט עם הסוכן.

הכניסה היא בסיסמה אחת: מפתח הגישה של WF13 (Header Auth), שנבדק מול השרת ונשמר ב-localStorage של הדפדפן בלבד, לא בקוד. כתובת ה-webhook מובנית באפליקציה, ואפשר להחליף אותה ב"הגדרות מתקדמות" במסך הכניסה. מפתח ה-Airtable לא נמצא באפליקציה בכלל. אפשר לראות את האפליקציה בלי חיבור לשרת עם `Dashboard.html?demo=1`.

הרצה מקומית:

```
python -m http.server 8765 --directory dashboard
```

ואז פותחים בדפדפן את `http://localhost:8765/Dashboard.html`.

## דף הנחיתה (`landing/`)

דף שיווקי אחד (`landing/index.html`), בלי build ובלי סקריפטים חיצוניים חוץ מ-Google Fonts. הוא מציג את הסוכנים, התהליכים, מסמכי המס והארכיטקטורה, ובסופו טופס לידים.

- באוויר: https://tzahisegev-sys.github.io/ai-erp/landing/
- הטופס שולח POST ל-WF14 (`/webhook/lead`), ה-webhook הציבורי שמקבל רק לידים. אין בדף אף מפתח.
- הכפתורים "כניסה למערכת" ו"לצפייה בהדגמה" מובילים לאפליקציה.
- הפרומפט שממנו נבנה הדף: `landing-page-prompt.md`.

הרצה מקומית:

```
python -m http.server 8766 --directory landing
```

## השרת (`oracle-n8n/`)

הסקריפט `setup.sh` מתקין על Ubuntu את Docker ואת n8n (עם Caddy ו-TLS אוטומטי), מייצר מפתח הצפנה חדש בשרת ומשתמש בכתובת sslip.io. קובץ ה-`.env` נשאר בשרת ולא נכנס ל-git.
