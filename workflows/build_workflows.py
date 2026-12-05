# -*- coding: utf-8 -*-
"""Generates the n8n workflow JSON files (WF0-WF15) for the AI-ERP project.

Run:  python build_workflows.py   -> writes WF*.json next to this script.
IDs below are the AI-ERP Airtable base/tables and the credential IDs on the
self-hosted n8n server (no secrets here - only IDs and names).
"""
import base64, json, os, re, uuid

OUT = os.path.dirname(os.path.abspath(__file__))

BASE = "app4my6DDi59Q51tw"
T_INV, T_LEADS, T_PROD = "tbl3suFGwdVpeQVtp", "tbldYjGulyMMRFkL7", "tblKzqyLnKTsj8pkR"
T_CUST, T_ORD = "tblcliiGckTOkqcpD", "tblnSF1ixsSdRwtYV"
OWNER_CHAT_ID = "891820175"  # owner's Telegram chat id (WF9)
MODEL = "gpt-5-mini"
ERROR_WF = "ERPwf00ErrAlerts"  # WF0: every other workflow reports its failures here

CRED = {
    "airtable": {"airtableTokenApi": {"id": "QX7RqTEIh6TuuqN2", "name": "Airtable Personal Access Token account"}},
    "openai": {"openAiApi": {"id": "LxnU9ACCI0dmHv1o", "name": "OpenAI account"}},
    "tg_manager": {"telegramApi": {"id": "sstqGkOsuqEr2Zyt", "name": "Telegram Manager"}},
    "tg_customers": {"telegramApi": {"id": "YjlibYluVKcRAqMO", "name": "Telegram customers"}},
    "gmail": {"gmailOAuth2": {"id": "dq46HSpQw3Myxw44", "name": "Gmail account"}},
    "drive": {"googleDriveOAuth2Api": {"id": "P9J6UPZBpHpwNiuk", "name": "Google Drive account"}},
    "qdrant": {"qdrantApi": {"id": "eicLySXHGOCD4QVT", "name": "Qdrant AI-ERP"}},
    "postgres": {"postgres": {"id": "22xxnQ4LYpnePCmn", "name": "Postgres account"}},
    # Header Auth for the app webhook (WF13): header X-ERP-Key, value known only to n8n and the owner's browser
    "app_key": {"httpHeaderAuth": {"id": "AFzNL2uvxD3SIwWk", "name": "ERP App Key"}},
}
# Qdrant Cloud cluster endpoint (not a secret; the API key lives in the n8n credential)
QDRANT_URL = "https://e6161691-1afd-45a9-8bf0-e46ebfe9c522.eu-west-1-0.aws.cloud.qdrant.io:6333"


def uid():
    return str(uuid.uuid4())


def rl(value, mode="id"):
    return {"__rl": True, "mode": mode, "value": value}


class WF:
    def __init__(self, wid, name, note):
        self.wid, self.name = wid, name
        self.nodes, self.conn = [], {}
        self.x = 0
        self.add("Sticky Note", "n8n-nodes-base.stickyNote", 1,
                 {"content": note, "height": 260, "width": 420, "color": 4}, pos=(-480, -120))

    def add(self, name, type_, ver, params, pos=None, cred=None, **extra):
        if pos is None:
            pos = (self.x, 0)
            self.x += 240
        n = {"id": uid(), "name": name, "type": type_, "typeVersion": ver,
             "position": list(pos), "parameters": params}
        if cred:
            n["credentials"] = CRED[cred]
        n.update(extra)
        self.nodes.append(n)
        return name

    def link(self, src, dst, out=0, kind="main", inp=0):
        outs = self.conn.setdefault(src, {}).setdefault(kind, [])
        while len(outs) <= out:
            outs.append([])
        outs[out].append({"node": dst, "type": kind, "index": inp})

    def chain(self, *names):
        for a, b in zip(names, names[1:]):
            self.link(a, b)

    def save(self, fname):
        data = {"id": self.wid, "name": self.name, "nodes": self.nodes,
                "connections": self.conn, "active": False, "pinData": {},
                "settings": {"executionOrder": "v1", "timezone": "Asia/Jerusalem"}}
        if self.wid != ERROR_WF:
            data["settings"]["errorWorkflow"] = ERROR_WF
        with open(os.path.join(OUT, fname), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("wrote", fname, len(self.nodes), "nodes")


# ---------- shared node builders ----------

def airtable_search(table, formula="", limit=None, sort=None, fields=None):
    p = {"authentication": "airtableTokenApi", "resource": "record", "operation": "search",
         "base": rl(BASE), "table": rl(table), "filterByFormula": formula,
         "returnAll": limit is None, "options": {}}
    if limit is not None:
        p["limit"] = limit
    if fields:
        p["options"]["fields"] = fields
    if sort:
        p["sort"] = {"property": [{"field": sort[0], "direction": sort[1]}]}
    return p


def airtable_update(table, values, types):
    schema = [{"id": "id", "displayName": "id", "required": False, "defaultMatch": True,
               "display": True, "type": "string", "readOnly": True, "removed": False}]
    for k, t in types.items():
        schema.append({"id": k, "displayName": k, "required": False, "defaultMatch": False,
                       "canBeUsedToMatch": True, "display": True, "type": t, "readOnly": False,
                       "removed": False})
    return {"authentication": "airtableTokenApi", "resource": "record", "operation": "update",
            "base": rl(BASE), "table": rl(table),
            "columns": {"mappingMode": "defineBelow", "value": values,
                        "matchingColumns": ["id"], "schema": schema},
            "options": {"typecast": True}}


def airtable_trigger(table, fields):
    return {"pollTimes": {"item": [{"mode": "everyMinute"}]},
            "authentication": "airtableTokenApi", "baseId": rl(BASE), "tableId": rl(table),
            "triggerField": "Created", "additionalFields": {"fields": fields}}


def set_fields(assignments, include_other=False):
    p = {"assignments": {"assignments": [
        {"id": uid(), "name": n, "value": v, "type": t} for n, v, t in assignments]},
        "options": {}}
    if include_other:
        p["includeOtherFields"] = True
    return p


def cond(left, op_type, op, right=None):
    c = {"id": uid(), "leftValue": left, "operator": {"type": op_type, "operation": op}}
    if right is not None:
        c["rightValue"] = right
    else:
        c["operator"]["singleValue"] = True
    return c


def if_params(conditions, combinator="and"):
    return {"conditions": {"options": {"caseSensitive": True, "leftValue": "",
                                       "typeValidation": "loose", "version": 2},
                           "conditions": conditions, "combinator": combinator},
            "looseTypeValidation": True, "options": {}}


def add_model(wf, parent, pos):
    n = wf.add("OpenAI Chat Model", "@n8n/n8n-nodes-langchain.lmChatOpenAi", 1.2,
               {"model": rl(MODEL, "list"), "options": {}}, pos=pos, cred="openai")
    wf.link(n, parent, kind="ai_languageModel")


def add_memory(wf, parent, key_expr, pos, name="Postgres Chat Memory"):
    """Chat history in Supabase Postgres (table n8n_chat_histories) - survives n8n restarts."""
    n = wf.add(name, "@n8n/n8n-nodes-langchain.memoryPostgresChat", 1.4,
               {"sessionIdType": "customKey", "sessionKey": key_expr,
                "tableName": "n8n_chat_histories", "contextWindowLength": 8},
               pos=pos, cred="postgres")
    wf.link(n, parent, kind="ai_memory")


def add_kb_tools(wf, parent, x, y):
    """Two RAG tools (policy + products) reading the Qdrant collections built by WF6/WF7."""
    for i, (name, key, desc) in enumerate([
        ("policy_search", "policy",
         "תקנון ושאלות נפוצות של העסק: פרטי העסק ויצירת קשר, שעות פעילות, הזמנות וסטטוסים, משלוחים ואיסוף, "
         "ביטולים והחזרות, אחריות, מחירים, הנחות וקופונים, תשלומים, חשבוניות, לקוחות עסקיים, פרטיות. "
         "השתמש בכלי הזה לכל שאלה שאינה על מוצר מסוים. נסח את השאילתה כשאלה קצרה בעברית."),
        ("products_search", "products",
         "קטלוג המוצרים: שם, קטגוריה, מחיר, תיאור והאם במלאי. השתמש בכלי הזה לכל שאלה על מוצרים, מחירים וזמינות."),
    ]):
        t = wf.add(name, "@n8n/n8n-nodes-langchain.vectorStoreQdrant", 1.4,
                   {"mode": "retrieve-as-tool", "toolDescription": desc,
                    "qdrantCollection": rl(key, "id"), "topK": 6, "options": {}},
                   pos=(x + i * 260, y), cred="qdrant")
        wf.link(t, parent, kind="ai_tool")
        e = wf.add(f"Embeddings {i + 1}", "@n8n/n8n-nodes-langchain.embeddingsOpenAi", 1.2,
                   {"model": "text-embedding-3-small", "options": {}},
                   pos=(x + i * 260, y + 180), cred="openai")
        wf.link(e, t, kind="ai_embedding")


def add_insert(wf, after, key, json_expr, split=None, metadata=None, chunk=(800, 100)):
    # Qdrant has no "clear store" option: delete the collection first, the insert re-creates it.
    c = wf.add("Clear Collection", "n8n-nodes-base.httpRequest", 4.2, {
        "method": "DELETE", "url": f"{QDRANT_URL}/collections/{key}",
        "authentication": "predefinedCredentialType", "nodeCredentialType": "qdrantApi",
        "options": {}}, cred="qdrant", onError="continueRegularOutput", executeOnce=True)
    wf.link(after, c)
    prev = c
    if split:  # (name, jsCode): a Code node after the clear that turns the source into one item per document
        prev = wf.add(split[0], "n8n-nodes-base.code", 2,
                      {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": split[1]})
        wf.link(c, prev)
    x = wf.x
    v = wf.add("Insert into Qdrant", "@n8n/n8n-nodes-langchain.vectorStoreQdrant", 1.4,
               {"mode": "insert", "qdrantCollection": rl(key, "id"), "options": {}}, cred="qdrant")
    wf.link(prev, v)
    e = wf.add("Embeddings OpenAI", "@n8n/n8n-nodes-langchain.embeddingsOpenAi", 1.2,
               {"model": "text-embedding-3-small", "options": {}}, pos=(x - 120, 220), cred="openai")
    wf.link(e, v, kind="ai_embedding")
    opts = {}
    if metadata:
        opts["metadata"] = {"metadataValues": [{"name": n, "value": val} for n, val in metadata]}
    d = wf.add("Default Data Loader", "@n8n/n8n-nodes-langchain.documentDefaultDataLoader", 1.1,
               {"dataType": "json", "jsonMode": "expressionData", "jsonData": json_expr,
                "textSplittingMode": "custom", "options": opts}, pos=(x + 120, 220))
    wf.link(d, v, kind="ai_document")
    s = wf.add("Text Splitter", "@n8n/n8n-nodes-langchain.textSplitterRecursiveCharacterTextSplitter", 1,
               {"chunkSize": chunk[0], "chunkOverlap": chunk[1], "options": {}}, pos=(x + 120, 420))
    wf.link(s, d, kind="ai_textSplitter")


def agent(wf, name, text, system, pos=None, **extra):
    # a passing OpenAI hiccup (429/5xx) gets one more try before the run fails
    extra = {"retryOnFail": True, "maxTries": 2, "waitBetweenTries": 3000, **extra}
    return wf.add(name, "@n8n/n8n-nodes-langchain.agent", 2,
                  {"promptType": "define", "text": text,
                   "options": {"systemMessage": system}}, pos=pos, **extra)


# Telegram rejects messages over 4096 characters
TG_TEXT = "={{ String($json.output || '').length > 4000 ? String($json.output).slice(0, 3990) + '…' : $json.output }}"


# =====================================================================
# WF0 - error alerts: every workflow's failures -> owner's Telegram
# =====================================================================
THROTTLE_JS = r"""// Why Code: needs state across runs (static data) to mute repeats of the same failure for an hour.
const s = $getWorkflowStaticData('global');
const now = Date.now(), HOUR = 3600000;
s.sent = s.sent || {};
for (const k of Object.keys(s.sent)) if (now - s.sent[k] > HOUR) delete s.sent[k];
const out = [];
for (const it of $input.all()) {
  const j = it.json, ex = j.execution || {}, err = ex.error || (j.trigger && j.trigger.error) || {};
  const wf = (j.workflow && j.workflow.name) || '?';
  const node = ex.lastNodeExecuted || 'Trigger';
  const message = String(err.message || err.description || 'unknown error').slice(0, 500);
  const key = wf + '|' + node + '|' + message.slice(0, 80);
  if (s.sent[key]) continue;          // same failure already reported within the hour
  s.sent[key] = now;
  out.push({ json: { wf, node, message, url: ex.url || '' } });
}
return out;"""

w = WF(ERROR_WF, "WF0 - התראות שגיאה",
       "## WF0 · התראות שגיאה\nכל שאר התהליכים מוגדרים עם Error Workflow = WF0.\n"
       "כשתהליך נכשל (בהרצה אמיתית, לא ידנית) הבעלים מקבל בטלגרם: שם התהליך, הצומת, השגיאה וקישור להרצה.\n"
       "אותה שגיאה באותו צומת נשלחת פעם אחת בשעה (למשל Gmail מנותק ב-WF4).\n\n**צריך:** Telegram Manager.")
w.add("Error Trigger", "n8n-nodes-base.errorTrigger", 1, {})
w.add("Once per Hour", "n8n-nodes-base.code", 2, {
    "mode": "runOnceForAllItems", "language": "javaScript", "jsCode": THROTTLE_JS})
w.add("Alert Owner", "n8n-nodes-base.telegram", 1.2, {
    "chatId": OWNER_CHAT_ID,
    "text": "=⚠️ תקלה ב-{{ $json.wf }}\nצומת: {{ $json.node }}\n{{ $json.message }}{{ $json.url ? '\\n\\n' + $json.url : '' }}",
    "additionalFields": {"appendAttribution": False}}, cred="tg_manager", retryOnFail=True, maxTries=3, waitBetweenTries=5000)
w.chain("Error Trigger", "Once per Hour", "Alert Owner")
w.save("WF0_error_alerts.json")

# =====================================================================
# WF1 - validate tax documents and queue them for production
# =====================================================================
w = WF("ERPwf01Invoices1", "WF1 - אימות מסמכי מס והכנסה לתור הפקה",
       "## WF1 · אימות מסמכי מס\nכל דקה לוקח מסמכים **בלי סטטוס** (עד 20 בכל ריצה).\n"
       "תקין = Amount>0, הלקוח קיים ב-Customers, ובקבלה עם RelatedInvoice: החשבונית קיימת והקבלה לא גבוהה מה-Total שלה.\n"
       "תקין → מע\"מ 18% ו-Total (בקבלה: בלי מע\"מ), Status=Queued (התור של WF8).\n"
       "לא תקין → Status=Invalid והתראה בטלגרם עם הסיבה. **לאימות מחדש:** מתקנים ב-Airtable ומרוקנים את Status.\n\n"
       "**צריך:** Airtable, Telegram Manager.")
w.add("Every Minute", "n8n-nodes-base.scheduleTrigger", 1.2,
      {"rule": {"interval": [{"field": "minutes", "minutesInterval": 1}]}})
w.add("Get New Docs", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_INV, "{Status} = ''", limit=20, sort=("Created", "asc")), cred="airtable")
w.add("Get Customers", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_CUST, "{CustomerId} != ''", fields=["CustomerId"]), cred="airtable", alwaysOutputData=True, executeOnce=True)
w.add("Customer List", "n8n-nodes-base.aggregate", 1,
      {"fieldsToAggregate": {"fieldToAggregate": [{"fieldToAggregate": "CustomerId"}]}, "options": {}})
w.add("Get Numbered Invoices", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_INV, "AND({InvoiceNumber} != '', {DocType} != 'Receipt')", fields=["InvoiceNumber", "Total"]),
    cred="airtable", alwaysOutputData=True, executeOnce=True)
w.add("Invoice List", "n8n-nodes-base.aggregate", 1,
      {"aggregate": "aggregateAllItemData", "destinationFieldName": "invoices", "options": {}})
w.add("Back to Docs", "n8n-nodes-base.code", 2, {"mode": "runOnceForAllItems", "language": "javaScript",
      "jsCode": "// Why Code: one line that returns to the new documents after the two lookups above.\n"
                "return $('Get New Docs').all();"})
REASON = ("(() => { const d = $json; const cust = $('Customer List').first().json.CustomerId || [];"
          " const inv = ($('Invoice List').first().json.invoices || []).find(i => i.InvoiceNumber === d.RelatedInvoice);"
          " if (!(Number(d.Amount) > 0)) return 'סכום חסר או לא חיובי';"
          " if (!d.CustomerId) return 'אין לקוח';"
          " if (!cust.includes(d.CustomerId)) return 'הלקוח ' + d.CustomerId + ' לא קיים ב-Customers';"
          " if (d.DocType === 'Receipt' && d.RelatedInvoice && !inv) return 'החשבונית ' + d.RelatedInvoice + ' לא קיימת';"
          " if (d.DocType === 'Receipt' && inv && Number(d.Amount) > Number(inv.Total) + 0.01) return 'הקבלה גבוהה מסכום החשבונית (' + inv.Total + ')';"
          " return ''; })()")
w.add("Check", "n8n-nodes-base.set", 3.4, set_fields([("reason", "={{ " + REASON + " }}", "string")], include_other=True))
w.add("Valid?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.reason }}", "string", "empty")]))
w.add("Calculate VAT", "n8n-nodes-base.set", 3.4, set_fields([
    ("id", "={{ $json.id }}", "string"),
    # a receipt records a payment that already includes VAT -> no VAT of its own
    ("VatAmount", "={{ $json.DocType === 'Receipt' ? 0 : Math.round($json.Amount * 0.18 * 100) / 100 }}", "number"),
    ("Total", "={{ $json.DocType === 'Receipt' ? $json.Amount : Math.round($json.Amount * 1.18 * 100) / 100 }}", "number"),
    ("Status", "Queued", "string")]))
w.add("Queue Invoice", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ $json.id }}", "VatAmount": "={{ $json.VatAmount }}",
            "Total": "={{ $json.Total }}", "Status": "Queued"},
    {"VatAmount": "number", "Total": "number", "Status": "string"}), cred="airtable")
w.add("Mark Invalid", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ $json.id }}", "Status": "Invalid"}, {"Status": "string"}),
    pos=(w.x - 480, 200), cred="airtable")
w.add("Notify Invalid", "n8n-nodes-base.telegram", 1.2, {
    "chatId": OWNER_CHAT_ID,
    "text": "=⚠️ מסמך מס לא תקין ({{ $('Check').item.json.DocType || 'TaxInvoice' }} · {{ $('Check').item.json.CustomerId || 'ללא לקוח' }} · ₪{{ $('Check').item.json.Amount || 0 }})\n"
            "סיבה: {{ $('Check').item.json.reason }}\nלתיקון: מתקנים ב-Airtable ומרוקנים את Status.",
    "additionalFields": {"appendAttribution": False}}, pos=(w.x - 240, 200), cred="tg_manager",
    onError="continueRegularOutput")
w.chain("Every Minute", "Get New Docs", "Get Customers", "Customer List", "Get Numbered Invoices", "Invoice List",
        "Back to Docs", "Check", "Valid?")
w.link("Valid?", "Calculate VAT", out=0)
w.link("Valid?", "Mark Invalid", out=1)
w.link("Calculate VAT", "Queue Invoice")
w.link("Mark Invalid", "Notify Invalid")
w.save("WF1_invoice_validation.json")

# =====================================================================
# WF2 - lead intake + duplicate filter
# =====================================================================
w = WF("ERPwf02LeadsDup1", "WF2 - קליטת לידים וסינון כפילויות",
       "## WF2 · קליטת לידים וסינון כפילויות\nכל דקה בודק לידים חדשים.\n"
       "מחפש ליד **מוקדם יותר** עם אותו Email, ואם יש → מסמן את החדש Status=Duplicate (ו-WF3 לא ישלח לו מייל).\n"
       "כך שני לידים זהים שנכנסו באותה דקה לא מסומנים שניהם כפולים. גרשים במייל מוברחים לפני החיפוש.\n\n**צריך:** Airtable.")
w.add("Airtable Trigger", "n8n-nodes-base.airtableTrigger", 1,
      airtable_trigger(T_LEADS, "Name,Email,Company,Status,Created"), cred="airtable")
w.add("Lead Fields", "n8n-nodes-base.set", 3.4, set_fields([
    ("id", "={{ $json.id }}", "string"),
    # escaped for the Airtable formula: o'brien@x.com is a valid address
    ("emailQ", r"={{ ($json.fields.Email || '').trim().toLowerCase().replace(/['\\]/g, '\\$&') }}", "string"),
    ("created", "={{ $json.fields.Created || $json.createdTime || '' }}", "string")]))
w.add("Find Earlier Same Email", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_LEADS, "=AND({Email} != '', LOWER({Email}) = '{{ $json.emailQ }}', RECORD_ID() != '{{ $json.id }}', "
             "IS_BEFORE(CREATED_TIME(), DATETIME_PARSE('{{ $json.created }}')))",
    fields=["Email"]), cred="airtable")
w.add("Tag New Lead", "n8n-nodes-base.set", 3.4, set_fields([
    ("newLeadId", "={{ $('Lead Fields').item.json.id }}", "string"),
    ("matchId", "={{ $json.id }}", "string")]))
w.add("Count Duplicates", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "count", "field": "matchId"}]},
    "fieldsToSplitBy": "newLeadId", "options": {}})
w.add("Mark Duplicate", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_LEADS, {"id": "={{ $json.newLeadId }}", "Status": "Duplicate"},
    {"Status": "string"}), cred="airtable")
w.chain("Airtable Trigger", "Lead Fields", "Find Earlier Same Email", "Tag New Lead", "Count Duplicates",
        "Mark Duplicate")
w.save("WF2_lead_intake_dedupe.json")

# =====================================================================
# WF3 - sales agent: cold emails
# =====================================================================
w = WF("ERPwf03SalesMail", "WF3 - סוכן מכירות: מיילים קרים",
       "## WF3 · סוכן מכירות – מיילים קרים\nכל 3 שעות לוקח **ליד אחד** בסטטוס New (או ריק),\n"
       "מסמן אותו Sending (שלא יישלח פעמיים), הסוכן כותב מייל קצר בעברית, Gmail שולח, והסטטוס מתעדכן ל-Contacted.\n"
       "שליחה שנכשלה → Status=Error ו-WF0 מתריע, והתור ממשיך לליד הבא. לניסיון חוזר מחזירים ל-New.\n\n**צריך:** Airtable, OpenAI, Gmail.")
w.add("Every 3 Hours", "n8n-nodes-base.scheduleTrigger", 1.2,
      {"rule": {"interval": [{"field": "hours", "hoursInterval": 3}]}})
w.add("Find New Lead", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_LEADS, "AND(OR({Status} = '', {Status} = 'New'), {Email} != '')", limit=1,
    sort=("Created", "asc")), cred="airtable")
w.add("Claim Lead", "n8n-nodes-base.airtable", 2.1, airtable_update(
    # taken off the queue before the email goes out: if marking Contacted fails later, the lead isn't emailed twice
    T_LEADS, {"id": "={{ $('Find New Lead').item.json.id }}", "Status": "Sending"}, {"Status": "string"}), cred="airtable")
agent(w, "Sales Agent",
      "=כתוב מייל פנייה ראשונה לליד הבא:\nשם: {{ $('Find New Lead').item.json.Name }}\nחברה: {{ $('Find New Lead').item.json.Company }}",
      "אתה איש מכירות של \"ציוד מגן לכל\", חנות ישראלית לציוד מגן ובטיחות בעבודה (הגנת נשימה, הגנת שמיעה, ציוד לריתוך, פנסים מקצועיים, סופגי נוזלים ושילוט) שמוכרת בעיקר לעסקים ולמפעלים.\n"
      "כתוב מייל קצר (עד 120 מילים), אדיב ולא לוחץ, בעברית, שפונה לליד בשמו, מציג את העסק במשפט, "
      "מציע הנחת היכרות של 10% להזמנה ראשונה ומזמין להשיב למייל.\n"
      "החזר רק את גוף המייל, בלי שורת נושא ובלי הסברים.")
add_model(w, "Sales Agent", (480, 220))
w.add("Send Email", "n8n-nodes-base.gmail", 2.1, {
    "resource": "message", "operation": "send",
    "sendTo": "={{ $('Find New Lead').item.json.Email }}",
    "subject": "=היכרות מ\"ציוד מגן לכל\" – הצעה ל{{ $('Find New Lead').item.json.Company || $('Find New Lead').item.json.Name }}",
    "emailType": "text", "message": "={{ $json.output }}",
    "options": {"appendAttribution": False}}, cred="gmail", onError="continueErrorOutput")
w.add("Mark Contacted", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_LEADS, {"id": "={{ $('Find New Lead').item.json.id }}", "Status": "Contacted"},
    {"Status": "string"}), cred="airtable", retryOnFail=True, maxTries=3, waitBetweenTries=5000)
w.add("Mark Lead Error", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_LEADS, {"id": "={{ $('Find New Lead').item.json.id }}", "Status": "Error"}, {"Status": "string"}),
    pos=(w.x - 240, 220), cred="airtable")
w.add("Stop: Send Failed", "n8n-nodes-base.stopAndError", 1, {
    "errorMessage": "=המייל ל-{{ $('Find New Lead').item.json.Email }} לא נשלח, הליד סומן Error. "
                    "מתקנים את הכתובת (או מחברים מחדש את Gmail) ומחזירים ל-New."}, pos=(w.x, 220))
w.chain("Every 3 Hours", "Find New Lead", "Claim Lead", "Sales Agent", "Send Email", "Mark Contacted")
w.link("Send Email", "Mark Lead Error", out=1)
w.chain("Mark Lead Error", "Stop: Send Failed")
w.save("WF3_sales_cold_email.json")

# =====================================================================
# WF4 - sales agent: check replies
# =====================================================================
SENDER = r"(($json.From || '').match(/<([^>]+)>/) || [null, $json.From || ''])[1].trim().toLowerCase()"
w = WF("ERPwf04SalesRepl", "WF4 - סוכן מכירות: בדיקת תשובות",
       "## WF4 · בדיקת תשובות\nכל 30 דקות Gmail בודק מיילים חדשים ב-Inbox (גם כאלה שכבר נקראו).\n"
       "מדלג על מענים אוטומטיים, החזרות דואר ו-noreply. אם השולח הוא ליד בסטטוס Contacted → Status=Replied.\n"
       "כתובת השולח נבדקת מול תבנית של אימייל לפני שהיא נכנסת לנוסחת Airtable.\n\n**צריך:** Gmail, Airtable.")
w.add("Gmail Trigger", "n8n-nodes-base.gmailTrigger", 1.2, {
    # no "unread" filter: the trigger remembers its last poll, and a reply the owner already read still counts
    "pollTimes": {"item": [{"mode": "everyX", "value": 30, "unit": "minutes"}]},
    "simple": True, "filters": {"q": "in:inbox"}, "options": {}},
    cred="gmail")
w.add("Sender Email", "n8n-nodes-base.set", 3.4, set_fields([
    ("senderEmail", "={{ " + SENDER + " }}", "string"),
    ("subject", "={{ $json.Subject }}", "string"),
    ("real", "={{ /^[^\\s@'\\\\]+@[^\\s@'\\\\]+\\.[^\\s@'\\\\]{2,}$/.test(" + SENDER + ")"
             " && !/(mailer-daemon|postmaster|no-?reply)/i.test(" + SENDER + ")"
             " && !/^(automatic reply|auto.?reply|out of office|מענה אוטומטי|תשובה אוטומטית|undeliverable|delivery status notification|mail delivery)/i.test($json.Subject || '') }}",
     "boolean")]))
w.add("Real Reply?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.real }}", "boolean", "true")]))
w.add("Find Lead", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_LEADS, "=AND(LOWER({Email}) = '{{ $json.senderEmail }}', {Status} = 'Contacted')"),
    cred="airtable")
w.add("Mark Replied", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_LEADS, {"id": "={{ $json.id }}", "Status": "Replied"}, {"Status": "string"}), cred="airtable")
w.chain("Gmail Trigger", "Sender Email", "Real Reply?", "Find Lead", "Mark Replied")
w.save("WF4_sales_check_replies.json")

RATE_LIMIT_JS = r"""// Why Code: per-chat counters must survive between runs (workflow static data).
// Over 30 messages an hour a chat gets one warning and no more OpenAI calls until the hour passes.
const s = $getWorkflowStaticData('global');
const now = Date.now(), HOUR = 3600000, LIMIT = 30;
s.chats = s.chats || {};
for (const k of Object.keys(s.chats)) {
  s.chats[k] = s.chats[k].filter(t => now - t < HOUR);
  if (!s.chats[k].length) delete s.chats[k];
}
return $input.all().map(it => {
  const id = String((it.json.message && it.json.message.chat && it.json.message.chat.id) || '');
  const c = (s.chats[id] = s.chats[id] || []);
  c.push(now);
  return { json: { ...it.json, allowed: c.length <= LIMIT, warn: c.length === LIMIT + 1 } };
});"""

# =====================================================================
# WF5 - customer service agent (Telegram bot #2, RAG)
# =====================================================================
w = WF("ERPwf05CustServ1", "WF5 - סוכן שירות לקוחות (טלגרם)",
       "## WF5 · שירות לקוחות\nבוט טלגרם #2 (לקוחות). הסוכן עונה **רק** לפי המדיניות (WF6) וקטלוג המוצרים (WF7).\n"
       "הידע ב-Qdrant (קבוע), זיכרון השיחה ב-Supabase Postgres (לפי chat id).\n"
       "עד 30 הודעות לשעה לכל צ'אט (מעבר לזה אזהרה אחת ושקט). תקלה בסוכן → הלקוח מקבל הודעת תקלה ו-WF0 מתריע.\n\n"
       "**צריך:** Telegram customers, OpenAI, Qdrant, Supabase.")
w.add("Telegram Trigger", "n8n-nodes-base.telegramTrigger", 1.2,
      {"updates": ["message"], "additionalFields": {}}, cred="tg_customers", webhookId=uid())
w.add("Rate Limit", "n8n-nodes-base.code", 2, {"mode": "runOnceForAllItems", "language": "javaScript",
      "jsCode": RATE_LIMIT_JS})
w.add("Allowed?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.allowed }}", "boolean", "true")]))
agent(w, "Customer Service Agent", "={{ $json.message.text || '(הודעה ללא טקסט)' }}",
      "אתה נציג שירות הלקוחות של \"ציוד מגן לכל\", חנות ישראלית לציוד מגן ובטיחות בעבודה.\n"
      "ענה בשפה שבה הלקוח כתב (עברית כברירת מחדל), בקצרה ובאדיבות, בגוף ראשון רבים (\"אנחנו\").\n"
      "לפני כל תשובה על מדיניות, תנאים, משלוחים, החזרות, אחריות, תשלומים, חשבוניות או פרטי העסק השתמש בכלי policy_search, "
      "ולכל שאלה על מוצרים, מחירים או מלאי השתמש בכלי products_search.\n"
      "ענה רק על סמך מה שהכלים מחזירים. אם אין מידע – אמור שאינך יודע והפנה לשירות הלקוחות: טלפון 03-555-1234 (בשעות הפעילות) או support@safety4u.co.il. "
      "בבעיית בטיחות בציוד, בסכום מעל 5,000 ₪ או באיום משפטי – הפנה מיד לנציג אנושי. "
      "לעולם אל תבקש פרטי אשראי, CVV, סיסמה או תעודת זהות. "
      "אל תמציא מחירים, מבצעים או מדיניות, ואל תבטיח החזרים מעבר למדיניות.\n"
      "אין לך כלים לבצע פעולות – אל תציע לבצע שום פעולה (הזמנה, הוספה לסל, שליחת קישור, פתיחת בקשת החזרה). אל תסיים בשאלה \"תרצה ש...\". אם הלקוח צריך פעולה, הפנה אותו לשירות הלקוחות בטלפון או במייל.\n"
      "ענה בקצרה – עד 150 מילים.",
      onError="continueErrorOutput")
add_model(w, "Customer Service Agent", (120, 220))
add_memory(w, "Customer Service Agent", "={{ $('Telegram Trigger').item.json.message.chat.id }}", (340, 220))
add_kb_tools(w, "Customer Service Agent", 560, 220)
w.add("Reply", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $('Telegram Trigger').item.json.message.chat.id }}",
    "text": TG_TEXT, "additionalFields": {"appendAttribution": False}},
    cred="tg_customers")
w.add("Fallback Reply", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $('Telegram Trigger').item.json.message.chat.id }}",
    "text": "מצטערים, יש לנו תקלה זמנית ולא הצלחנו לענות. נסו שוב בעוד כמה דקות, או כתבו לנו במייל ונחזור אליכם.",
    "additionalFields": {"appendAttribution": False}}, pos=(w.x - 240, 420), cred="tg_customers",
    onError="continueRegularOutput")
w.add("Stop: Agent Failed", "n8n-nodes-base.stopAndError", 1, {
    "errorMessage": "=סוכן השירות לא הצליח לענות (chat {{ $('Telegram Trigger').item.json.message.chat.id }}). "
                    "הלקוח קיבל הודעת תקלה. בדקו OpenAI / Qdrant / Supabase."}, pos=(w.x, 420))
w.add("Warn Once?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.warn }}", "boolean", "true")]),
      pos=(480, -200))
w.add("Too Many Messages", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $json.message.chat.id }}",
    "text": "קיבלנו ממך הרבה הודעות בשעה האחרונה. נשמח לעזור שוב בעוד קצת זמן, או במייל.",
    "additionalFields": {"appendAttribution": False}}, pos=(720, -200), cred="tg_customers",
    onError="continueRegularOutput")
w.chain("Telegram Trigger", "Rate Limit", "Allowed?")
w.link("Allowed?", "Customer Service Agent", out=0)
w.link("Allowed?", "Warn Once?", out=1)
w.link("Warn Once?", "Too Many Messages", out=0)
w.link("Customer Service Agent", "Reply", out=0)
w.link("Customer Service Agent", "Fallback Reply", out=1)
w.chain("Fallback Reply", "Stop: Agent Failed")
w.save("WF5_customer_service_bot.json")

# =====================================================================
# WF6 - policy -> vector store
# =====================================================================
# The policy / FAQ lives in policy.md ("## " section, "### " question). Edit it there and rebuild,
# or edit the text in the "עריכת שדות" node in n8n and run WF6 again.
with open(os.path.join(OUT, "policy.md"), encoding="utf-8") as f:
    POLICY = re.sub(r"<!--.*?-->\s*", "", f.read(), flags=re.S).strip()

SPLIT_POLICY_JS = r"""// Why Code: parses the policy's "## section / ### question" structure into one item per question,
// so each answer is retrieved whole, with its section as context. No native node parses this.
const text = String($('עריכת שדות').first().json.policy || '');
const out = [];
let section = '', cur = null;
for (const raw of text.split('\n')) {
  const line = raw.trimEnd();
  if (line.startsWith('### ')) {
    if (cur) out.push(cur);
    cur = { section, question: line.slice(4).trim(), body: [] };
  } else if (line.startsWith('## ')) {
    if (cur) { out.push(cur); cur = null; }
    section = line.slice(3).trim();
  } else if (!line.startsWith('# ') && cur) {
    cur.body.push(line);
  }
}
if (cur) out.push(cur);
const items = out
  .map(c => ({ ...c, answer: c.body.join('\n').trim() }))
  .filter(c => c.answer)
  .map(c => ({ json: { section: c.section, question: c.question,
                       text: `${c.section}\n${c.question}\n${c.answer}` } }));
// the collection was just cleared: an empty or broken text must fail loudly (WF0 alerts), not leave the bot with no policy
if (items.length < 10) throw new Error(`Policy text parsed into only ${items.length} questions - expected "## section" and "### question" headings`);
return items;"""

w = WF("ERPwf06PolicyVec", "WF6 - מדיניות למאגר וקטורי",
       "## WF6 · מדיניות → מאגר וקטורי (RAG)\n**ידני.** התקנון והשאלות הנפוצות יושבים בצומת \"עריכת שדות\" (מקור: workflows/policy.md). "
       "עורכים ומריצים שוב.\nמבנה: `## פרק`, `### שאלה` ואחריה התשובה. כל שאלה = קטע אחד במאגר.\n"
       "המאגר ב-Qdrant (collection: policy) – קבוע. כל הרצה מוחקת ובונה מחדש. WF5 ו-WF9 קוראים ממנו (policy_search).\n\n"
       "**צריך:** OpenAI, Qdrant.")
w.add("Manual Trigger", "n8n-nodes-base.manualTrigger", 1, {})
w.add("עריכת שדות", "n8n-nodes-base.set", 3.4, set_fields([("policy", POLICY, "string")]))
w.chain("Manual Trigger", "עריכת שדות")
add_insert(w, "עריכת שדות", "policy", "={{ $json.text }}",
           split=("פיצול לשאלות", SPLIT_POLICY_JS),
           metadata=[("section", "={{ $json.section }}"), ("question", "={{ $json.question }}")],
           chunk=(2000, 0))
w.save("WF6_policy_to_vector_store.json")

# =====================================================================
# WF7 - products -> vector store
# =====================================================================
w = WF("ERPwf07ProdVec01", "WF7 - מוצרים למאגר וקטורי",
       "## WF7 · מוצרים → מאגר וקטורי\n**כל לילה ב-02:00, וגם ידני.** קורא את טבלת Products, הופך כל מוצר לשורת טקסט ומכניס למאגר.\n"
       "מריצים אחרי כל שינוי במוצרים. המאגר ב-Qdrant (collection: products) – קבוע.\n\n**צריך:** Airtable, OpenAI, Qdrant.")
w.add("Manual Trigger", "n8n-nodes-base.manualTrigger", 1, {})
w.add("Get Products", "n8n-nodes-base.airtable", 2.1, airtable_search(T_PROD), cred="airtable")
w.add("Product Text", "n8n-nodes-base.set", 3.4, set_fields([(
    "text",
    "=מוצר: {{ $json.Name }} | מק\"ט: {{ $json.SKU || '-' }} | מותג: {{ $json.Brand || '-' }} | "
    "קטגוריה: {{ $json.Categories || '-' }} | "
    "מחיר: {{ $json['Sale price'] || $json['Regular price'] || '-' }} ₪ כולל מע\"מ"
    "{{ $json['Sale price'] && $json['Regular price'] && $json['Sale price'] < $json['Regular price'] ? ' (במבצע, במקום ' + $json['Regular price'] + ' ₪)' : '' }} | "
    "{{ ($json.Stock || 0) > 0 ? 'במלאי (' + $json.Stock + ' יח\\')' : 'אזל מהמלאי' }} | "
    "תיאור: {{ $json['Short description'] || $json.Description || '-' }}", "string")]))
w.add("Aggregate", "n8n-nodes-base.aggregate", 1,
      {"fieldsToAggregate": {"fieldToAggregate": [{"fieldToAggregate": "text"}]}, "options": {}})
# nightly too: prices and stock change in Airtable, and the bot must not quote yesterday's catalog.
# The daily run also keeps the free Qdrant cluster active.
w.add("Every Night", "n8n-nodes-base.scheduleTrigger", 1.2,
      {"rule": {"interval": [{"field": "days", "daysInterval": 1, "triggerAtHour": 2}]}}, pos=(0, 160))
w.chain("Manual Trigger", "Get Products", "Product Text", "Aggregate")
w.link("Every Night", "Get Products")
add_insert(w, "Aggregate", "products", "={{ $('Aggregate').item.json.text.join('\\n\\n') }}")
w.save("WF7_products_to_vector_store.json")

# =====================================================================
# WF8 - produce invoice document and upload to Drive
# =====================================================================
import invoice_template
invoice_template.write_preview()
GOTENBERG = "http://gotenberg:3000/forms/chromium/convert/html"   # internal docker network only

w = WF("ERPwf08InvoiceDoc", "WF8 - הפקת חשבונית PDF והעלאה לדרייב",
       "## WF8 · הפקת חשבונית PDF\nכל דקה לוקח **מסמך אחד** בסטטוס Queued, מסמן אותו Processing (אין הפקה כפולה),\n"
       "ונותן מספר רץ: המספר הגבוה שהונפק מאותו סוג + 1 (INV / INR / RCP).\n"
       "מביא את פרטי הלקוח מ-Customers וממלא את התבנית (צומת \"בניית HTML\", מקור: workflows/invoice_template.py).\n"
       "ממיר ל-PDF ב-Gotenberg (קונטיינר פנימי בשרת), מעלה ל-Google Drive ושומר קישור ב-PdfUrl. Status=Issued.\n"
       "קבלה: סכום הקבלות שהונפקו לחשבונית ≥ Total → Paid, פחות → PartiallyPaid.\n"
       "לקוח לא נמצא → Status=Error. תקלה באמצע → נשאר Processing ו-WF0 מתריע. לניסיון חוזר מחזירים ל-Queued.\n\n"
       "**צריך:** Airtable, Google Drive, שירות gotenberg ב-docker-compose.")
w.add("Every Minute", "n8n-nodes-base.scheduleTrigger", 1.2,
      {"rule": {"interval": [{"field": "minutes", "minutesInterval": 1}]}})
w.add("Get Queued Invoice", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_INV, "{Status} = 'Queued'", limit=1, sort=("Created", "asc")), cred="airtable")
Q = "$('Get Queued Invoice').first().json"
w.add("Claim", "n8n-nodes-base.airtable", 2.1, airtable_update(
    # taken off the queue at once: an overlapping run can't issue it twice, and a failure leaves it
    # in Processing (WF0 alerts) instead of blocking every invoice behind it
    T_INV, {"id": "={{ " + Q + ".id }}", "Status": "Processing"}, {"Status": "string"}), cred="airtable")
w.add("Issued Numbers", "n8n-nodes-base.airtable", 2.1, airtable_search(
    # running number per document type (INV / INR / RCP): highest number issued so far + 1.
    # Not a count - a count drops when a document is deleted and would reuse a number.
    T_INV, "=AND({InvoiceNumber} != '', "
           "{{ " + Q + ".DocType === 'Receipt' ? \"{DocType} = 'Receipt'\" : " + Q + ".DocType === 'TaxInvoiceReceipt' ? \"{DocType} = 'TaxInvoiceReceipt'\" : \"OR({DocType} = '', {DocType} = 'TaxInvoice')\" }})",
    fields=["InvoiceNumber"]), cred="airtable", alwaysOutputData=True)
w.add("Number Part", "n8n-nodes-base.set", 3.4, set_fields([
    ("n", "={{ parseInt(String($json.InvoiceNumber || '').split('-').pop(), 10) || 0 }}", "number")]))
w.add("Last Number", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "max", "field": "n"}]}, "options": {}})
w.add("Find Customer", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_CUST, "={CustomerId} = '{{ String(" + Q + ".CustomerId || '').replace(/'/g, '') }}'",
    limit=1), cred="airtable", alwaysOutputData=True)
w.add("Customer Found?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.id }}", "string", "notEmpty")]))
w.add("Mark Error", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ " + Q + ".id }}", "Status": "Error"}, {"Status": "string"}),
    pos=(w.x, 220), cred="airtable")
w.add("Stop: No Customer", "n8n-nodes-base.stopAndError", 1, {
    "errorMessage": "=הלקוח {{ " + Q + ".CustomerId }} לא נמצא בטבלת Customers. המסמך לא הופק וסומן Error. "
                    "מתקנים את CustomerId ומחזירים את הסטטוס ל-Queued."}, pos=(w.x + 240, 220))
w.add("בניית HTML", "n8n-nodes-base.code", 2, {
    "mode": "runOnceForAllItems", "language": "javaScript", "jsCode": invoice_template.JS})
w.add("Encode", "n8n-nodes-base.set", 3.4, set_fields([
    ("fileBase64", "={{ $json.html.base64Encode() }}", "string")], include_other=True))
w.add("HTML File", "n8n-nodes-base.convertToFile", 1.1, {
    "operation": "toBinary", "sourceProperty": "fileBase64", "binaryPropertyName": "data",
    "options": {"fileName": "index.html", "mimeType": "text/html"}})   # Gotenberg requires index.html
w.add("HTML to PDF", "n8n-nodes-base.httpRequest", 4.2, {
    "method": "POST", "url": GOTENBERG, "sendBody": True, "contentType": "multipart-form-data",
    "bodyParameters": {"parameters": [
        {"parameterType": "formBinaryData", "name": "files", "inputDataFieldName": "data"},
        {"parameterType": "formData", "name": "preferCssPageSize", "value": "true"},
        {"parameterType": "formData", "name": "printBackground", "value": "true"},
        {"parameterType": "formData", "name": "skipNetworkIdleEvent", "value": "false"},
        {"parameterType": "formData", "name": "marginTop", "value": "0"},
        {"parameterType": "formData", "name": "marginBottom", "value": "0"},
        {"parameterType": "formData", "name": "marginLeft", "value": "0"},
        {"parameterType": "formData", "name": "marginRight", "value": "0"}]},
    "options": {"timeout": 90000,
                "response": {"response": {"responseFormat": "file", "outputPropertyName": "data"}}}},
    retryOnFail=True, maxTries=2, waitBetweenTries=5000)
w.add("Upload to Drive", "n8n-nodes-base.googleDrive", 3, {
    "resource": "file", "operation": "upload", "name": "={{ $('בניית HTML').first().json.invoiceNumber }}.pdf",
    "driveId": rl("My Drive", "list"), "folderId": {"__rl": True, "mode": "list", "value": "root",
                                                    "cachedResultName": "/ (Root folder)"},
    "inputDataFieldName": "data", "options": {}}, cred="drive")
w.add("Save Link", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ $('Get Queued Invoice').first().json.id }}",
            "InvoiceNumber": "={{ $('בניית HTML').first().json.invoiceNumber }}",
            "PdfUrl": "=https://drive.google.com/file/d/{{ $json.id }}/view",
            # an invoice-receipt is paid on issue; a tax invoice waits for payment
            "Status": "={{ $('בניית HTML').first().json.docType === 'TaxInvoiceReceipt' ? 'Paid' : 'Issued' }}"},
    {"InvoiceNumber": "string", "PdfUrl": "string", "Status": "string"}), cred="airtable")
w.add("Receipt for Invoice?", "n8n-nodes-base.if", 2.2, if_params([
    cond("={{ $('Get Queued Invoice').first().json.DocType }}", "string", "equals", "Receipt"),
    cond("={{ $('Get Queued Invoice').first().json.RelatedInvoice }}", "string", "notEmpty")]))
w.add("Find Related Invoice", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_INV, "={InvoiceNumber} = '{{ String($('Get Queued Invoice').first().json.RelatedInvoice).replace(/'/g, '') }}'",
    limit=1), cred="airtable")
w.add("Issued Receipts", "n8n-nodes-base.airtable", 2.1, airtable_search(
    # all receipts already issued for this invoice (this one included): partial payments add up
    T_INV, "=AND({DocType} = 'Receipt', {InvoiceNumber} != '', "
           "{RelatedInvoice} = '{{ String($('Get Queued Invoice').first().json.RelatedInvoice).replace(/'/g, '') }}')",
    fields=["Amount"]), cred="airtable", alwaysOutputData=True)
w.add("Sum Paid", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "sum", "field": "Amount"}]}, "options": {}})
w.add("Fully Paid?", "n8n-nodes-base.if", 2.2, if_params([cond(
    "={{ Number($json.sum_Amount) >= Number($('Find Related Invoice').first().json.Total) - 0.01 }}", "boolean", "true")]))
w.add("Mark Invoice Paid", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ $('Find Related Invoice').first().json.id }}", "Status": "Paid"}, {"Status": "string"}), cred="airtable")
w.add("Mark Partially Paid", "n8n-nodes-base.airtable", 2.1, airtable_update(
    T_INV, {"id": "={{ $('Find Related Invoice').first().json.id }}", "Status": "PartiallyPaid"}, {"Status": "string"}),
    pos=(w.x - 240, 220), cred="airtable")
w.chain("Every Minute", "Get Queued Invoice", "Claim", "Issued Numbers", "Number Part", "Last Number",
        "Find Customer", "Customer Found?")
w.link("Customer Found?", "Mark Error", out=1)
w.chain("Mark Error", "Stop: No Customer")
w.link("Customer Found?", "בניית HTML", out=0)
w.chain("בניית HTML", "Encode", "HTML File", "HTML to PDF", "Upload to Drive", "Save Link",
        "Receipt for Invoice?", "Find Related Invoice", "Issued Receipts", "Sum Paid", "Fully Paid?")
w.link("Fully Paid?", "Mark Invoice Paid", out=0)
w.link("Fully Paid?", "Mark Partially Paid", out=1)
w.save("WF8_invoice_document_to_drive.json")

# =====================================================================
# WF9 - manager agent (Telegram bot #1)
# =====================================================================
w = WF("ERPwf09Manager01", "WF9 - סוכן המנהל (טלגרם)",
       "## WF9 · סוכן המנהל\nבוט טלגרם #1, **לבעלים בלבד**: בצומת \"Owner?\" מחליפים OWNER_CHAT_ID ב-Chat ID שלך (@userinfobot).\n"
       "הנתונים מחושבים מראש: **כל** החשבוניות, מסוכמות לפי חודש וסטטוס (Summarize + Aggregate). הסוכן רק מנסח תשובה.\n"
       "תקלה בסוכן → הודעת תקלה ו-WF0 מתריע.\n\n"
       "**צריך:** Telegram Manager, Airtable, OpenAI.")
w.add("Telegram Trigger", "n8n-nodes-base.telegramTrigger", 1.2,
      {"updates": ["message"], "additionalFields": {}}, cred="tg_manager", webhookId=uid())
w.add("Owner?", "n8n-nodes-base.if", 2.2, if_params([
    cond("={{ String($json.message.chat.id) }}", "string", "equals", OWNER_CHAT_ID)]))
w.add("Get Invoices", "n8n-nodes-base.airtable", 2.1, airtable_search(
    # receipts record payments of existing invoices - counting them too would double the revenue
    T_INV, "{DocType} != 'Receipt'", fields=["InvoiceNumber", "Total", "Status", "Created"]), cred="airtable",
    alwaysOutputData=True)
w.add("Month", "n8n-nodes-base.set", 3.4, set_fields([
    ("Month", "={{ String($json.Created || '').slice(0, 7) }}", "string")], include_other=True))
w.add("Totals by Month and Status", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "sum", "field": "Total"},
                                     {"aggregation": "count", "field": "id"}]},
    "fieldsToSplitBy": "Month,Status", "options": {}})
w.add("Aggregate", "n8n-nodes-base.aggregate", 1,
      {"aggregate": "aggregateAllItemData", "destinationFieldName": "stats", "options": {}})
agent(w, "Manager Agent",
      "=היום: {{ $now.toFormat('yyyy-MM-dd') }}\n"
      "שאלת הבעלים: {{ $('Telegram Trigger').item.json.message.text }}\n\n"
      "נתוני חשבוניות לפי חודש (Month = YYYY-MM) וסטטוס (sum_Total = סכום כולל מע\"מ, count_id = מספר חשבוניות):\n"
      "{{ JSON.stringify($json.stats) }}",
      "אתה עוזר אנליטי לבעל חנות ישראלית לציוד מגן ובטיחות בעבודה. ענה בעברית, קצר ומדויק, עם מספרים בשקלים.\n"
      "השתמש רק בנתונים שקיבלת, וסכם בעצמך חודשים וסטטוסים לפי השאלה. אם שואלים על תקופה שאין עליה נתונים – אמור זאת.\n"
      "סטטוסים: Queued = ממתינה להפקה, Processing = בהפקה, Error = ההפקה נכשלה, Issued = הופקה ולא שולמה, "
      "PartiallyPaid = שולמה חלקית, Paid = שולמה, Invalid = לא תקינה (לא נספרת).\n"
      "\"הכנסות\" = סכום Total של Issued + PartiallyPaid + Paid. \"לא שולם\" = Issued + PartiallyPaid (הופקו ולא שולמו במלואם). "
      "Queued + Processing + Error = עוד לא הופקו. אם אין נתונים – אמור זאת.",
      pos=None, onError="continueErrorOutput")
add_model(w, "Manager Agent", (1440, 220))
w.add("Reply", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $('Telegram Trigger').item.json.message.chat.id }}",
    "text": TG_TEXT, "additionalFields": {"appendAttribution": False}},
    cred="tg_manager")
w.add("Fallback Reply", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $('Telegram Trigger').item.json.message.chat.id }}",
    "text": "הסוכן לא זמין כרגע (כנראה תקלה ב-OpenAI). נסה שוב בעוד כמה דקות.",
    "additionalFields": {"appendAttribution": False}}, pos=(w.x - 240, 420), cred="tg_manager",
    onError="continueRegularOutput")
w.add("Stop: Agent Failed", "n8n-nodes-base.stopAndError", 1, {
    "errorMessage": "סוכן המנהל לא הצליח לענות. נשלחה הודעת תקלה."}, pos=(w.x, 420))
w.add("Not Allowed", "n8n-nodes-base.telegram", 1.2, {
    "chatId": "={{ $json.message.chat.id }}",
    "text": "=הבוט הזה מיועד לבעלים בלבד. (Chat ID שלך: {{ $json.message.chat.id }})",
    "additionalFields": {"appendAttribution": False}}, pos=(480, 220), cred="tg_manager")
w.chain("Telegram Trigger", "Owner?")
w.link("Owner?", "Get Invoices", out=0)
w.link("Owner?", "Not Allowed", out=1)
w.chain("Get Invoices", "Month", "Totals by Month and Status", "Aggregate", "Manager Agent")
w.link("Manager Agent", "Reply", out=0)
w.link("Manager Agent", "Fallback Reply", out=1)
w.chain("Fallback Reply", "Stop: Agent Failed")
w.save("WF9_manager_agent_bot.json")

# =====================================================================
# WF13 - app webhook (Lovable / Base44)
# =====================================================================
APP_ORIGINS = "https://tzahisegev-sys.github.io,http://localhost:8765"
LANDING_ORIGINS = "https://tzahisegev-sys.github.io,http://localhost:8766"
API = f"=https://api.airtable.com/v0/{BASE}/{{{{ encodeURIComponent($('Webhook').item.json.body.table) }}}}"
w = WF("ERPwf13AppHook01", "WF13 - Webhook לאפליקציה",
       "## WF13 · Webhook לאפליקציה\nPOST עם JSON: `{ action, table, payload }`.\n"
       "action: chat (עם message) · list · create · update (payload.id).\n"
       "טבלאות מותרות: Customers, Leads, Orders, Invoices, Products, Tasks. ה-PAT נשאר כאן ב-n8n, לא באפליקציה.\n"
       "מוגן ב-Header Auth: כל בקשה חייבת לשלוח X-ERP-Key (credential \"ERP App Key\").\n"
       "מסמכי מס: ביצירה שדות המערכת (מספר, PDF, מע\"מ, סה\"כ, סטטוס) נזרקים. בעדכון מותר רק Status, ורק במעברים:\n"
       "Error/Processing→Queued (ניסיון חוזר), Issued/PartiallyPaid→Paid, Queued/Error→Invalid. מסמך שהופק לא נערך.\n"
       "שגיאה מ-Airtable חוזרת לאפליקציה כ-ok:false עם ההודעה.\n"
       "את ה-URL ואת המפתח שומרים רק בדפדפן של בעל העסק.\n\n**צריך:** Airtable, OpenAI, ERP App Key.")
w.add("Webhook", "n8n-nodes-base.webhook", 2, {
    "httpMethod": "POST", "path": "erp", "responseMode": "responseNode", "authentication": "headerAuth",
    # browsers may call it only from the app's own pages (curl etc. still need the key)
    "options": {"allowedOrigins": APP_ORIGINS}}, webhookId=uid(), cred="app_key")
w.add("Allowed?", "n8n-nodes-base.if", 2.2, if_params([
    cond("={{ $json.body.action === 'chat' || ['Customers','Leads','Orders','Invoices','Products','Tasks'].includes($json.body.table) }}",
         "boolean", "true")]))
w.add("Route Action", "n8n-nodes-base.switch", 3.2, {
    "rules": {"values": [
        {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                        "conditions": [cond("={{ $json.body.action }}", "string", "equals", a)],
                        "combinator": "and"},
         "renameOutput": True, "outputKey": a}
        for a in ["chat", "list", "create", "update"]]},
    "looseTypeValidation": True, "options": {"fallbackOutput": "extra"}})
x0 = w.x
# business figures for the chat: the same monthly invoice totals WF9 gives the manager bot
w.add("Get Invoices", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_INV, "{DocType} != 'Receipt'", fields=["InvoiceNumber", "Total", "Status", "Created"]),
    pos=(x0, -520), cred="airtable", alwaysOutputData=True)
w.add("Month", "n8n-nodes-base.set", 3.4, set_fields([
    ("Month", "={{ String($json.Created || '').slice(0, 7) }}", "string")], include_other=True),
    pos=(x0 + 240, -520))
w.add("Totals by Month and Status", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "sum", "field": "Total"},
                                     {"aggregation": "count", "field": "id"}]},
    "fieldsToSplitBy": "Month,Status", "options": {}}, pos=(x0 + 480, -520))
w.add("Aggregate", "n8n-nodes-base.aggregate", 1,
      {"aggregate": "aggregateAllItemData", "destinationFieldName": "stats", "options": {}}, pos=(x0 + 720, -520))
agent(w, "App Chat Agent",
      "=היום: {{ $now.toFormat('yyyy-MM-dd') }}\n"
      "נתוני חשבוניות לפי חודש (Month = YYYY-MM) וסטטוס (sum_Total = סכום כולל מע\"מ, count_id = מספר חשבוניות):\n"
      "{{ JSON.stringify($json.stats || []) }}\n\n"
      "שאלת בעל העסק: {{ $('Webhook').item.json.body.message }}",
      "אתה העוזר של בעל העסק \"ציוד מגן לכל\" בתוך אפליקציית הניהול. ענה בעברית ובקצרה.\n"
      "לשאלות על הכנסות, חשבוניות ותשלומים השתמש בנתוני החשבוניות שבהודעה, וסכם בעצמך חודשים וסטטוסים לפי השאלה. "
      "\"הכנסות\" = סכום Total של Issued + PartiallyPaid + Paid. \"לא שולם\" = Issued + PartiallyPaid. "
      "Queued + Processing + Error = עוד לא הופקו; Invalid לא נספרת. אם אין נתונים על התקופה – אמור זאת.\n"
      "לשאלות על מדיניות השתמש ב-policy_search ולשאלות על מוצרים ב-products_search. אל תמציא נתונים.\n"
      "אין לך כלים לבצע פעולות או לכתוב לטבלאות – אל תציע לבצע שום פעולה (שליחת קישור, פתיחת בקשה, הזמנה) ואל תסיים בשאלה \"תרצה ש...\". ליצירה או עדכון של רשומות הפנה לטפסים באפליקציה.",
      pos=(x0, -300), onError="continueErrorOutput")
add_model(w, "App Chat Agent", (x0 - 120, -80))
add_memory(w, "App Chat Agent", "erp-app", (x0 + 80, -80))
add_kb_tools(w, "App Chat Agent", x0 + 300, -80)
w.add("Respond Chat", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { reply: $json.output } }}", "options": {}},
    pos=(x0 + 260, -300))
http_common = {"authentication": "predefinedCredentialType", "nodeCredentialType": "airtableTokenApi",
               "url": API, "options": {}}
w.add("List Records", "n8n-nodes-base.httpRequest", 4.2, dict(http_common, method="GET",
      sendQuery=True, queryParameters={"parameters": [{"name": "pageSize", "value": "100"}]},
      options={"pagination": {"pagination": {
          "parameters": {"parameters": [{"type": "qs", "name": "offset", "value": "={{ $response.body.offset }}"}]},
          "paginationCompleteWhen": "other", "completeExpression": "={{ !$response.body.offset }}",
          "limitPagesFetched": True, "maxRequests": 20, "requestInterval": 250}}}),
      pos=(x0, 0), cred="airtable")
w.add("Create Record", "n8n-nodes-base.httpRequest", 4.2, dict(http_common, method="POST",
      sendBody=True, specifyBody="json",
      jsonBody="={{ JSON.stringify({ records: [{ fields: Object.fromEntries(Object.entries($('Webhook').first().json.body.payload || {}).filter(([k]) => $('Webhook').first().json.body.table !== 'Invoices' || !['InvoiceNumber', 'PdfUrl', 'VatAmount', 'Total', 'Status'].includes(k))) }], typecast: true }) }}"),
      pos=(x0 + 720, 160), cred="airtable", onError="continueErrorOutput")
# A customer is unique by CustomerId and by email. The app computes the next CustomerId from a list it loaded
# earlier, so two overlapping saves (double click, two tabs, slow server) would create the same customer twice.
w.add("Customer?", "n8n-nodes-base.if", 2.2,
      if_params([cond("={{ $json.body.table }}", "string", "equals", "Customers")]), pos=(x0, 160))
SAME_CUSTOMER = ("={{ (() => { const p = $('Webhook').first().json.body.payload || {};"
                 " const q = s => String(s || '').split(String.fromCharCode(92)).join('').replace(/'/g, '').trim();"
                 " const id = q(p.CustomerId), em = q(p.Email).toLowerCase(); const or = [];"
                 " if (id) or.push(`{CustomerId}='${id}'`); if (em) or.push(`LOWER(TRIM({Email}))='${em}'`);"
                 " return or.length ? `OR(${or.join(',')})` : 'FALSE()'; })() }}")
w.add("Find Same Customer", "n8n-nodes-base.httpRequest", 4.2, dict(http_common, method="GET",
      sendQuery=True, queryParameters={"parameters": [{"name": "filterByFormula", "value": SAME_CUSTOMER},
                                                      {"name": "maxRecords", "value": "1"}]}),
      pos=(x0 + 240, 100), cred="airtable", onError="continueErrorOutput")
w.add("Already Exists?", "n8n-nodes-base.if", 2.2,
      if_params([cond("={{ ($json.records || []).length > 0 }}", "boolean", "true")]), pos=(x0 + 480, 100))
w.add("Respond Duplicate", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json",
    "responseBody": "={{ { ok: false, error: 'כבר קיים לקוח ' + ($json.records[0].fields.CustomerId || '') + ' (' + ($json.records[0].fields.Company || $json.records[0].fields.Name || $json.records[0].fields.Email || '') + ') עם אותו מספר לקוח או אימייל. הלקוח לא נוצר שוב.' } }}",
    "options": {"responseCode": 409}}, pos=(x0 + 720, 40))
w.add("Update Record", "n8n-nodes-base.httpRequest", 4.2, dict(http_common, method="PATCH",
      sendBody=True, specifyBody="json",
      jsonBody="={{ JSON.stringify({ records: [{ id: $('Webhook').first().json.body.payload.id, fields: Object.fromEntries(Object.entries($('Webhook').first().json.body.payload).filter(([k]) => k !== 'id')) }], typecast: true }) }}"),
      pos=(x0 + 960, 400), cred="airtable", onError="continueErrorOutput")
w.add("Invoice?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.body.table }}", "string", "equals", "Invoices")]),
      pos=(x0, 320))
w.add("Get Current", "n8n-nodes-base.httpRequest", 4.2, dict(http_common, method="GET",
      url=API + "/{{ encodeURIComponent($json.body.payload.id || 'none') }}"), pos=(x0 + 240, 260), cred="airtable",
      onError="continueErrorOutput")
INVOICE_RULES_JS = r"""// Why Code: a status-transition table for tax documents; as IF nodes it would be 6+ nodes.
// An issued document is a legal record: only its Status may change, and only along these edges.
const ALLOWED = { Queued: ['Error', 'Processing'], Paid: ['Issued', 'PartiallyPaid'], Invalid: ['Queued', 'Error'] };
const req = $('Webhook').first().json;
const p = req.body.payload || {};
const cur = ($json.fields && $json.fields.Status) || '';
const extra = Object.keys(p).filter(k => k !== 'id' && k !== 'Status');
let error = '';
if (extra.length) error = 'מסמך מס לא נערך (' + extra.join(', ') + '). לתיקון מפיקים מסמך חדש.';
else if ('Status' in p && p.Status !== cur && !(ALLOWED[p.Status] || []).includes(cur))
  error = 'אי אפשר לשנות סטטוס מ-' + (cur || 'ריק') + ' ל-' + p.Status + '.';
return [{ json: { ok: !error, error } }];"""
w.add("Invoice Rules", "n8n-nodes-base.code", 2, {"mode": "runOnceForAllItems", "language": "javaScript",
      "jsCode": INVOICE_RULES_JS}, pos=(x0 + 480, 260))
w.add("Allowed Change?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.ok }}", "boolean", "true")]),
      pos=(x0 + 720, 260))
w.add("Respond Rejected", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: $json.error } }}",
    "options": {"responseCode": 409}}, pos=(x0 + 960, 200))
w.add("Respond Airtable Error", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json",
    "responseBody": "={{ { ok: false, error: 'Airtable: ' + String(($json.error && ($json.error.description || $json.error.message)) || $json.error || 'שגיאה לא ידועה') } }}",
    "options": {"responseCode": 502}}, pos=(x0 + 1200, 560))
w.add("Respond Data", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: true, records: $input.all().flatMap(i => i.json.records || []) } }}", "options": {}},
    pos=(x0 + 260, 160))
w.add("Respond Error", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: 'unknown action or table' } }}",
    "options": {"responseCode": 400}}, pos=(x0, 500))
w.chain("Webhook", "Allowed?")
w.link("Allowed?", "Route Action", out=0)
w.link("Allowed?", "Respond Error", out=1)
w.link("Route Action", "Get Invoices", out=0)
w.chain("Get Invoices", "Month", "Totals by Month and Status", "Aggregate", "App Chat Agent")
w.link("Route Action", "List Records", out=1)
w.link("Route Action", "Customer?", out=2)
w.link("Customer?", "Find Same Customer", out=0)
w.link("Customer?", "Create Record", out=1)
w.link("Find Same Customer", "Already Exists?", out=0)
w.link("Find Same Customer", "Respond Airtable Error", out=1)
w.link("Already Exists?", "Respond Duplicate", out=0)
w.link("Already Exists?", "Create Record", out=1)
w.link("Route Action", "Invoice?", out=3)
w.link("Invoice?", "Get Current", out=0)
w.link("Invoice?", "Update Record", out=1)
w.link("Get Current", "Invoice Rules", out=0)
w.link("Get Current", "Respond Airtable Error", out=1)
w.chain("Invoice Rules", "Allowed Change?")
w.link("Allowed Change?", "Update Record", out=0)
w.link("Allowed Change?", "Respond Rejected", out=1)
w.link("Route Action", "Respond Error", out=4)
w.add("Respond Chat Error", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: 'הסוכן לא זמין כרגע, נסו שוב בעוד רגע' } }}",
    "options": {"responseCode": 503}}, pos=(x0 + 260, -140))
w.link("App Chat Agent", "Respond Chat", out=0)
w.link("App Chat Agent", "Respond Chat Error", out=1)
for n in ["List Records", "Create Record", "Update Record"]:
    w.link(n, "Respond Data")
for n in ["Create Record", "Update Record"]:
    w.link(n, "Respond Airtable Error", out=1)
w.save("WF13_app_webhook.json")

# =====================================================================
# WF14 - public lead form (landing page) -> Leads
# Public on purpose: the landing page can't hold the WF13 key. It can only *create a lead*:
# fields are trimmed and length-capped, the email is validated, and a honeypot drops bots.
# =====================================================================
def airtable_create(table, values, types):
    schema = [{"id": k, "displayName": k, "required": False, "defaultMatch": False, "canBeUsedToMatch": True,
               "display": True, "type": t, "readOnly": False, "removed": False} for k, t in types.items()]
    return {"authentication": "airtableTokenApi", "resource": "record", "operation": "create",
            "base": rl(BASE), "table": rl(table),
            "columns": {"mappingMode": "defineBelow", "value": values, "matchingColumns": [], "schema": schema},
            "options": {"typecast": True}}


w = WF("ERPwf14LeadForm1", "WF14 - טופס לידים מדף הנחיתה",
       "## WF14 · טופס לידים ציבורי\nPOST מדף הנחיתה: `{ name, email, company, phone, message, website }`.\n"
       "ציבורי בכוונה (לדף אין מפתח), אבל יודע רק **ליצור ליד**: מנקה ומגביל אורך, בודק אימייל,\n"
       "ושדה מלכודת `website` (honeypot) – אם מולא, עונים 'הצלחה' ולא שומרים.\n"
       "הגבלת קצב: יותר מ-10 לידים מהדף ב-10 דקות → 429 \"נסו שוב בעוד כמה דקות\".\n"
       "הליד נוצר בסטטוס New ומקור landing → WF2 בודק כפילות. הבעלים מקבל התראה בטלגרם,\n"
       "והליד מקבל מייל אישור הרשמה (Gmail). מייל שנכשל → WF0 מתריע, הליד כבר נשמר.\n\n"
       "**צריך:** Airtable, Telegram Manager, Gmail.")
w.add("Lead Form", "n8n-nodes-base.webhook", 2, {
    "httpMethod": "POST", "path": "lead", "responseMode": "responseNode",
    "options": {"allowedOrigins": LANDING_ORIGINS}}, webhookId=uid())
w.add("Bot?", "n8n-nodes-base.if", 2.2, if_params([
    cond("={{ String($json.body.website || '').trim() }}", "string", "notEmpty")]))
w.add("Clean Fields", "n8n-nodes-base.set", 3.4, set_fields([
    ("name", "={{ String($json.body.name || '').trim().slice(0, 100) }}", "string"),
    ("email", "={{ String($json.body.email || '').trim().toLowerCase().slice(0, 200) }}", "string"),
    ("company", "={{ String($json.body.company || '').trim().slice(0, 120) }}", "string"),
    ("phone", "={{ String($json.body.phone || '').replace(/[^0-9+\\-\\s()]/g, '').trim().slice(0, 30) }}", "string"),
    ("message", "={{ String($json.body.message || '').trim().slice(0, 2000) }}", "string")]),
    pos=(480, 120))
w.add("Valid?", "n8n-nodes-base.if", 2.2, if_params([
    cond("={{ $json.name }}", "string", "notEmpty"),
    cond("={{ $json.email }}", "string", "regex", "^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$")]),
    pos=(720, 120))
# Rate limit (global, the webhook can't see a trusted client IP): at most 10 landing leads per 10 minutes.
# Under a flood real visitors get "try again soon" too - better than thousands of fake leads and alerts.
w.add("Recent Landing Leads", "n8n-nodes-base.airtable", 2.1, airtable_search(
    T_LEADS, "AND({Source} = 'landing', IS_AFTER(CREATED_TIME(), DATEADD(NOW(), -10, 'minutes')))", fields=["Source"]),
    pos=(960, 40), cred="airtable", alwaysOutputData=True)
w.add("Count Recent", "n8n-nodes-base.summarize", 1.1, {
    "fieldsToSummarize": {"values": [{"aggregation": "count", "field": "id"}]}, "options": {}}, pos=(1200, 40))
w.add("Under Limit?", "n8n-nodes-base.if", 2.2, if_params([cond("={{ $json.count_id }}", "number", "lt", 10)]),
      pos=(1440, 40))
w.add("Respond Busy", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: 'יש עומס פניות כרגע, נסו שוב בעוד כמה דקות' } }}",
    "options": {"responseCode": 429}}, pos=(1680, 160))
C = "$('Clean Fields').first().json"
w.add("Create Lead", "n8n-nodes-base.airtable", 2.1, airtable_create(
    T_LEADS, {"Name": "={{ " + C + ".name }}", "Email": "={{ " + C + ".email }}", "Company": "={{ " + C + ".company }}",
              "Phone": "={{ " + C + ".phone }}", "Notes": "={{ " + C + ".message }}", "Status": "New", "Source": "landing"},
    {"Name": "string", "Email": "string", "Company": "string", "Phone": "string", "Notes": "string",
     "Status": "string", "Source": "string"}),
    pos=(1680, 0), cred="airtable", onError="continueErrorOutput")
w.add("Respond OK", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: true } }}", "options": {}}, pos=(1920, 0))
w.add("Notify Owner", "n8n-nodes-base.telegram", 1.2, {
    "chatId": OWNER_CHAT_ID,
    "text": "=📥 ליד חדש מדף הנחיתה\n{{ $('Clean Fields').first().json.name }}{{ $('Clean Fields').first().json.company ? ' · ' + $('Clean Fields').first().json.company : '' }}\n"
            "{{ $('Clean Fields').first().json.email }}{{ $('Clean Fields').first().json.phone ? ' · ' + $('Clean Fields').first().json.phone : '' }}"
            "{{ $('Clean Fields').first().json.message ? '\\n\\n' + $('Clean Fields').first().json.message : '' }}",
    "additionalFields": {"appendAttribution": False}},
    pos=(2160, 0), cred="tg_manager", onError="continueRegularOutput")
w.add("Respond Invalid", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: 'שם ואימייל תקין הם שדות חובה' } }}",
    "options": {"responseCode": 400}}, pos=(960, 220))
w.add("Respond Failed", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: false, error: 'השמירה נכשלה, נסו שוב בעוד רגע' } }}",
    "options": {"responseCode": 500}}, pos=(1920, 160))
w.add("Respond OK (bot)", "n8n-nodes-base.respondToWebhook", 1.1, {
    "respondWith": "json", "responseBody": "={{ { ok: true } }}", "options": {}}, pos=(480, -120))
w.chain("Lead Form", "Bot?")
w.link("Bot?", "Respond OK (bot)", out=0)
w.link("Bot?", "Clean Fields", out=1)
w.chain("Clean Fields", "Valid?")
w.link("Valid?", "Recent Landing Leads", out=0)
w.chain("Recent Landing Leads", "Count Recent", "Under Limit?")
w.link("Under Limit?", "Create Lead", out=0)
w.link("Under Limit?", "Respond Busy", out=1)
w.link("Valid?", "Respond Invalid", out=1)
w.link("Create Lead", "Respond OK", out=0)
w.link("Create Lead", "Respond Failed", out=1)
# Confirmation email to the lead. Runs after the response, so a Gmail failure never fails the form:
# it fails the execution instead and WF0 alerts the owner. The name is user input that ends up in HTML
# sent to an address the visitor chose - escape it so the form can't be used to mail links/markup.
ESC_NAME = C + ".name.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;')"
w.add("Send Confirmation", "n8n-nodes-base.gmail", 2.1, {
    "resource": "message", "operation": "send",
    "sendTo": "={{ " + C + ".email }}",
    "subject": "קיבלנו את הפרטים שלך – ERP&AI",
    "emailType": "html",
    "message": "=<div dir=\"rtl\" style=\"font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.6;color:#1f2937;max-width:560px\">"
               "<p>שלום {{ " + ESC_NAME + " }},</p>"
               "<p>תודה שנרשמת! קיבלנו את הפרטים שלך ונחזור אליך בהקדם כדי לתאם הדגמה חיה של 20 דקות "
               "של מערכת ה-ERP עם סוכני ה-AI.</p>"
               "<p>אם יש משהו שכדאי שנדע לפני השיחה, אפשר פשוט להשיב למייל הזה.</p>"
               "<p>בברכה,<br>צוות ERP&amp;AI</p>"
               "<hr style=\"border:none;border-top:1px solid #e5e7eb;margin:24px 0 12px\">"
               "<p style=\"font-size:12px;color:#6b7280\">קיבלת את המייל כי השארת פרטים בטופס באתר שלנו. "
               "אם לא את/ה השארת אותם, אפשר להתעלם ממנו.</p></div>",
    "options": {"appendAttribution": False}},
    pos=(2400, 0), cred="gmail", retryOnFail=True, maxTries=2, waitBetweenTries=5000)
w.chain("Respond OK", "Notify Owner", "Send Confirmation")
w.save("WF14_landing_lead_form.json")

# =====================================================================
# WF15 - keep-alive: free Supabase projects pause after ~a week without activity,
# and then the chat memory (WF5, WF13) fails and the bots stop answering.
# (Qdrant is touched every night by WF7.)
# =====================================================================
w = WF("ERPwf15KeepAlive", "WF15 - שמירה על השירותים ערים",
       "## WF15 · Keep-alive\nפעם ביום שאילתה קטנה ל-Supabase Postgres, כדי שהפרויקט החינמי לא יושהה\n"
       "(מושהה אחרי כשבוע בלי פעילות, ואז זיכרון הבוטים נופל). Qdrant מקבל פעילות כל לילה מ-WF7.\n"
       "כשל כאן = WF0 מתריע.\n\n**צריך:** Postgres account.")
w.add("Every Day", "n8n-nodes-base.scheduleTrigger", 1.2,
      {"rule": {"interval": [{"field": "days", "daysInterval": 1, "triggerAtHour": 7}]}})
w.add("Ping Supabase", "n8n-nodes-base.postgres", 2.5, {
    "operation": "executeQuery", "query": "SELECT count(*) AS chats FROM n8n_chat_histories", "options": {}},
    cred="postgres", retryOnFail=True, maxTries=3, waitBetweenTries=30000)
w.add("Manual Trigger", "n8n-nodes-base.manualTrigger", 1, {}, pos=(0, 160))
w.chain("Every Day", "Ping Supabase")
w.link("Manual Trigger", "Ping Supabase")
w.save("WF15_keep_alive.json")
