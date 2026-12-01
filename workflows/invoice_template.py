"""Tax-invoice template (Hebrew, RTL, A4) - the single source for:
  * WF8 node "בניית HTML" (Code node JS that fills the placeholders), and
  * dashboard/invoice-design.html (a preview with sample data).

Edit COMPANY or the HTML/CSS here, then run build_workflows.py and re-import WF8.
%%PLACEHOLDERS%% are filled per invoice; __ISSUER__ fields are fixed at build time.
"""
import base64, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))

COMPANY = {  # issuer details printed on every invoice
    "name": "ציוד מגן לכל",
    "tagline": "ציוד מגן ובטיחות בעבודה",
    "reg": "ח.פ. 123456789",
    "address": "הבנים 1, נס ציונה",
    "phone": "052-3238844",
    "email": "tzahisegev@gmail.com",
}

with open(os.path.join(HERE, "..", "dashboard", "logo.png"), "rb") as f:
    LOGO_URI = "data:image/png;base64," + base64.b64encode(f.read()).decode()

TEMPLATE = """<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><title>%%TITLE%% %%NUMBER%%</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
@page { size: A4; margin: 0; }
:root { --ink:#14161a; --ink-2:#4a4d55; --muted:#8a8d96; --line:#e3e5ea; --soft:#f4f7fb; --accent:#2a78d6; --accent-ink:#1c5cab; }
* { box-sizing: border-box; }
html, body { margin: 0; }
body { font-family: "Heebo", "Noto Sans Hebrew", Arial, sans-serif; color: var(--ink); font-size: 10.5pt; line-height: 1.5;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; background: #fff; position: relative; padding: 0 16mm; overflow: hidden; }
@media screen { body { background: #d9dce2; } .page { margin: 10mm auto; box-shadow: 0 2px 18px rgba(0,0,0,.12); } }
.topbar { height: 6mm; background: var(--accent); margin: 0 -16mm; }
.head { display: flex; justify-content: space-between; align-items: flex-start; padding: 10mm 0 7mm; border-bottom: 1px solid var(--line); }
.issuer { display: flex; gap: 4.5mm; align-items: flex-start; }
.logo { width: 19mm; height: 19mm; border: 1.5px solid var(--line); border-radius: 4mm; padding: 2mm; flex: none; background: #fff; }
.logo img { width: 100%; height: 100%; display: block; }
.issuer h1 { margin: 0; font-size: 18pt; font-weight: 800; letter-spacing: -.2pt; line-height: 1.2; }
.issuer .tag { color: var(--muted); font-size: 9pt; }
.issuer .details { margin-top: 2mm; color: var(--ink-2); font-size: 9.5pt; line-height: 1.65; }
.ltr { direction: ltr; unicode-bidi: isolate; }
.doc { text-align: left; }
.doc .type { font-size: 22pt; font-weight: 800; color: var(--accent-ink); line-height: 1.1; }
.doc .num { font-size: 12pt; font-weight: 700; margin-top: 1.5mm; }
.doc .copy { display: inline-block; margin-top: 2.5mm; border: 1px solid var(--accent); color: var(--accent-ink); border-radius: 99px; padding: 0 3.5mm; font-size: 8.5pt; font-weight: 700; }
.info { display: grid; grid-template-columns: 1.35fr 1fr; gap: 6mm; margin-top: 7mm; }
.box { background: var(--soft); border-radius: 3mm; padding: 4.5mm 5mm; }
.box .label { font-size: 8.5pt; color: var(--muted); font-weight: 500; margin-bottom: 1.5mm; }
.customer .name { font-size: 12.5pt; font-weight: 700; }
.customer .row { color: var(--ink-2); font-size: 9.5pt; }
.meta { display: grid; grid-template-columns: auto 1fr; gap: 1.6mm 5mm; margin: 0; font-size: 9.5pt; }
.meta dt { color: var(--muted); }
.meta dd { margin: 0; font-weight: 500; text-align: left; }
table.items { width: 100%; border-collapse: separate; border-spacing: 0; margin-top: 9mm; font-size: 10pt; }
.items th { background: var(--ink); color: #fff; font-weight: 500; font-size: 9pt; padding: 2.6mm 3mm; text-align: right; }
.items th.n { text-align: left; }
.items th:first-child { border-radius: 0 2mm 2mm 0; width: 9mm; }
.items th:last-child { border-radius: 2mm 0 0 2mm; }
.items td { padding: 3.6mm 3mm; border-bottom: 1px solid var(--line); vertical-align: top; }
.items .n { text-align: left; font-variant-numeric: tabular-nums; white-space: nowrap; }
.items .idx { color: var(--muted); }
.items .desc small { display: block; color: var(--muted); font-size: 8.5pt; }
.bottom { display: grid; grid-template-columns: 1fr 72mm; gap: 8mm; margin-top: 6mm; align-items: start; }
.notes { font-size: 9pt; color: var(--ink-2); }
.notes h3 { font-size: 9pt; margin: 0 0 1.5mm; color: var(--ink); }
.notes p { margin: 0 0 1.2mm; }
.totals { width: 100%; border-collapse: collapse; font-size: 10pt; }
.totals td { padding: 1.8mm 0; }
.totals td:last-child { text-align: left; font-variant-numeric: tabular-nums; }
.totals .sub td { color: var(--ink-2); }
.totals .grand td { border-top: 2px solid var(--ink); padding-top: 3mm; font-size: 13pt; font-weight: 800; }
.totals .grand td:last-child { color: var(--accent-ink); }
.pay { margin-top: 7mm; }
.pay h3 { font-size: 9.5pt; margin: 0 0 2mm; }
.pay table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 9.5pt; background: var(--soft); border-radius: 3mm; }
.pay th { text-align: right; font-weight: 500; color: var(--muted); font-size: 8.5pt; padding: 3mm 4mm 1mm; }
.pay td { padding: 1mm 4mm 3mm; font-weight: 500; }
.pay .n { text-align: left; }
.sign { margin-top: 14mm; }
.sign div { border-top: 1px solid var(--ink-2); width: 55mm; padding-top: 1.5mm; font-size: 8.5pt; color: var(--muted); text-align: center; }
.foot { position: absolute; bottom: 12mm; left: 16mm; right: 16mm; border-top: 1px solid var(--line); padding-top: 3.5mm; display: flex; justify-content: space-between; font-size: 8.5pt; color: var(--muted); }
</style></head>
<body><div class="page">
<div class="topbar"></div>
<header class="head">
  <div class="issuer">
    <div class="logo"><img src="__LOGO__" alt=""></div>
    <div>
      <h1>__NAME__</h1>
      <div class="tag">__TAGLINE__</div>
      <div class="details">__REG__<br>__ADDRESS__<br>טלפון <span class="ltr">__PHONE__</span> · <span class="ltr">__EMAIL__</span></div>
    </div>
  </div>
  <div class="doc">
    <div class="type">%%TITLE%%</div>
    <div class="num">מס' <span class="ltr">%%NUMBER%%</span></div>
    <div class="copy">מקור</div>
  </div>
</header>
<section class="info">
  <div class="box customer"><div class="label">לכבוד</div>%%CUSTOMER%%</div>
  <div class="box"><dl class="meta">
    <dt>תאריך הפקה</dt><dd class="ltr">%%DATE%%</dd>
    <dt>מספר מסמך</dt><dd class="ltr">%%NUMBER%%</dd>
    <dt>מטבע</dt><dd>₪ (ש"ח)</dd>
    <dt>שיעור מע"מ</dt><dd>%%VAT_RATE%%</dd>
  </dl></div>
</section>
<table class="items">
  <thead><tr><th>#</th><th>תיאור</th><th class="n">כמות</th><th class="n">מחיר ליחידה</th><th class="n">סה"כ</th></tr></thead>
  <tbody>%%ITEMS%%</tbody>
</table>
<section class="bottom">
  <div class="notes"><h3>הערות</h3><p>תודה שבחרתם ב__NAME__.</p><p>לשאלות על החשבונית: <span class="ltr">__PHONE__</span></p></div>
  <table class="totals">
    %%TOTALS%%
  </table>
</section>
%%PAYMENT%%
<div class="sign"><div>חתימה</div></div>
<footer class="foot"><span>מסמך ממוחשב · הופק אוטומטית במערכת ERP</span><span>עמוד 1 מתוך 1</span></footer>
</div></body></html>"""

for _k, _v in [("__LOGO__", LOGO_URI), ("__NAME__", COMPANY["name"]), ("__TAGLINE__", COMPANY["tagline"]),
               ("__REG__", COMPANY["reg"]), ("__ADDRESS__", COMPANY["address"]),
               ("__PHONE__", COMPANY["phone"]), ("__EMAIL__", COMPANY["email"])]:
    TEMPLATE = TEMPLATE.replace(_k, _v)

# JS for the WF8 Code node "בניית HTML".
# Why Code: the template needs ~8 computed values and HTML-escaping of customer text; one node replaces 4+ Set nodes.
JS = "const T = " + json.dumps(TEMPLATE, ensure_ascii=False) + ";\n" + r"""
const inv = $('Get Queued Invoice').first().json;
const type = inv.DocType || 'TaxInvoice';
const DOC = {
  TaxInvoice:        { title: 'חשבונית מס',        prefix: 'INV' },
  TaxInvoiceReceipt: { title: 'חשבונית מס / קבלה', prefix: 'INR' },
  Receipt:           { title: 'קבלה',              prefix: 'RCP' },
}[type] || { title: 'חשבונית מס', prefix: 'INV' };
// highest number already issued for this type + 1 (first document of a type is 1001)
const num = DOC.prefix + '-' + (Math.max(1000, Number($('Last Number').first().json.max_n) || 0) + 1);
const c = $('Find Customer').first().json || {};
const esc = s => String(s ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const money = v => '₪' + Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const qtyFmt = v => Number(v || 0).toLocaleString('en-US', { maximumFractionDigits: 2 });

// customer block
const rows = [
  c.Name && c.Company ? 'לידי: ' + esc(c.Name) : '',
  c.Email ? '<span class="ltr">' + esc(c.Email) + '</span>' : '',
  c.Phone ? 'טלפון <span class="ltr">' + esc(c.Phone) + '</span>' : '',
  c.City ? esc(c.City) : '',
  "מס' לקוח: <span class=\"ltr\">" + esc(inv.CustomerId) + '</span>',
].filter(Boolean).map(r => '<div class="row">' + r + '</div>').join('');
const customer = '<div class="name">' + esc(c.Company || c.Name || inv.CustomerId) + '</div>' + rows;

// line items: Items JSON [{sku,name,qty,price}] (price before VAT); fallback = one line from Amount
let items = [];
try { items = JSON.parse(inv.Items || '[]'); } catch (e) { items = []; }
if (!Array.isArray(items) || !items.length) {
  items = type === 'Receipt'
    ? [{ name: inv.RelatedInvoice ? 'תשלום עבור חשבונית ' + inv.RelatedInvoice : 'תשלום', qty: 1, price: inv.Amount }]
    : [{ name: 'אספקת ציוד מגן ובטיחות', note: 'לפי הזמנת הלקוח', qty: 1, price: inv.Amount }];
}
const itemsHtml = items.map((it, i) => {
  const line = Number(it.qty || 0) * Number(it.price || 0);
  return '<tr><td class="idx">' + (i + 1) + '</td><td class="desc">' + esc(it.name || it.sku || '') +
    (it.sku && it.name ? '<small>מק"ט ' + esc(it.sku) + '</small>' : it.note ? '<small>' + esc(it.note) + '</small>' : '') +
    '</td><td class="n">' + qtyFmt(it.qty) + '</td><td class="n">' + money(it.price) + '</td><td class="n">' + money(line) + '</td></tr>';
}).join('');

// totals
const vatRate = Number(inv.Amount) ? Math.round(Number(inv.VatAmount) / Number(inv.Amount) * 100) + '%' : '18%';
const totals = type === 'Receipt'
  ? '<tr class="grand"><td>סה"כ התקבל</td><td>' + money(inv.Total || inv.Amount) + '</td></tr>'
  : '<tr class="sub"><td>סכום לפני מע"מ</td><td>' + money(inv.Amount) + '</td></tr>' +
    '<tr class="sub"><td>מע"מ ' + vatRate + '</td><td>' + money(inv.VatAmount) + '</td></tr>' +
    '<tr class="grand"><td>' + (type === 'TaxInvoice' ? 'סה"כ לתשלום' : 'סה"כ שולם') + '</td><td>' + money(inv.Total) + '</td></tr>';

// payment block (receipt / invoice-receipt)
const METHOD = { Cash: 'מזומן', Transfer: 'העברה בנקאית', Credit: 'כרטיס אשראי', Cheque: "צ'ק", Bit: 'ביט' };
const today = DateTime.now().setZone('Asia/Jerusalem').toFormat('dd/MM/yyyy');
const payDate = inv.PaymentDate ? DateTime.fromISO(String(inv.PaymentDate)).toFormat('dd/MM/yyyy') : today;
const payment = type === 'TaxInvoice' ? '' :
  '<section class="pay"><h3>פרטי התשלום</h3><table><tr><th>אמצעי תשלום</th><th>אסמכתא</th><th>תאריך</th><th class="n">סכום</th></tr>' +
  '<tr><td>' + esc(METHOD[inv.PaymentMethod] || inv.PaymentMethod || '—') + '</td><td class="ltr" style="text-align:right">' + esc(inv.PaymentRef || '—') +
  '</td><td class="ltr" style="text-align:right">' + payDate + '</td><td class="n">' + money(inv.Total || inv.Amount) + '</td></tr></table></section>';

const fill = {
  TITLE: DOC.title, NUMBER: num, DATE: today,
  CUSTOMER: customer, ITEMS: itemsHtml, TOTALS: totals, PAYMENT: payment, VAT_RATE: type === 'Receipt' ? '—' : vatRate,
};
const html = T.replace(/%%(\w+)%%/g, (_, k) => fill[k] ?? '');
return [{ json: { invoiceNumber: num, docType: type, html } }];
"""

SAMPLE = {
    "TITLE": "חשבונית מס / קבלה", "NUMBER": "INR-1001", "DATE": "01/12/2026", "VAT_RATE": "18%",
    "CUSTOMER": '<div class="name">סבוקלם</div><div class="row">לידי: מיכל שגב</div>'
                '<div class="row"><span class="ltr">michal@example.com</span></div>'
                "<div class=\"row\">מס' לקוח: <span class=\"ltr\">CUST-0002</span></div>",
    "ITEMS": '<tr><td class="idx">1</td><td class="desc">מסכת חצי פנים דגם 5000<small>מק"ט 5200</small></td><td class="n">10</td><td class="n">₪93.22</td><td class="n">₪932.20</td></tr>'
             '<tr><td class="idx">2</td><td class="desc">משקפי מגן שקופים נגד אדים<small>מק"ט GLS-C</small></td><td class="n">20</td><td class="n">₪27.12</td><td class="n">₪542.40</td></tr>'
             '<tr><td class="idx">3</td><td class="desc">אפוד זוהר צהוב<small>מק"ט VST-Y</small></td><td class="n">25</td><td class="n">₪16.10</td><td class="n">₪402.50</td></tr>',
    "TOTALS": '<tr class="sub"><td>סכום לפני מע"מ</td><td>₪1,877.10</td></tr><tr class="sub"><td>מע"מ 18%</td><td>₪337.88</td></tr>'
              '<tr class="grand"><td>סה"כ שולם</td><td>₪2,214.98</td></tr>',
    "PAYMENT": '<section class="pay"><h3>פרטי התשלום</h3><table><tr><th>אמצעי תשלום</th><th>אסמכתא</th><th>תאריך</th><th class="n">סכום</th></tr>'
               '<tr><td>העברה בנקאית</td><td class="ltr" style="text-align:right">8812345</td><td class="ltr" style="text-align:right">01/12/2026</td><td class="n">₪2,214.98</td></tr></table></section>',
}


def write_preview():
    path = os.path.join(HERE, "..", "dashboard", "invoice-design.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(re.sub(r"%%(\w+)%%", lambda m: SAMPLE.get(m.group(1), ""), TEMPLATE))
    print("wrote dashboard/invoice-design.html (preview)")
