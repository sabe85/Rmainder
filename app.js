const menu = [
  ["dashboard", "لوحة التحكم", "⌂"],
  ["invoices", "الفواتير", "▤"],
  ["reports", "التقارير", "▥"],
  ["new_invoice", "فاتورة جديدة", "＋"],
  ["customers", "الزبائن", "♙"],
  ["payments", "استلام دفعات", "⇩"],
  ["diesel", "السولار", "◈"],
  ["repairs", "التصليحات", "⚒"],
  ["expenses", "مصاريف أخرى", "◉"],
  ["trucks", "الشاحنات", "▰"],
  ["checks", "الشيكات", "▣"],
  ["external_drivers", "السائقون الخارجيون", "♙"],
  ["employees", "الموظفين والسلف", "♟"],
];
const labels = {
  customers: "الزبائن", trucks: "الشاحنات", invoices: "الفواتير",
  payments: "الدفعات", diesel: "السولار", repairs: "التصليحات",
  expenses: "مصاريف أخرى", checks: "الشيكات",
  external_drivers: "السائقون الخارجيون", driver_payments: "دفعات السائقين",
  truck_usage_report: "تقرير الشاحنات", regions: "المناطق",
  employees: "الموظفين والسلف", employee_transactions: "حركات الموظفين",
};
const today = new Date();
const isoToday = localDate(today);
const firstOfMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-01`;
let activeFrom = firstOfMonth;
let activeTo = isoToday;
let activeInvoiceFrom = "";
let activeInvoiceTo = "";
let toastTimer;
let currentRecords = [];
let currentSection = "";
let invoiceSearchCustomers = [];
let activeEmployeeMonth = isoToday.slice(0, 7);

function localDate(value) {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}
function money(value) {
  return new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value) || 0);
}
function quantity(value) {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(Number(value) || 0);
}
function formatDate(value) {
  if (!value) return "—";
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime()) ? escapeHtml(value) : new Intl.DateTimeFormat("en-GB").format(date);
}
function toast(message, error = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.className = `toast show${error ? " error" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = "toast"; }, 3200);
}
async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  let data;
  try { data = await response.json(); } catch { throw new Error("تعذّر قراءة استجابة الخادم."); }
  if (!response.ok) throw new Error(data.error || "حدث خطأ أثناء تنفيذ الطلب.");
  return data;
}
function setNavigation(active) {
  document.getElementById("main-nav").innerHTML = menu.map(([id, title, icon]) =>
    `<a class="nav-link${id === active ? " active" : ""}" href="#${id}"><span class="nav-icon">${icon}</span>${title}</a>`
  ).join("");
}
function pageHeading(title, subtitle, action = "") {
  return `<div class="page-heading"><div><span class="eyebrow">إدارة العمليات اليومية</span><h1>${title}</h1>${subtitle ? `<p class="page-subtitle">${subtitle}</p>` : ""}</div><div class="heading-actions">${action}</div></div>`;
}
function statCard(label, value, icon, accent = "blue", foot = "") {
  return `<article class="card stat-card stat-${accent}"><span class="stat-icon">${icon}</span><span class="stat-label">${label}</span><strong class="stat-value">${value}</strong>${foot ? `<span class="stat-foot">${foot}</span>` : ""}</article>`;
}
function dateFilters(start = activeFrom, end = activeTo) {
  return `<form class="card filters" id="date-filter">
    <div class="field"><label for="filter-from">من تاريخ</label><input id="filter-from" type="date" value="${start}"></div>
    <div class="field"><label for="filter-to">إلى تاريخ</label><input id="filter-to" type="date" value="${end}"></div>
    <button class="btn btn-secondary" type="submit">تطبيق الفترة</button>
  </form>`;
}
function formField(name, title, type = "text", options = {}) {
  const required = options.required ? " required" : "";
  const wide = options.wide ? " field-wide" : "";
  const placeholder = options.placeholder ? ` placeholder="${escapeHtml(options.placeholder)}"` : "";
  const min = options.min != null ? ` min="${escapeHtml(options.min)}"` : "";
  const step = options.step != null ? ` step="${escapeHtml(options.step)}"` : "";
  const value = options.value ?? "";
  if (type === "select") {
    const values = options.values || [];
    const emptySelected = value === "" ? " selected" : "";
    return `<div class="field${wide}"><label for="field-${name}">${title}${required ? " *" : ""}</label><select id="field-${name}" name="${name}"${required}>${options.empty !== false ? `<option value=""${emptySelected}>${options.emptyLabel || "اختر…"}</option>` : ""}${values.map(option => {
      const optionValue = typeof option === "string" ? option : option.value;
      const selected = String(optionValue) === String(value) ? " selected" : "";
      const customer = typeof option === "string" || !option.customer ? "" : ` data-customer="${escapeHtml(option.customer)}"`;
      return `<option value="${escapeHtml(optionValue)}"${selected}${customer}>${escapeHtml(typeof option === "string" ? option : option.label)}</option>`;
    }).join("")}</select></div>`;
  }
  if (type === "textarea") return `<div class="field${wide}"><label for="field-${name}">${title}</label><textarea id="field-${name}" name="${name}"${placeholder}>${escapeHtml(value)}</textarea></div>`;
  return `<div class="field${wide}"><label for="field-${name}">${title}${required ? " *" : ""}</label><input id="field-${name}" name="${name}" type="${type}" value="${escapeHtml(value)}"${type === "date" && !value ? ` value="${isoToday}"` : ""}${type === "number" ? `${min || ' min="0"'}${step || ' step="0.01"'}` : ""}${placeholder}${required}></div>`;
}
function emptyState(icon, text) {
  return `<div class="empty-state"><div class="empty-icon">${icon}</div>${text}</div>`;
}
function tableCard(title, headers, rows, emptyText, actions = "") {
  if (!rows.length) return `<section class="card"><div class="card-header"><h3>${title}</h3>${actions}</div>${emptyState("▤", emptyText)}</section>`;
  return `<section class="card"><div class="card-header"><h3>${title}</h3>${actions}</div><div class="table-wrap"><table><thead><tr>${headers.map(header => `<th${header === "إجراء" ? ' class="print-action"' : ""}>${header}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div></section>`;
}
function recordActions(section, id, extra = "") {
  const edit = section === "invoices"
    ? `<button type="button" class="btn btn-secondary btn-small" data-edit-invoice="${id}">تعديل</button>`
    : `<button type="button" class="btn btn-secondary btn-small" data-edit="${section}" data-id="${id}">تعديل</button>`;
  return `<div class="table-actions">${extra}${edit}<button type="button" class="btn btn-danger btn-small" data-delete="${section}" data-id="${id}" aria-label="حذف السجل">حذف</button></div>`;
}
async function records(section, start = "", end = "") {
  const query = new URLSearchParams({ section, ...(start ? { from: start } : {}), ...(end ? { to: end } : {}) });
  return (await api(`/api/records?${query}`)).records;
}
function amountCell(value) {
  return `<strong class="money">${money(value)} ₪</strong>`;
}
function invoiceRows(data, customerDirectory = []) {
  return data.map(row => {
    const due = Math.max(0, Number(row.amount || 0) - Number(row.paid || 0));
    const customer = customerDirectory.find(item => item.name === row.customer);
    const searchText = [
      row.invoice_no, row.customer, customer?.phone, row.origin, row.destination, row.cargo,
    ].filter(Boolean).join(" ").toLocaleLowerCase();
    return `<tr data-invoice-search="${escapeHtml(searchText)}"><td>${escapeHtml(row.invoice_no || `#${row.id}`)}</td><td>${formatDate(row.date)}</td><td><strong>${escapeHtml(row.customer)}</strong></td><td>${escapeHtml(row.origin || "—")}</td><td>${escapeHtml(row.destination || "—")}</td><td>${amountCell(row.amount)}</td><td>${amountCell(row.paid)}</td><td><strong class="${due ? "text-red" : "money"}">${money(due)} ₪</strong></td><td class="print-action">${recordActions("invoices", row.id)}</td></tr>`;
  });
}
function commonActionButtons(section) {
  return `<button class="btn btn-secondary btn-small" type="button" data-export="${section}">تصدير Excel</button><button class="btn btn-secondary btn-small" type="button" data-print>طباعة / PDF</button>`;
}
async function renderDashboard() {
  const [summary, invoices] = await Promise.all([
    api(`/api/summary?from=${activeFrom}&to=${activeTo}`),
    records("invoices", activeFrom, activeTo),
  ]);
  const totals = summary.sections;
  const latest = invoices.slice(0, 5);
  const invoiceTable = tableCard(
    "أحدث الفواتير",
    ["رقم الفاتورة", "التاريخ", "الزبون", "من", "إلى", "الإجمالي", "المدفوع", "المتبقي", "إجراء"],
    invoiceRows(latest),
    "لا توجد فواتير خلال هذه الفترة. أنشئ فاتورتك الأولى للبدء.",
    `<a href="#invoices" class="btn btn-secondary btn-small">عرض الكل ←</a>`,
  );
  const shortcuts = [
    ["new_invoice", "＋", "فاتورة جديدة"],
    ["payments", "⇩", "تسجيل دفعة"],
    ["diesel", "◈", "تسجيل تعبئة سولار"],
    ["customers", "♙", "إضافة زبون"],
    ["repairs", "⚒", "سجل التصليحات"],
    ["checks", "▣", "إدارة الشيكات"],
    ["reports", "▥", "التقرير الشهري"],
    ["trucks", "▰", "إدارة الشاحنات"],
  ];
  return `<section class="card welcome-card">
      <div class="welcome-title"><span class="welcome-icon">☀</span><div><h1>أهلاً بك في وَاصِل</h1><p>نظرة واضحة على أعمال النقل والحسابات، في مكان واحد.</p></div></div>
      <span class="date-pill">${new Intl.DateTimeFormat("ar", { dateStyle: "full" }).format(today)}</span>
    </section>
    <div class="demo-banner" style="margin-top:13px">💡 هذه بيانات توضيحية للتجربة؛ يمكنك حذفها وإدخال بياناتك الحقيقية.</div>
    <div class="stats-grid">
      ${statCard("فواتير هذا الشهر", `${money(totals.invoices.total)} <small>₪</small>`, "▤", "blue", `${totals.invoices.count} فاتورة`)}
      ${statCard("المبالغ المقبوضة", `${money(totals.payments.total + summary.paid_on_invoices)} <small>₪</small>`, "⇩", "green", "دفعات ومدفوعات الفواتير")}
      ${statCard("المقبوض بالشيكات", `${money(summary.check_receipts)} <small>₪</small>`, "▣", "blue", "يستثني الشيكات الملغاة")}
      ${statCard("المتبقي على الزبائن", `${money(summary.outstanding)} <small>₪</small>`, "◷", "accent", "إجمالي ذمم الفواتير")}
      ${statCard("مصاريف التشغيل", `${money(totals.expenses.total + totals.diesel.total + totals.repairs.total + summary.external_driver_costs + summary.employee_costs)} <small>₪</small>`, "◈", "red", `رواتب مدفوعة ${money(summary.employee_costs)} ₪ · سائقون خارجيون وسولار وصيانة ومصاريف أخرى`)}
      ${statCard("عدد الزبائن", summary.customers, "♙", "blue", "حساب مسجل")}
      ${statCard("مصاريف السولار", `${money(totals.diesel.total)} <small>₪</small>`, "◈", "accent", `${totals.diesel.count} عملية تعبئة`)}
      ${statCard("التصليحات", `${money(totals.repairs.total)} <small>₪</small>`, "⚒", "red", `${totals.repairs.count} عملية صيانة`)}
      ${statCard("المصاريف الأخرى", `${money(totals.expenses.total)} <small>₪</small>`, "◉", "green", "خلال هذا الشهر")}
    </div>
    <div class="dashboard-grid">
      ${invoiceTable}
      <section class="card"><div class="card-header"><div><h3>اختصارات سريعة</h3><p>الوصول السريع للمهام اليومية</p></div></div><div class="quick-grid">${shortcuts.map(([href, icon, title]) => `<a class="quick-link" href="#${href}"><span class="quick-icon">${icon}</span>${title}</a>`).join("")}</div></section>
    </div><p class="footer-note">واصل · نظام مبسّط لإدارة عمليات النقل والحسابات</p>`;
}

async function renderInvoices() {
  const [data, customers] = await Promise.all([
    records("invoices", activeInvoiceFrom, activeInvoiceTo),
    records("customers"),
  ]);
  currentRecords = data;
  currentSection = "invoices";
  invoiceSearchCustomers = customers;
  const total = data.reduce((sum, item) => sum + Number(item.amount || 0), 0);
  const paid = data.reduce((sum, item) => sum + Number(item.paid || 0), 0);
  const due = total - paid;
  const searchForm = `<form class="card filters invoice-search" id="invoice-search-form"><div class="field"><label for="invoice-search-input">ابحث برقم الفاتورة أو اسم الزبون أو الهاتف أو المسار</label><input id="invoice-search-input" type="search" placeholder="مثال: 1544 أو شركة النور…" autocomplete="off"></div><span class="hint" id="invoice-search-count"></span></form>`;
  return `${pageHeading("الفواتير", "تابع فواتير النقل والمبالغ المستحقة.", `<a class="btn btn-primary" href="#new_invoice">＋ فاتورة جديدة</a>`)}
    <div class="stats-grid">
      ${statCard("عدد الفواتير", data.length, "▤", "blue")}
      ${statCard("إجمالي الفواتير", `${money(total)} <small>₪</small>`, "◷", "accent")}
      ${statCard("المقبوض من الفواتير", `${money(paid)} <small>₪</small>`, "⇩", "green")}
      ${statCard("المتبقي (دين)", `${money(due)} <small>₪</small>`, "!", "red")}
    </div>
    ${dateFilters(activeInvoiceFrom, activeInvoiceTo)}
    ${searchForm}
    ${tableCard("النتائج", ["رقم الفاتورة", "التاريخ", "الزبون", "من", "إلى", "الإجمالي", "المدفوع", "المتبقي", "إجراء"], invoiceRows(data, customers), "لا توجد فواتير في الفترة المحددة.", commonActionButtons("invoices"))}
    <div id="customer-report-container"></div>`;
}

async function renderInvoiceForm() {
  const [customers, trucks, invoices, regions, registeredDrivers, employees] = await Promise.all([
    records("customers"),
    records("trucks"),
    records("invoices"),
    records("regions"),
    records("external_drivers"),
    records("employees"),
  ]);
  const customerNames = customers.map(row => row.name);
  const truckNames = trucks.map(row => row.name);
  const externalDriverNames = registeredDrivers.map(row => row.name);
  const employeeNames = employees.map(row => row.name);
  const editId = new URLSearchParams(location.hash.split("?")[1] || "").get("id");
  const editingInvoice = invoices.find(row => String(row.id) === editId);
  const regionNames = [...new Set([
    ...regions.map(row => row.name),
    editingInvoice?.origin,
    editingInvoice?.destination,
  ].filter(Boolean))];
  const isEditing = Boolean(editId);
  return `${pageHeading(isEditing ? "تعديل الفاتورة" : "إنشاء فاتورة جديدة", "أدخل تفاصيل الرحلة، وستُحسب القيمة تلقائياً.", "")}
    <div class="invoice-layout">
      <form class="card form-card" id="invoice-form">
        <div class="content-stack">
          <section><h3>الزبون والرحلة</h3><div class="form-grid">
            ${formField("customer", "الزبون", "select", { values: customerNames, required: true })}
            ${formField("date", "تاريخ الفاتورة", "date", { value: isoToday, required: true })}
            ${formField("truck", "الشاحنة", "select", { values: truckNames })}
            ${formField("internal_employee", "اسم الموظف (سائق الشركة)", "select", { values: employeeNames, emptyLabel: employeeNames.length ? "اختر موظفاً" : "أضف موظفاً من شاشة الموظفين" })}
            ${formField("invoice_no", "رقم الفاتورة", "text", { placeholder: "يُنشأ تلقائياً إذا تركته فارغاً" })}
            ${formField("origin", "من وين", "select", { values: regionNames, emptyLabel: regionNames.length ? "اختر منطقة الانطلاق" : "أضف المناطق من شاشة الزبائن" })}
            ${formField("destination", "لوين", "select", { values: regionNames, emptyLabel: regionNames.length ? "اختر منطقة الوصول" : "أضف المناطق من شاشة الزبائن" })}
            ${formField("cargo", "نوع البضاعة", "text", { placeholder: "مثال: مواد بناء" })}
            <label class="option-toggle field-wide"><input id="container-enabled" type="checkbox" name="container_enabled" value="yes" data-toggle-panel="container-panel"><span>النقلة حاوية (كونتينر)</span></label>
            <div class="conditional-panel field-wide form-grid" id="container-panel" hidden>
              ${formField("container", "رقم الحاوية (اختياري)", "text", { wide: true, placeholder: "MSCU1234567, TGHU7654321" })}
              ${formField("container_size", "حجم الحاوية", "select", { values: ["20 قدم", "40 قدم", "20X20"], required: true })}
              <p class="hint field-wide">إذا كان لديك أكثر من حاوية، افصل بين الأرقام بفاصلة.</p>
            </div>
            <label class="option-toggle field-wide"><input type="checkbox" name="external_driver_enabled" value="yes" data-toggle-panel="external-driver-panel"><span>تكليف سائق خارجي (موظف مؤقت)</span></label>
            <div class="conditional-panel field-wide form-grid" id="external-driver-panel" hidden>
              ${formField("external_driver", "اسم السائق الخارجي", "select", { values: externalDriverNames, required: true, emptyLabel: externalDriverNames.length ? "اختر سائقاً مسجلاً" : "سجّل السائق من شاشة السائقين الخارجيين" })}
              ${formField("external_driver_rate", "أجرة السائق لكل نقلة (₪)", "number", { required: true })}
              ${formField("external_driver_paid", "دفعة للسائق الآن (₪)", "number", { value: 0 })}
              <p class="hint field-wide">اختر سائقاً مسجلاً من القائمة. الدفعة الآن تخصم من رصيد السائق ولا تُنقص قيمة فاتورة الزبون.</p>
            </div>
            <label class="option-toggle field-wide"><input type="checkbox" name="security_enabled" value="yes" data-toggle-panel="security-panel"><span>إضافة فحوص أمنية</span></label>
            <div class="conditional-panel field-wide form-grid" id="security-panel" hidden>
              ${formField("security_checks_per_trip", "عدد الفحوص الأمنية لكل نقلة", "number", { required: true, min: 1, step: 1 })}
              ${formField("security_rate", "تكلفة الفحص الأمني الواحد (₪)", "number", { required: true })}
              <p class="hint field-wide">يُحسب العدد والتكلفة تلقائيًا بحسب عدد النقلات.</p>
            </div>
          </div></section>
          <section><h3>تفاصيل الحساب</h3><div class="form-grid">
            ${formField("qty", "عدد النقلات", "number", { required: true, value: 1 })}
            ${formField("unit_price", "سعر النقلة (₪)", "number", { required: true, value: 0 })}
            ${formField("discount", "خصم (₪)", "number", { value: 0 })}
            <label class="option-toggle field-wide"><input type="checkbox" name="payment_enabled" value="yes" data-toggle-panel="invoice-payment-panel"><span>تسجيل دفعة الآن</span></label>
            <div class="conditional-panel field-wide form-grid" id="invoice-payment-panel" hidden>
              ${formField("payment_method", "طريقة الدفع", "select", { values: ["نقداً", "شيك", "نقداً وشيك"], value: "نقداً", empty: false })}
              ${formField("paid", "المبلغ المدفوع (₪)", "number", { value: 0 })}
              <div class="conditional-panel field-wide form-grid" id="invoice-mixed-payment-panel" hidden>
                ${formField("cash_paid", "المبلغ النقدي (₪)", "number", { value: 0 })}
                ${formField("check_paid", "مبلغ الشيك (₪)", "number", { value: 0 })}
              </div>
              <div class="conditional-panel field-wide form-grid" id="invoice-check-panel" hidden>
                ${formField("check_no", "رقم الشيك", "text", { required: true })}
                ${formField("check_due_date", "تاريخ استحقاق الشيك", "date")}
                ${formField("check_status", "حالة الشيك", "select", { values: ["معلق", "مصروف", "ملغي"], value: "معلق", empty: false })}
                ${formField("check_note", "ملاحظات الشيك", "textarea", { wide: true })}
                <p class="hint field-wide">سيُسجّل الشيك تلقائياً في قائمة الشيكات بقيمة مبلغ الشيك.</p>
              </div>
            </div>
            ${formField("note", "ملاحظات", "textarea", { wide: true, placeholder: "أي تفاصيل إضافية عن الفاتورة…" })}
          </div></section>
          <div class="button-row"><button class="btn btn-primary" type="submit">حفظ الفاتورة</button><a class="btn btn-secondary" href="#invoices">إلغاء</a></div>
        </div>
      </form>
      <aside class="card invoice-total"><h3>ملخص الفاتورة</h3>
        <div class="total-row"><span>عدد النقلات</span><strong id="calc-qty">1</strong></div>
        <div class="total-row"><span>أجرة النقل</span><strong id="calc-subtotal">0.00 ₪</strong></div>
        <div class="total-row" id="calc-driver-row" hidden><span>أجرة السائق الخارجي</span><strong id="calc-driver">0.00 ₪</strong></div>
        <div class="total-row" id="calc-security-row" hidden><span id="calc-security-label">الفحوص الأمنية</span><strong id="calc-security">0.00 ₪</strong></div>
        <div class="total-row" id="calc-driver-paid-row" hidden><span>دفعة السائق الآن</span><strong id="calc-driver-paid">0.00 ₪</strong></div>
        <div class="total-row" id="calc-driver-balance-row" hidden><span>المتبقي للسائق</span><strong id="calc-driver-balance">0.00 ₪</strong></div>
        <div class="total-row"><span>الخصم</span><strong id="calc-discount">0.00 ₪</strong></div>
        <div class="total-row final"><span>صافي الفاتورة</span><strong id="calc-total">0.00 ₪</strong></div>
        <p class="hint">يمكن تسجيل دفعة أولى عند إنشاء الفاتورة.</p>
      </aside>
    </div>`;
}

const sectionConfigs = {
  customers: {
    icon: "♙", subtitle: "أدر حسابات زبائنك وتابع أرصدتهم.", formTitle: "إضافة زبون جديد",
    fields: [["name", "اسم الزبون", "text", true], ["phone", "رقم الهاتف", "tel"], ["city", "المدينة", "text"], ["notes", "ملاحظات", "textarea", false, true]],
    headers: ["اسم الزبون", "الهاتف", "المدينة", "من", "إلى", "عدد الفواتير", "المتبقي", "إجراء"],
    cells: (row, all) => {
      const inv = all.invoices.filter(item => item.customer === row.name);
      const latestInvoice = inv[0];
      const balance = inv.reduce((sum, item) => sum + Number(item.amount || 0) - Number(item.paid || 0), 0);
      return `<td><strong>${escapeHtml(row.name)}</strong></td><td>${escapeHtml(row.phone || "—")}</td><td>${escapeHtml(row.city || "—")}</td><td>${escapeHtml(latestInvoice?.origin || "—")}</td><td>${escapeHtml(latestInvoice?.destination || "—")}</td><td>${inv.length}</td><td>${amountCell(balance)}</td>`;
    },
  },
  trucks: {
    icon: "▰", subtitle: "أضف مركباتك واربطها بالفواتير وسجلات التشغيل.", formTitle: "إضافة شاحنة",
    fields: [["name", "اسم الشاحنة", "text", true], ["plate", "رقم اللوحة", "text"], ["notes", "ملاحظات", "textarea", false, true]],
    headers: ["اسم الشاحنة", "رقم اللوحة", "ملاحظات", "إجراء"],
    cells: row => `<td><strong>${escapeHtml(row.name)}</strong></td><td>${escapeHtml(row.plate || "—")}</td><td>${escapeHtml(row.notes || "—")}</td>`,
  },
  payments: {
    icon: "⇩", subtitle: "سجّل دفعات الزبائن واربطها برقم الفاتورة.", formTitle: "تسجيل دفعة جديدة",
    fields: [["date", "تاريخ الدفعة", "date", true], ["customer", "الزبون", "customer", true], ["invoice_no", "رقم الفاتورة (اختياري)", "select"], ["amount", "المبلغ (₪)", "number", true], ["method", "طريقة الدفع", "select", false, false, ["نقداً", "شيك", "حوالة"]], ["note", "ملاحظة", "textarea", false, true]],
    headers: ["التاريخ", "الزبون", "رقم الفاتورة", "المبلغ", "طريقة الدفع", "ملاحظة", "إجراء"],
    cells: row => `<td>${formatDate(row.date)}</td><td><strong>${escapeHtml(row.customer)}</strong></td><td>${escapeHtml(row.invoice_no || "—")}</td><td>${amountCell(row.amount)}</td><td>${escapeHtml(row.method || "—")}</td><td>${escapeHtml(row.note || "—")}</td>`,
  },
  diesel: {
    icon: "◈", subtitle: "تابع تعبئة الوقود والكميات والتكلفة لكل شاحنة.", formTitle: "تسجيل تعبئة جديدة",
    fields: [["date", "التاريخ", "date", true], ["truck", "الشاحنة", "truck"], ["liters", "كمية اللترات", "number", true], ["unit_price", "سعر اللتر (₪)", "number", true], ["station", "المحطة", "text"], ["method", "طريقة الدفع", "select", false, false, ["نقداً", "شيك", "بطاقة"]], ["note", "ملاحظات", "textarea", false, true]],
    headers: ["التاريخ", "الشاحنة", "المحطة", "اللترات", "سعر اللتر", "الإجمالي", "إجراء"],
    cells: row => `<td>${formatDate(row.date)}</td><td>${escapeHtml(row.truck || "—")}</td><td>${escapeHtml(row.station || "—")}</td><td>${money(row.liters)} لتر</td><td>${money(row.unit_price)} ₪</td><td>${amountCell(row.amount)}</td>`,
  },
  repairs: {
    icon: "⚒", subtitle: "احتفظ بسجل الصيانة والإصلاحات وتكاليفها.", formTitle: "تسجيل تصليح جديد",
    fields: [["date", "التاريخ", "date", true], ["truck", "الشاحنة", "truck"], ["category", "نوع التصليح", "text", true], ["amount", "التكلفة (₪)", "number", true], ["note", "ملاحظات", "textarea", false, true]],
    headers: ["التاريخ", "الشاحنة", "نوع التصليح", "التكلفة", "ملاحظات", "إجراء"],
    cells: row => `<td>${formatDate(row.date)}</td><td>${escapeHtml(row.truck || "—")}</td><td>${escapeHtml(row.category)}</td><td>${amountCell(row.amount)}</td><td>${escapeHtml(row.note || "—")}</td>`,
  },
  expenses: {
    icon: "◉", subtitle: "سجّل المصاريف اليومية والمبالغ المدفوعة.", formTitle: "تسجيل مصروف",
    fields: [["date", "التاريخ", "date", true], ["category", "على شو صرفت", "text", true], ["amount", "المبلغ (₪)", "number", true], ["method", "طريقة الدفع", "select", false, false, ["نقداً", "شيك", "حوالة"]], ["note", "ملاحظات", "textarea", false, true]],
    headers: ["التاريخ", "نوع المصروف", "طريقة الدفع", "المبلغ", "ملاحظات", "إجراء"],
    cells: row => `<td>${formatDate(row.date)}</td><td><strong>${escapeHtml(row.category)}</strong></td><td>${escapeHtml(row.method || "—")}</td><td>${amountCell(row.amount)}</td><td>${escapeHtml(row.note || "—")}</td>`,
  },
  checks: {
    icon: "▣", subtitle: "تابع الشيكات المستلمة ومواعيد استحقاقها.", formTitle: "تسجيل شيك",
    fields: [["date", "تاريخ الاستلام", "date", true], ["customer", "الزبون", "customer", true], ["check_no", "رقم الشيك", "text", true], ["due_date", "تاريخ الاستحقاق", "date"], ["amount", "قيمة الشيك (₪)", "number", true], ["status", "الحالة", "select", false, false, ["معلق", "مصروف", "ملغي"]], ["note", "ملاحظات", "textarea", false, true]],
    headers: ["تاريخ الاستلام", "الزبون", "رقم الشيك", "رقم الفاتورة", "الاستحقاق", "المبلغ", "الحالة", "إجراء"],
    cells: row => `<td>${formatDate(row.date)}</td><td><strong>${escapeHtml(row.customer)}</strong></td><td>${escapeHtml(row.check_no)}</td><td>${escapeHtml(row.invoice_no || "—")}</td><td>${formatDate(row.due_date)}</td><td>${amountCell(row.amount)}</td><td><span class="badge ${row.status === "معلق" ? "badge-warning" : ""}">${escapeHtml(row.status || "معلق")}</span></td>`,
  },
};

async function renderSection(section) {
  const isReferenceList = section === "customers" || section === "trucks";
  const [data, customers, trucks, relatedRecords, truckReport, regions] = await Promise.all([
    records(section, isReferenceList ? "" : activeFrom, isReferenceList ? "" : activeTo),
    records("customers"),
    records("trucks"),
    section === "customers" || section === "payments" ? records("invoices") : Promise.resolve([]),
    section === "diesel"
      ? api(`/api/truck-usage-report?from=${encodeURIComponent(activeFrom)}&to=${encodeURIComponent(activeTo)}`)
        .then(response => response.report)
      : Promise.resolve(null),
    section === "customers" ? records("regions") : Promise.resolve([]),
  ]);
  const invoices = section === "customers" ? relatedRecords : [];
  currentRecords = data;
  currentSection = section;
  const config = sectionConfigs[section];
  const amountTotal = data.reduce((sum, item) => sum + Number(item.amount || 0), 0);
  const formFields = config.fields.map(([name, title, type, required, wide, values]) => {
    const opts = { required: Boolean(required), wide: Boolean(wide), value: type === "date" ? isoToday : "" };
    if (type === "customer") return formField(name, title, "select", { ...opts, values: customers.map(row => row.name), emptyLabel: "اختر زبوناً" });
    if (type === "truck") return formField(name, title, "select", { ...opts, values: trucks.map(row => row.name) });
    if (section === "payments" && name === "invoice_no") {
      const options = relatedRecords.map(row => ({
        value: row.invoice_no,
        customer: row.customer,
        label: `#${row.invoice_no} · ${row.customer} · متبقي ${money(Math.max(0, row.amount - row.paid))} ₪`,
      }));
      return formField(name, title, "select", { ...opts, values: options, emptyLabel: "دفعة غير مرتبطة بفاتورة" });
    }
    if (section === "payments" && name === "method") {
      return `${formField(name, title, "select", { ...opts, values: values || [], value: "نقداً", empty: false })}
        <div class="conditional-panel field-wide form-grid" id="payment-check-panel" hidden>
          ${formField("check_no", "رقم الشيك", "text", { required: true })}
          ${formField("check_due_date", "تاريخ استحقاق الشيك", "date")}
          ${formField("check_status", "حالة الشيك", "select", { values: ["معلق", "مصروف", "ملغي"], value: "معلق", empty: false })}
          ${formField("check_note", "ملاحظات الشيك", "textarea", { wide: true })}
          <p class="hint field-wide">سيُسجّل الشيك تلقائياً في قائمة الشيكات بقيمة الدفعة.</p>
        </div>`;
    }
    if (type === "select") return formField(name, title, "select", { ...opts, values: values || [] });
    return formField(name, title, type, opts);
  }).join("");
  const tableRows = data.map(row => {
    const reportButton = section === "customers"
      ? `<button type="button" class="btn btn-secondary btn-small" data-customer-report="${escapeHtml(row.name)}">التقرير</button>`
      : "";
    const truckSearch = section === "trucks"
      ? ` data-truck-search="${escapeHtml(`${row.name} ${row.plate || ""}`.toLocaleLowerCase())}" data-truck-registry="true"`
      : "";
    const rowAttributes = section === "customers" ? ' data-customer-registry="true"' : truckSearch;
    return `<tr${rowAttributes}>${config.cells(row, { invoices })}<td class="print-action">${recordActions(section, row.id, reportButton)}</td></tr>`;
  });
  const headingAction = `<button type="button" class="btn btn-secondary btn-small" data-export="${section}">تصدير Excel</button><button type="button" class="btn btn-secondary btn-small" data-print>طباعة / PDF</button>`;
  const customerSearch = section === "customers"
    ? `<form class="card filters customer-search" id="customer-search-form"><div class="field"><label for="customer-search-input">ابحث عن زبون بالاسم أو الهاتف</label><input id="customer-search-input" type="search" placeholder="اكتب اسم الزبون أو رقم الهاتف…" autocomplete="off"></div><span class="hint" id="customer-search-count"></span></form>`
    : "";
  const truckSearch = section === "trucks"
    ? `<form class="card filters" id="truck-search-form"><div class="field"><label for="truck-search-input">ابحث عن الشاحنة بالاسم / النوع أو رقم اللوحة</label><input id="truck-search-input" type="search" placeholder="اكتب اسم الشاحنة أو نوعها أو رقم اللوحة…" autocomplete="off"></div><span class="hint" id="truck-search-count"></span></form>`
    : "";
  const reportContainer = section === "customers" ? `<div id="customer-report-container"></div>` : "";
  const regionManagement = section === "customers"
    ? `<section class="content-stack">
        <form class="card form-card" id="region-form" data-section="regions">
          <h3>إدارة المناطق</h3><p class="page-subtitle">أضف المناطق لتظهر كخيارات «من» و«إلى» عند إنشاء الفواتير.</p>
          <div class="form-grid">${formField("name", "اسم المنطقة", "text", { required: true })}</div>
          <div class="button-row"><button class="btn btn-primary" type="submit">حفظ المنطقة</button></div>
        </form>
        ${tableCard("المناطق المسجلة", ["اسم المنطقة", "إجراء"], regions.map(row =>
          `<tr><td><strong>${escapeHtml(row.name)}</strong></td><td class="print-action">${recordActions("regions", row.id)}</td></tr>`
        ), "لا توجد مناطق مسجلة. أضف المناطق التي تستخدمها في مسارات النقل.")}
      </section>`
    : "";
  return `${pageHeading(config.subtitle.replace(/^.+$/, labels[section]), config.subtitle, "")}
    <div class="stats-grid">${statCard(`إجمالي ${labels[section]}`, section === "customers" || section === "trucks" ? data.length : `${money(amountTotal)} <small>₪</small>`, config.icon, "accent")}
      ${statCard("عدد السجلات", data.length, "▤", "blue")}
      ${statCard("سجلات الفترة", data.length, "◷", "green")}
      ${statCard("متوسط السجل", data.length && section !== "customers" && section !== "trucks" ? `${money(amountTotal / data.length)} <small>₪</small>` : "—", "↗", "blue")}
    </div>
    ${isReferenceList ? "" : dateFilters()}
    ${customerSearch}
    ${truckSearch}
    <div class="content-stack">
      <form class="card form-card" id="record-form" data-section="${section}">
        <h3>${config.formTitle}</h3><p class="page-subtitle">الحقول المعلّمة بنجمة مطلوبة.</p>
        <div class="form-grid">${formFields}</div>
        <div class="button-row"><button class="btn btn-primary" type="submit">حفظ ${labels[section]}</button></div>
      </form>
      ${tableCard("السجل · " + data.length, config.headers, tableRows, `لا توجد ${labels[section]} خلال هذه الفترة. أضف سجلاً جديداً للبدء.`, headingAction)}
      ${regionManagement}
      ${truckReport ? truckUsageReportMarkup(truckReport, trucks) : ""}
    </div>
    ${reportContainer}`;
}

function customerReportMarkup(report) {
  const { customer, invoices, payments } = report;
  const balanceLabel = report.outstanding < 0 ? "رصيد لصالح الزبون" : "المتبقي على الزبون";
  const balanceAmount = Math.abs(report.outstanding);
  const invoiceRows = invoices.map(invoice => {
    const due = Math.max(0, Number(invoice.amount || 0) - Number(invoice.paid || 0));
    const securityEnabled = invoice.security_enabled === "yes";
    const securityChecks = securityEnabled
      ? quantity(Number(invoice.qty || 0) * Number(invoice.security_checks_per_trip || 0))
      : "0";
    const containerSize = invoice.container_enabled === "yes"
      ? (invoice.container_size || "—")
      : "—";
    const containerNumber = invoice.container_enabled === "yes"
      ? (invoice.container || "—")
      : "—";
    return `<tr><td>${escapeHtml(invoice.invoice_no || `#${invoice.id}`)}</td><td>${formatDate(invoice.date)}</td><td>${escapeHtml(invoice.origin || "—")} ← ${escapeHtml(invoice.destination || "—")}</td><td>${quantity(invoice.qty)}</td><td>${escapeHtml(containerSize)}</td><td>${securityEnabled ? "نعم" : "لا"}</td><td>${securityChecks}</td><td>${escapeHtml(containerNumber)}</td><td>${escapeHtml(invoice.note || "—")}</td><td>${amountCell(invoice.amount)}</td><td>${amountCell(invoice.paid)}</td><td><strong class="${due ? "text-red" : "money"}">${money(due)} ₪</strong></td></tr>`;
  });
  const paymentRows = payments.map(payment =>
    `<tr><td>${formatDate(payment.date)}</td><td>${escapeHtml(payment.invoice_no || "دفعة غير مرتبطة")}</td><td>${escapeHtml(payment.method || "—")}</td><td>${amountCell(payment.amount)}</td><td>${escapeHtml(payment.note || "—")}</td></tr>`
  );
  return `<section class="card customer-report">
    <div class="card-header report-heading">
      <div><span class="eyebrow">كشف حساب الزبون</span><h2>${escapeHtml(customer.name)}</h2><p>${escapeHtml(customer.phone || "دون رقم هاتف")} · ${escapeHtml(customer.city || "دون مدينة")}</p></div>
      <div class="heading-actions"><button type="button" class="btn btn-primary" data-print-customer>طباعة التقرير</button><button type="button" class="btn btn-secondary" data-close-customer-report>إغلاق</button></div>
    </div>
    <div class="stats-grid report-stats">
      ${statCard("إجمالي الفواتير", `${money(report.invoice_total)} <small>₪</small>`, "▤", "blue", `${invoices.length} فاتورة`)}
      ${statCard("إجمالي المدفوع", `${money(report.paid_total)} <small>₪</small>`, "⇩", "green", "يشمل الدفعات المسجلة")}
      ${statCard(balanceLabel, `${money(balanceAmount)} <small>₪</small>`, report.outstanding < 0 ? "✓" : "◷", report.outstanding < 0 ? "green" : "red", report.unapplied_payments ? `منها ${money(report.unapplied_payments)} ₪ دفعات غير مرتبطة` : "الرصيد حتى اليوم")}
      ${statCard("عدد الدفعات", payments.length, "↙", "accent", "دفعة مسجلة")}
    </div>
    ${tableCard("فواتير الزبون", ["رقم الفاتورة", "التاريخ", "المسار", "عدد النقلات", "حجم الحاوية", "الفحص الأمني", "عدد الفحوصات الأمنية", "رقم الحاوية", "ملاحظات", "الإجمالي", "المدفوع", "المتبقي"], invoiceRows, "لا توجد فواتير مسجلة لهذا الزبون.")}
    <div class="report-payments">${tableCard("الدفعات المستلمة", ["التاريخ", "رقم الفاتورة", "طريقة الدفع", "المبلغ", "ملاحظة"], paymentRows, "لا توجد دفعات مسجلة لهذا الزبون.")}</div>
  </section>`;
}

function printCustomerReport() {
  document.body.classList.add("print-customer-report");
  const cleanup = () => document.body.classList.remove("print-customer-report");
  window.addEventListener("afterprint", cleanup, { once: true });
  window.print();
  setTimeout(cleanup, 1000);
}
async function showCustomerReport(customerName, printAfterLoad = false) {
  const container = document.getElementById("customer-report-container");
  if (!container) return;
  container.innerHTML = `<section class="card loading">جارٍ إعداد كشف حساب الزبون…</section>`;
  try {
    const query = new URLSearchParams({ customer: customerName });
    const { report } = await api(`/api/customer-report?${query}`);
    container.innerHTML = customerReportMarkup(report);
    container.scrollIntoView({ behavior: "smooth", block: "start" });
    container.querySelector("[data-print-customer]").addEventListener("click", () => {
      printCustomerReport();
    });
    container.querySelector("[data-close-customer-report]").addEventListener("click", () => {
      container.innerHTML = "";
    });
    if (printAfterLoad) printCustomerReport();
  } catch (error) {
    container.innerHTML = "";
    toast(error.message, true);
  }
}

function externalDriverReportMarkup(report) {
  const invoiceRows = report.drivers.flatMap(driver => driver.invoices.map(invoice =>
    `<tr><td><strong>${escapeHtml(driver.name)}</strong></td><td>${escapeHtml(invoice.invoice_no || "—")}</td><td>${formatDate(invoice.date)}</td><td>${escapeHtml(invoice.customer || "—")}</td><td>${escapeHtml(invoice.origin || "—")}</td><td>${escapeHtml(invoice.destination || "—")}</td><td>${quantity(invoice.qty)}</td><td>${amountCell(invoice.driver_cost)}</td><td>${quantity(invoice.security_checks)}</td><td>${amountCell(invoice.security_cost)}</td><td>${amountCell(invoice.total_cost)}</td></tr>`
  ));
  const driverRows = report.drivers.map(driver =>
    `<tr><td><strong>${escapeHtml(driver.name)}</strong></td><td>${driver.invoice_count}</td><td>${quantity(driver.trips)}</td><td>${amountCell(driver.driver_cost)}</td><td>${quantity(driver.security_checks)}</td><td>${amountCell(driver.security_cost)}</td><td>${amountCell(driver.total_cost)}</td></tr>`
  );
  return `<div class="content-stack">
    <section class="card">
      <div class="card-header"><div><h3>تقرير السائقين الخارجيين</h3><p>تفصيل النقلات وأجرة السائق والفحوص الأمنية للفترة المحددة</p></div><a class="btn btn-secondary btn-small" href="#external_drivers">حسابات ودفعات السائقين</a></div>
      <div class="stats-grid">
        ${statCard("السائقون الخارجيون", report.drivers.length, "♙", "blue")}
        ${statCard("عدد النقلات", quantity(report.trips), "▤", "accent")}
        ${statCard("تكاليفهم الإجمالية", `${money(report.total_cost)} <small>₪</small>`, "◉", "red")}
      </div>
    </section>
    ${tableCard("ملخص كل سائق", ["السائق المؤقت", "الفواتير", "النقلات", "أجرة السائق", "الفحوص الأمنية", "تكلفة الفحوص", "إجمالي التكلفة"], driverRows, "لا توجد فواتير لسائقين خارجيين في هذه الفترة.")}
    ${tableCard("تفاصيل النقلات", ["السائق", "رقم الفاتورة", "التاريخ", "الزبون", "من", "إلى", "النقلات", "أجرة السائق", "الفحوص الأمنية", "تكلفة الفحوص", "إجمالي التكلفة"], invoiceRows, "ستظهر تفاصيل النقلات هنا عند تسجيل سائق خارجي على فاتورة.")}
  </div>`;
}

function truckUsageReportMarkup(report, truckRecords = []) {
  const platesByName = new Map(truckRecords.map(truck => [truck.name, truck.plate || ""]));
  const truckRows = report.trucks.map(truck => {
    const dates = truck.fuel_dates.map(formatDate).join("، ") || "—";
    const stations = truck.fuel_stations.join("، ") || "—";
    return `<tr><td><strong>${escapeHtml(truck.name)}</strong></td><td>${escapeHtml(platesByName.get(truck.name) || "—")}</td><td>${escapeHtml(dates)}</td><td>${escapeHtml(stations)}</td><td>${quantity(truck.diesel_liters)} لتر</td><td>${truck.refuel_count}</td><td>${amountCell(truck.diesel_cost)}</td><td>${truck.repair_count}</td><td>${amountCell(truck.maintenance_cost)}</td><td>${amountCell(truck.total_cost)}</td></tr>`;
  });
  return `<section class="card">
      <div class="card-header"><div><h3>استهلاك ومصاريف كل شاحنة</h3><p>لترات السولار وتكاليف التعبئة والصيانة للفترة المحددة</p></div><button type="button" class="btn btn-secondary btn-small" data-export="truck_usage_report">تصدير التقرير</button></div>
      <div class="stats-grid">
        ${statCard("استهلاك السولار", `${quantity(report.diesel_liters)} <small>لتر</small>`, "◈", "accent")}
        ${statCard("تكلفة السولار", `${money(report.diesel_cost)} <small>₪</small>`, "◈", "blue")}
        ${statCard("تكلفة الصيانة", `${money(report.maintenance_cost)} <small>₪</small>`, "⚒", "red")}
      </div>
      ${tableCard("ملخص التشغيل حسب الشاحنة", ["الشاحنة", "رقم اللوحة", "تواريخ التعبئة", "محطات المحروقات", "السولار", "التعبئات", "تكلفة السولار", "عمليات الصيانة", "تكلفة الصيانة", "إجمالي التكلفة"], truckRows, "لا توجد شاحنات أو سجلات تشغيل في هذه الفترة.")}
    </section>`;
}

async function renderReports() {
  const [summary, driverResponse] = await Promise.all([
    api(`/api/summary?from=${encodeURIComponent(activeFrom)}&to=${encodeURIComponent(activeTo)}`),
    api(`/api/external-driver-report?from=${encodeURIComponent(activeFrom)}&to=${encodeURIComponent(activeTo)}`),
  ]);
  const driverReport = driverResponse.report;
  const totals = summary.sections;
  const expenseSum = totals.diesel.total + totals.repairs.total + totals.expenses.total + summary.external_driver_costs + summary.employee_costs;
  const income = totals.invoices.total;
  const net = income - expenseSum;
  const sections = [
    ["قيمة الفواتير", totals.invoices.total, "#e29a28"],
    ["الدفعات المستلمة", totals.payments.total + summary.paid_on_invoices, "#2caa7c"],
    ["السولار", totals.diesel.total, "#e29a28"],
    ["التصليحات", totals.repairs.total, "#e26a62"],
    ["مصاريف أخرى", totals.expenses.total, "#77a7ca"],
    ["السائقون الخارجيون", summary.external_driver_costs, "#547f9f"],
    ["رواتب الموظفين", summary.employee_costs, "#a56bc7"],
  ];
  const maximum = Math.max(...sections.map(([, value]) => Number(value)), 1);
  const reportMarkup = `${pageHeading("التقارير", "ملخص مالي مبسّط لأعمالك خلال الشهر الحالي.", `<button type="button" class="btn btn-secondary" data-print>طباعة / PDF</button><button type="button" class="btn btn-secondary" data-export="reports">تصدير Excel</button>`)}
    ${dateFilters()}
    <div class="stats-grid">
      ${statCard("إجمالي الفواتير", `${money(income)} <small>₪</small>`, "▤", "blue")}
      ${statCard("الدفعات المستلمة", `${money(totals.payments.total + summary.paid_on_invoices)} <small>₪</small>`, "⇩", "green")}
      ${statCard("إجمالي المصاريف", `${money(expenseSum)} <small>₪</small>`, "◉", "red")}
      ${statCard("صافي التشغيل", `${money(net)} <small>₪</small>`, "↗", "accent")}
    </div>
    <div class="content-stack">
      <section class="card"><div class="card-header"><div><h3>تحليل الإيرادات والمصاريف</h3><p>مقارنة مبسطة حسب نوع العملية</p></div></div>
        <div class="report-bars">${sections.map(([title, value, color]) => `<div class="bar-row"><span>${title}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(1, Number(value) / maximum * 100)}%;background:${color}"></div></div><strong class="bar-value">${money(value)} ₪</strong></div>`).join("")}</div>
      </section>
      <section class="card card-pad"><h3>ملخص الفترة</h3><p class="page-subtitle">عدد الفواتير: ${totals.invoices.count} · عدد الدفعات: ${totals.payments.count} · عدد عمليات السولار: ${totals.diesel.count} · التصليحات: ${totals.repairs.count} · المصروفات: ${totals.expenses.count} · أجور السائقين الخارجيين: ${money(summary.external_driver_costs)} ₪ · رواتب الموظفين: ${money(summary.employee_costs)} ₪</p><div class="report-summary">إجمالي الفواتير <strong>${money(income)} ₪</strong> − مصاريف التشغيل <strong>${money(expenseSum)} ₪</strong> = صافي التشغيل <strong>${money(net)} ₪</strong></div></section>
    </div>`;
  return `${reportMarkup}${externalDriverReportMarkup(driverReport)}`;
}

function employeeReportMarkup(report) {
  const employee = report.employee;
  const transactionRows = report.transactions.map(row =>
    `<tr><td>${formatDate(row.date)}</td><td>${escapeHtml(row.month)}</td><td>${escapeHtml(row.type)}</td><td>${escapeHtml(row.method || "—")}</td><td>${amountCell(row.amount)}</td><td>${escapeHtml(row.note || "—")}</td></tr>`
  );
  const invoiceRows = report.invoices.map(invoice =>
    `<tr><td>${escapeHtml(invoice.invoice_no || `#${invoice.id}`)}</td><td>${formatDate(invoice.date)}</td><td>${escapeHtml(invoice.customer || "—")}</td><td>${escapeHtml(invoice.origin || "—")} ← ${escapeHtml(invoice.destination || "—")}</td><td>${escapeHtml(invoice.truck || "—")}</td><td>${quantity(invoice.qty)}</td><td>${amountCell(invoice.amount)}</td></tr>`
  );
  const netLabel = report.net_paid < 0 ? "صافى الخصم والسلف" : "صافي المدفوع";
  return `<section class="card employee-report employee-print-page">
    <div class="card-header report-heading">
      <div><span class="eyebrow">تقرير الموظف</span><h2>${escapeHtml(employee.name)}</h2><p>${escapeHtml(employee.position || "موظف")} · ${escapeHtml(employee.phone || "دون رقم هاتف")} · ${escapeHtml(report.month || "كل الأشهر")}</p></div>
      <div class="heading-actions"><button type="button" class="btn btn-primary" data-print-employee>طباعة التقرير</button><button type="button" class="btn btn-secondary" data-close-employee-report>إغلاق</button></div>
    </div>
    <div class="stats-grid report-stats">
      ${statCard("عدد النقلات", quantity(report.trips), "▤", "accent", `${report.invoice_count} فاتورة`)}
      ${statCard("الرواتب المسددة", `${money(report.salaries)} <small>₪</small>`, "₪", "green")}
      ${statCard("السلف", `${money(report.advances)} <small>₪</small>`, "⇩", "red")}
      ${statCard(netLabel, `${money(Math.abs(report.net_paid))} <small>₪</small>`, "◷", report.net_paid < 0 ? "red" : "blue")}
    </div>
    ${tableCard("حركات العمل والرواتب والسلف", ["التاريخ", "الشهر", "النوع", "طريقة الدفع", "المبلغ", "ملاحظة"], transactionRows, "لا توجد حركات لهذا الموظف في الفترة المحددة.")}
    ${tableCard("تفاصيل الفواتير والنقلات", ["رقم الفاتورة", "التاريخ", "الزبون", "المسار", "الشاحنة", "عدد النقلات", "إجمالي الفاتورة"], invoiceRows, "لا توجد نقلات مسجلة لهذا الموظف في الفترة المحددة.")}
  </section>`;
}

async function showEmployeeReport(employeeName) {
  const container = document.getElementById("employee-report-container");
  if (!container) return;
  container.innerHTML = `<section class="card loading">جارٍ إعداد تقرير الموظف…</section>`;
  try {
    const query = new URLSearchParams({ employee: employeeName, month: activeEmployeeMonth });
    const { report } = await api(`/api/employee-report?${query}`);
    container.innerHTML = employeeReportMarkup(report);
    container.scrollIntoView({ behavior: "smooth", block: "start" });
    container.querySelector("[data-close-employee-report]").addEventListener("click", () => {
      container.innerHTML = "";
    });
    container.querySelector("[data-print-employee]").addEventListener("click", () => printEmployeeReport());
  } catch (error) {
    container.innerHTML = "";
    toast(error.message, true);
  }
}

function printEmployeeReport() {
  document.body.classList.add("print-employee-report");
  const cleanup = () => document.body.classList.remove("print-employee-report");
  window.addEventListener("afterprint", cleanup, { once: true });
  window.print();
  setTimeout(cleanup, 1000);
}

async function printAllEmployeeReports() {
  const container = document.getElementById("employee-report-container");
  if (!container) return;
  try {
    const employees = await records("employees");
    if (!employees.length) {
      toast("لا يوجد موظفون مسجلون للطباعة.");
      return;
    }
    container.innerHTML = `<section class="card loading">جارٍ إعداد تقارير الموظفين…</section>`;
    const reports = await Promise.all(employees.map(async employee => {
      const query = new URLSearchParams({ employee: employee.name, month: activeEmployeeMonth });
      const { report } = await api(`/api/employee-report?${query}`);
      return employeeReportMarkup(report);
    }));
    container.innerHTML = reports.join("");
    document.body.classList.add("print-employee-report");
    const cleanup = () => document.body.classList.remove("print-employee-report");
    window.addEventListener("afterprint", cleanup, { once: true });
    window.print();
    setTimeout(cleanup, 1000);
  } catch (error) {
    toast(error.message, true);
  }
}

async function renderEmployees() {
  const [employees, transactions, invoices] = await Promise.all([
    records("employees"),
    records("employee_transactions"),
    records("invoices"),
  ]);
  currentRecords = [...employees, ...transactions];
  currentSection = "employees";
  const monthlyTransactions = transactions.filter(row => row.month === activeEmployeeMonth);
  const employeeRows = employees.map(row =>
    `<tr><td><strong>${escapeHtml(row.name)}</strong></td><td>${escapeHtml(row.position || "—")}</td><td>${escapeHtml(row.phone || "—")}</td><td>${amountCell(row.monthly_salary)}</td><td>${escapeHtml(row.notes || "—")}</td><td class="print-action">${recordActions("employees", row.id, `<button type="button" class="btn btn-secondary btn-small" data-employee-report="${escapeHtml(row.name)}">التقرير</button>`)}</td></tr>`
  );
  const transactionRows = monthlyTransactions.map(row =>
    `<tr><td>${formatDate(row.date)}</td><td><strong>${escapeHtml(row.employee)}</strong></td><td>${escapeHtml(row.type)}</td><td>${escapeHtml(row.method || "—")}</td><td>${amountCell(row.amount)}</td><td>${escapeHtml(row.note || "—")}</td><td class="print-action">${recordActions("employee_transactions", row.id)}</td></tr>`
  );
  const salaryTotal = monthlyTransactions.filter(row => row.type === "راتب").reduce((sum, row) => sum + Number(row.amount || 0), 0);
  const advanceTotal = monthlyTransactions.filter(row => row.type === "سلفة").reduce((sum, row) => sum + Number(row.amount || 0), 0);
  const employeeOptions = employees.map(row => row.name);
  return `${pageHeading("الموظفين والسلف", "تعريف الموظفين، دفعات الرواتب والسلف، وتقرير عمل وحركات كل موظف حسب الشهر.", `<button type="button" class="btn btn-secondary" data-print-employees-all>طباعة كل الموظفين / PDF</button>`)}
    <form class="card filters" id="employee-month-filter">
      <div class="field"><label for="employee-month-input">الشهر</label><input id="employee-month-input" type="month" value="${activeEmployeeMonth}"></div>
      <button class="btn btn-secondary" type="submit">عرض الشهر</button>
    </form>
    <div class="stats-grid">
      ${statCard("الموظفون", employees.length, "♟", "blue")}
      ${statCard("الرواتب للشهر", `${money(salaryTotal)} <small>₪</small>`, "₪", "green")}
      ${statCard("السلف للشهر", `${money(advanceTotal)} <small>₪</small>`, "⇩", "red")}
      ${statCard("حركات الشهر", monthlyTransactions.length, "▤", "accent")}
    </div>
    <div class="content-stack">
      <form class="card form-card" id="employee-form" data-section="employees">
        <h3>إضافة موظف</h3>
        <div class="form-grid">
          ${formField("name", "اسم الموظف", "text", { required: true })}
          ${formField("position", "المسمى الوظيفي", "text", { placeholder: "سائق شركة، مساعد،..." })}
          ${formField("phone", "رقم الهاتف", "tel")}
          ${formField("monthly_salary", "الراتب التعريفي الشهري (₪)", "number", { value: 0 })}
          ${formField("notes", "ملاحظات", "textarea", { wide: true })}
        </div>
        <div class="button-row"><button class="btn btn-primary" type="submit">حفظ الموظف</button></div>
      </form>
      ${tableCard("الموظفون المسجلون", ["اسم الموظف", "المسمى", "الهاتف", "الراتب الشهري", "ملاحظات", "إجراء"], employeeRows, "لا يوجد موظفون مسجلون.")}
      <form class="card form-card" id="employee-transaction-form" data-section="employee_transactions">
        <h3>تسجيل راتب أو سلفة أو خصم</h3>
        <p class="page-subtitle">مبلغ الحركة من نوع «راتب» هو الذي يُضاف إلى مصاريف التشغيل في تاريخ الحركة؛ الراتب التعريفي لا يدخل المصاريف تلقائياً.</p>
        <div class="form-grid">
          ${formField("date", "التاريخ", "date", { required: true, value: isoToday })}
          ${formField("month", "شهر الحركة", "month", { required: true, value: activeEmployeeMonth })}
          ${formField("employee", "الموظف", "select", { values: employeeOptions, required: true, emptyLabel: employeeOptions.length ? "اختر موظفاً" : "أضف موظفاً أولاً" })}
          ${formField("type", "نوع الحركة", "select", { values: ["راتب", "سلفة", "خصم"], required: true, value: "راتب", empty: false })}
          ${formField("amount", "المبلغ (₪)", "number", { required: true })}
          ${formField("method", "طريقة الدفع", "select", { values: ["نقداً", "شيك", "حوالة"], value: "نقداً", empty: false })}
          ${formField("note", "ملاحظة", "textarea", { wide: true })}
        </div>
        <div class="button-row"><button class="btn btn-primary" type="submit">حفظ الحركة</button></div>
      </form>
      ${tableCard(`حركات الشهر · ${activeEmployeeMonth}`, ["التاريخ", "الموظف", "النوع", "طريقة الدفع", "المبلغ", "ملاحظة", "إجراء"], transactionRows, "لا توجد حركات لهذا الشهر.", "")}
      <div id="employee-report-container"></div>
    </div>`;
}

async function renderExternalDrivers() {
  const [{ accounts }, drivers] = await Promise.all([
    api("/api/external-driver-accounts"),
    records("external_drivers"),
  ]);
  currentRecords = accounts;
  currentSection = "external_drivers";
  const earned = accounts.reduce((sum, account) => sum + Number(account.total_cost || 0), 0);
  const paid = accounts.reduce((sum, account) => sum + Number(account.paid || 0), 0);
  const balance = accounts.reduce((sum, account) => sum + Number(account.balance || 0), 0);
  const rows = accounts.map(account =>
    `<tr data-driver-search="${escapeHtml(account.name.toLocaleLowerCase())}">
      <td><strong>${escapeHtml(account.name)}</strong></td>
      <td>${account.invoice_count}</td>
      <td>${quantity(account.trips)}</td>
      <td>${amountCell(account.total_cost)}</td>
      <td>${amountCell(account.paid)}</td>
      <td><strong class="${account.balance ? "text-red" : "money"}">${money(account.balance)} ₪</strong></td>
      <td><button type="button" class="btn btn-secondary btn-small" data-driver-account="${escapeHtml(account.name)}">كشف الحساب</button></td>
    </tr>`
  );
  const table = rows.length
    ? `<section class="card"><div class="card-header"><h3>حسابات السائقين</h3></div><div class="table-wrap"><table id="external-driver-list"><thead><tr><th>السائق الخارجي</th><th>الفواتير</th><th>النقلات</th><th>إجمالي المستحق</th><th>المدفوع</th><th>المتبقي</th><th>التقرير</th></tr></thead><tbody>${rows.join("")}</tbody></table></div></section>`
    : tableCard("حسابات السائقين", ["السائق الخارجي", "الفواتير", "النقلات", "إجمالي المستحق", "المدفوع", "المتبقي", "التقرير"], [], "لا توجد فواتير مسجلة لسائقين خارجيين حتى الآن.");
  const driverRows = drivers.map(driver =>
    `<tr><td><strong>${escapeHtml(driver.name)}</strong></td><td>${escapeHtml(driver.phone || "—")}</td><td>${escapeHtml(driver.notes || "—")}</td><td class="print-action">${recordActions("external_drivers", driver.id)}</td></tr>`
  );
  const driverRegistry = `<section class="content-stack">
      <form class="card form-card" id="driver-record-form" data-section="external_drivers">
        <h3>إضافة سائق خارجي</h3><p class="page-subtitle">سجّل أسماء السائقين لتسهيل اختيارهم عند إنشاء الفواتير.</p>
        <div class="form-grid">
          ${formField("name", "اسم السائق", "text", { required: true })}
          ${formField("phone", "رقم الهاتف", "tel")}
          ${formField("notes", "ملاحظات", "textarea", { wide: true })}
        </div>
        <div class="button-row"><button class="btn btn-primary" type="submit">حفظ السائق</button></div>
      </form>
      ${tableCard("السائقون المسجلون", ["اسم السائق", "الهاتف", "ملاحظات", "إجراء"], driverRows, "لا يوجد سائقون مسجلون. أضف سائقاً جديداً للبدء.")}
    </section>`;
  return `${pageHeading("حسابات السائقين الخارجيين", "ابحث عن سائق، راجع مستحقاته ودفعاته، وسجّل دفعة من حسابه.", `<button type="button" class="btn btn-secondary" data-print>طباعة / PDF</button><button type="button" class="btn btn-secondary" data-export="external_drivers">تصدير Excel</button>`)}
    <div class="stats-grid">
      ${statCard("السائقون", accounts.length, "♙", "blue")}
      ${statCard("إجمالي المستحق", `${money(earned)} <small>₪</small>`, "▤", "accent")}
      ${statCard("إجمالي المدفوع", `${money(paid)} <small>₪</small>`, "⇩", "green")}
      ${statCard("المتبقي للسائقين", `${money(balance)} <small>₪</small>`, "◷", "red")}
    </div>
    <form class="card filters" id="external-driver-search-form"><div class="field"><label for="external-driver-search-input">ابحث عن سائق خارجي بالاسم</label><input id="external-driver-search-input" type="search" placeholder="اكتب اسم السائق…" autocomplete="off"></div><span class="hint" id="external-driver-search-count"></span></form>
    ${driverRegistry}
    ${table}
    <div id="external-driver-account-container"></div>`;
}

function externalDriverAccountMarkup(account) {
  const invoiceRows = account.invoices.map(invoice =>
    `<tr><td>${escapeHtml(invoice.invoice_no || "—")}</td><td>${formatDate(invoice.date)}</td><td>${escapeHtml(invoice.customer || "—")}</td><td>${escapeHtml(invoice.origin || "—")}</td><td>${escapeHtml(invoice.destination || "—")}</td><td>${quantity(invoice.qty)}</td><td>${amountCell(invoice.driver_cost)}</td><td>${quantity(invoice.security_checks)}</td><td>${amountCell(invoice.security_cost)}</td><td>${amountCell(invoice.total_cost)}</td></tr>`
  );
  const entries = account.entries.map(entry => {
    const actions = entry.source === "driver_payment"
      ? `<div class="table-actions"><button type="button" class="btn btn-secondary btn-small" data-edit-driver-payment="${entry.record_id}">تعديل</button><button type="button" class="btn btn-danger btn-small" data-delete-driver-payment="${entry.record_id}">حذف</button></div>`
      : "—";
    return `<tr><td>${formatDate(entry.date)}</td><td><span class="badge ${entry.type === "دفعة" ? "badge-warning" : ""}">${entry.type}</span></td><td>${escapeHtml(entry.reference || "—")}</td><td>${escapeHtml(entry.description || "—")}</td><td>${amountCell(entry.debit)}</td><td>${amountCell(entry.credit)}</td><td><strong class="${entry.balance ? "text-red" : "money"}">${money(entry.balance)} ₪</strong></td><td class="print-action">${actions}</td></tr>`;
  });
  const canAddPayment = account.balance > 0;
  const hasDriverPayments = account.entries.some(entry => entry.source === "driver_payment");
  const paymentForm = canAddPayment || hasDriverPayments
    ? `<form class="card form-card external-driver-payment-form" id="driver-payment-form">
        <h3>تسجيل دفعة للسائق</h3>
        <p class="page-subtitle">المتبقي قبل الدفعة: <strong>${money(account.balance)} ₪</strong></p>
        <input type="hidden" name="external_driver" value="${escapeHtml(account.name)}">
          <input type="hidden" name="edit_driver_payment_id" value="">
        <div class="form-grid">
          ${formField("date", "تاريخ الدفعة", "date", { required: true, value: isoToday })}
          ${formField("amount", "مبلغ الدفعة (₪)", "number", { required: true, min: 0.01, step: 0.01 })}
          ${formField("method", "طريقة الدفع", "select", { values: ["نقداً", "شيك", "حوالة"] })}
          ${formField("note", "ملاحظة", "textarea", { wide: true, placeholder: "تفاصيل اختيارية عن الدفعة…" })}
        </div>
        <div class="button-row"><button class="btn btn-primary" type="submit">حفظ الدفعة</button></div>
      </form>`
    : `<section class="card card-pad"><strong>${account.total_cost > 0 ? "تم سداد كامل مستحقات هذا السائق." : "لا توجد مستحقات مسجلة لهذا السائق حتى الآن."}</strong></section>`;
  return `<section class="card customer-report external-driver-account">
    <div class="card-header report-heading">
      <div><span class="eyebrow">كشف حساب السائق الخارجي</span><h2>${escapeHtml(account.name)}</h2><p>تفاصيل مستحقات النقل والفحوص الأمنية والدفعات المسجلة</p></div>
      <div class="heading-actions"><button type="button" class="btn btn-primary" data-print-driver-report>طباعة التقرير</button><button type="button" class="btn btn-secondary" data-close-driver-report>إغلاق</button></div>
    </div>
    <div class="stats-grid report-stats">
      ${statCard("عدد النقلات", quantity(account.trips), "▤", "blue", `${account.invoice_count} فاتورة`)}
      ${statCard("إجمالي المستحق", `${money(account.total_cost)} <small>₪</small>`, "◷", "accent")}
      ${statCard("إجمالي المدفوع", `${money(account.paid)} <small>₪</small>`, "⇩", "green")}
      ${statCard("المتبقي من الحساب", `${money(account.balance)} <small>₪</small>`, "!", account.balance ? "red" : "green")}
    </div>
    ${tableCard("تفاصيل النقلات والمسارات", ["رقم الفاتورة", "التاريخ", "الزبون", "من", "إلى", "النقلات", "أجرة السائق", "الفحوص الأمنية", "تكلفة الفحوص", "إجمالي التكلفة"], invoiceRows, "لا توجد نقلات مسجلة لهذا السائق.")}
    ${tableCard("كشف الحركات", ["التاريخ", "الحركة", "رقم الفاتورة / الطريقة", "التفاصيل", "مستحق", "مدفوع", "الرصيد بعد الحركة", "إجراء"], entries, "لا توجد حركات على هذا الحساب.")}
    ${paymentForm}
  </section>`;
}

async function showExternalDriverAccount(driverName) {
  const container = document.getElementById("external-driver-account-container");
  if (!container) return;
  container.innerHTML = `<section class="card loading">جارٍ إعداد كشف حساب السائق…</section>`;
  try {
    const query = new URLSearchParams({ driver: driverName });
    const { account } = await api(`/api/external-driver-account?${query}`);
    container.innerHTML = externalDriverAccountMarkup(account);
    container.scrollIntoView({ behavior: "smooth", block: "start" });
    container.querySelector("[data-print-driver-report]").addEventListener("click", () => {
      document.body.classList.add("print-external-driver-account");
      window.addEventListener("afterprint", () => document.body.classList.remove("print-external-driver-account"), { once: true });
      window.print();
      setTimeout(() => document.body.classList.remove("print-external-driver-account"), 1000);
    });
    container.querySelector("[data-close-driver-report]").addEventListener("click", () => {
      container.innerHTML = "";
    });
    const paymentForm = container.querySelector("#driver-payment-form");
    if (paymentForm) {
      paymentForm.elements.namedItem("amount").max = String(account.balance);
      paymentForm.addEventListener("submit", async event => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(paymentForm).entries());
        const editId = data.edit_driver_payment_id;
        delete data.edit_driver_payment_id;
        try {
          await api(editId ? `/api/records?section=driver_payments&id=${encodeURIComponent(editId)}` : "/api/records", {
            method: editId ? "PUT" : "POST",
            body: JSON.stringify(editId ? { data } : { section: "driver_payments", data }),
          });
          toast(editId ? "تم تعديل دفعة السائق وتحديث رصيده." : "تم تسجيل دفعة السائق وتحديث رصيده.");
          await render();
          await showExternalDriverAccount(driverName);
        } catch (error) { toast(error.message, true); }
      });
    }
    container.querySelectorAll("[data-edit-driver-payment]").forEach(button => {
      button.addEventListener("click", async () => {
        try {
          const { record } = await api(`/api/records?section=driver_payments&id=${encodeURIComponent(button.dataset.editDriverPayment)}`);
          const form = container.querySelector("#driver-payment-form");
          if (!form) return;
          form.elements.namedItem("edit_driver_payment_id").value = record.id;
          form.elements.namedItem("date").value = record.date || isoToday;
          form.elements.namedItem("amount").value = record.amount || 0;
          form.elements.namedItem("amount").max = String(account.balance + Number(record.amount || 0));
          form.elements.namedItem("method").value = record.method || "نقداً";
          form.elements.namedItem("note").value = record.note || "";
          form.querySelector("h3").textContent = "تعديل دفعة السائق";
          form.querySelector('[type="submit"]').textContent = "حفظ التعديل";
          if (!form.querySelector("[data-cancel-driver-payment-edit]")) {
            const cancel = document.createElement("button");
            cancel.type = "button";
            cancel.className = "btn btn-secondary";
            cancel.dataset.cancelDriverPaymentEdit = "";
            cancel.textContent = "إلغاء التعديل";
            cancel.addEventListener("click", () => showExternalDriverAccount(driverName));
            form.querySelector(".button-row").append(cancel);
          }
          form.scrollIntoView({ behavior: "smooth", block: "start" });
        } catch (error) { toast(error.message, true); }
      });
    });
    container.querySelectorAll("[data-delete-driver-payment]").forEach(button => {
      button.addEventListener("click", async () => {
        if (!confirm("هل تريد حذف دفعة السائق؟ سيعود المبلغ إلى رصيد السائق.")) return;
        try {
          await api(`/api/records?section=driver_payments&id=${encodeURIComponent(button.dataset.deleteDriverPayment)}`, { method: "DELETE" });
          toast("تم حذف دفعة السائق وتحديث الرصيد.");
          await render();
          await showExternalDriverAccount(driverName);
        } catch (error) { toast(error.message, true); }
      });
    });
  } catch (error) {
    container.innerHTML = "";
    toast(error.message, true);
  }
}

let renderSequence = 0;
async function render() {
  const section = (location.hash.slice(1) || "dashboard").split("?")[0];
  const known = menu.some(item => item[0] === section);
  const page = known ? section : "dashboard";
  setNavigation(page);
  document.title = `${menu.find(item => item[0] === page)?.[1] || "واصل"} | إدارة النقل`;
  const sequence = ++renderSequence;
  const app = document.getElementById("app");
  app.innerHTML = `<div class="loading">جارٍ تحميل البيانات…</div>`;
  try {
    let html;
    if (page === "dashboard") html = await renderDashboard();
    else if (page === "invoices") html = await renderInvoices();
    else if (page === "new_invoice") html = await renderInvoiceForm();
    else if (page === "reports") html = await renderReports();
    else if (page === "external_drivers") html = await renderExternalDrivers();
    else if (page === "employees") html = await renderEmployees();
    else html = await renderSection(page);
    if (sequence !== renderSequence) return;
    app.innerHTML = html;
    bindPage();
    if (page === "new_invoice") {
      bindInvoiceCalculation();
      await bindInvoiceEdit();
      bindInvoiceConditionalFields();
    }
  } catch (error) {
    if (sequence === renderSequence) app.innerHTML = `<section class="card empty-state"><div class="empty-icon">⚠</div><strong>تعذّر تحميل الصفحة</strong><p>${escapeHtml(error.message)}</p><button class="btn btn-secondary" onclick="location.reload()">إعادة المحاولة</button></section>`;
  }
}

function bindDateFilter() {
  const form = document.getElementById("date-filter");
  if (!form) return;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const page = (location.hash.slice(1) || "").split("?")[0];
    const start = document.getElementById("filter-from").value;
    const end = document.getElementById("filter-to").value;
    if (start && end && start > end) {
      toast("تاريخ البداية يجب أن يسبق تاريخ النهاية.", true);
      return;
    }
    if (page === "invoices") {
      activeInvoiceFrom = start;
      activeInvoiceTo = end;
    } else {
      activeFrom = start;
      activeTo = end;
    }
    await render();
  });
}
function bindInvoiceCalculation() {
  const form = document.getElementById("invoice-form");
  const update = () => {
    const qty = Math.max(0, Number(form.elements.qty.value) || 0);
    const unit = Math.max(0, Number(form.elements.unit_price.value) || 0);
    const discount = Math.max(0, Number(form.elements.discount.value) || 0);
    const paymentMethod = form.elements.namedItem("payment_method")?.value || "نقداً";
    const paid = paymentMethod === "نقداً وشيك"
      ? Math.max(0, Number(form.elements.cash_paid.value) || 0) + Math.max(0, Number(form.elements.check_paid.value) || 0)
      : Math.max(0, Number(form.elements.paid?.value) || 0);
    const driverCost = form.elements.external_driver_enabled.checked
      ? qty * Math.max(0, Number(form.elements.external_driver_rate.value) || 0)
      : 0;
    const securityChecks = form.elements.security_enabled.checked
      ? qty * Math.max(0, Number(form.elements.security_checks_per_trip.value) || 0)
      : 0;
    const securityCost = securityChecks * Math.max(0, Number(form.elements.security_rate.value) || 0);
    const driverTotal = driverCost + (form.elements.external_driver_enabled.checked ? securityCost : 0);
    const driverPaid = form.elements.external_driver_enabled.checked
      ? Math.max(0, Number(form.elements.external_driver_paid.value) || 0)
      : 0;
    const driverBalance = Math.max(0, driverTotal - driverPaid);
    const subtotal = qty * unit;
    const total = Math.max(0, subtotal + driverCost + securityCost - discount);
    document.getElementById("calc-qty").textContent = qty;
    document.getElementById("calc-subtotal").textContent = `${money(subtotal)} ₪`;
    document.getElementById("calc-driver-row").hidden = !form.elements.external_driver_enabled.checked;
    document.getElementById("calc-driver").textContent = `${money(driverCost)} ₪`;
    document.getElementById("calc-security-row").hidden = !form.elements.security_enabled.checked;
    document.getElementById("calc-security-label").textContent = `الفحوص الأمنية (${quantity(securityChecks)} فحص)`;
    document.getElementById("calc-security").textContent = `${money(securityCost)} ₪`;
    form.elements.external_driver_paid.max = String(driverTotal);
    document.getElementById("calc-driver-paid-row").hidden = !form.elements.external_driver_enabled.checked;
    document.getElementById("calc-driver-paid").textContent = `${money(driverPaid)} ₪`;
    document.getElementById("calc-driver-balance-row").hidden = !form.elements.external_driver_enabled.checked;
    document.getElementById("calc-driver-balance").textContent = `${money(driverBalance)} ₪`;
    document.getElementById("calc-discount").textContent = `${money(discount)} ₪`;
    document.getElementById("calc-total").textContent = `${money(total)} ₪`;
  };
  form.addEventListener("input", update);
  update();
}
function bindInvoiceConditionalFields() {
  const form = document.getElementById("invoice-form");
  form.querySelectorAll("[data-toggle-panel]").forEach(toggle => {
    const panel = document.getElementById(toggle.dataset.togglePanel);
    const sync = () => {
      panel.hidden = !toggle.checked;
      panel.querySelectorAll("input, select, textarea").forEach(field => {
        field.disabled = !toggle.checked;
      });
      form.dispatchEvent(new Event("input", { bubbles: true }));
    };
    toggle.addEventListener("change", sync);
    sync();
  });
  const paymentMethod = form.elements.namedItem("payment_method");
  const checkPanel = document.getElementById("invoice-check-panel");
  const mixedPanel = document.getElementById("invoice-mixed-payment-panel");
  const paidField = form.elements.namedItem("paid");
  const cashField = form.elements.namedItem("cash_paid");
  const checkField = form.elements.namedItem("check_paid");
  const syncMixedTotal = () => {
    const total = Math.max(0, Number(cashField.value) || 0) + Math.max(0, Number(checkField.value) || 0);
    paidField.value = total.toFixed(2);
  };
  const syncPaymentPanel = () => {
    const paymentEnabled = form.elements.namedItem("payment_enabled")?.checked;
    const paymentPanel = document.getElementById("invoice-payment-panel");
    if (!paymentEnabled) {
      paymentPanel.hidden = true;
      paymentPanel.querySelectorAll("input, select, textarea").forEach(field => {
        field.disabled = true;
      });
      return;
    }
    paymentPanel.hidden = false;
    const mode = paymentMethod.value;
    const isCheck = mode === "شيك";
    const isMixed = mode === "نقداً وشيك";
    checkPanel.hidden = !(isCheck || isMixed);
    checkPanel.querySelectorAll("input, select, textarea").forEach(field => {
      field.disabled = !(isCheck || isMixed);
    });
    mixedPanel.hidden = !isMixed;
    mixedPanel.querySelectorAll("input, select, textarea").forEach(field => {
      field.disabled = !isMixed;
    });
    paidField.closest(".field").hidden = isMixed;
    paidField.readOnly = false;
    paidField.disabled = isMixed;
    if (isMixed) syncMixedTotal();
    form.dispatchEvent(new Event("input", { bubbles: true }));
  };
  paymentMethod.addEventListener("change", syncPaymentPanel);
  cashField.addEventListener("input", () => {
    if (paymentMethod.value === "نقداً وشيك") {
      syncMixedTotal();
      form.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
  checkField.addEventListener("input", () => {
    if (paymentMethod.value === "نقداً وشيك") {
      syncMixedTotal();
      form.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
  form.elements.namedItem("payment_enabled").addEventListener("change", syncPaymentPanel);
  syncPaymentPanel();
}
function addCancelEdit(form) {
  if (form.querySelector("[data-cancel-edit]")) return;
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn btn-secondary";
  cancel.dataset.cancelEdit = "";
  cancel.textContent = "إلغاء التعديل";
  form.querySelector(".button-row").append(cancel);
  cancel.addEventListener("click", () => {
    if (form.id === "invoice-form") location.hash = "#invoices";
    else render();
  });
}
async function bindInvoiceEdit() {
  const recordId = new URLSearchParams(location.hash.split("?")[1] || "").get("id");
  if (!recordId) return;
  const { record } = await api(`/api/records?section=invoices&id=${encodeURIComponent(recordId)}`);
  const form = document.getElementById("invoice-form");
  for (const [name, value] of Object.entries(record)) {
    const field = form.elements.namedItem(name);
    if (field && value != null) {
      if (field.type === "checkbox") field.checked = value === "yes" || value === true;
      else field.value = value;
    }
  }
  const paymentEnabled = form.elements.namedItem("payment_enabled");
  if (record.payment_enabled === "yes" || Number(record.paid || 0) > 0) {
    paymentEnabled.checked = true;
  }
  if (record.payment_method === "نقداً وشيك") {
    form.elements.namedItem("payment_method").value = "نقداً وشيك";
    form.elements.namedItem("cash_paid").value = record.cash_paid ?? 0;
    form.elements.namedItem("check_paid").value = record.check_paid ?? 0;
  }
  form.dataset.editId = record.id;
  form.querySelector('[type="submit"]').textContent = "حفظ التعديلات";
  addCancelEdit(form);
  form.dispatchEvent(new Event("input", { bubbles: true }));
}
function bindPage() {
  bindDateFilter();
  document.querySelectorAll("[data-print-employees-all]").forEach(button => {
    button.addEventListener("click", printAllEmployeeReports);
  });
  const invoiceSearch = document.getElementById("invoice-search-input");
  if (invoiceSearch) invoiceSearch.addEventListener("input", () => {
    const query = invoiceSearch.value.trim().toLocaleLowerCase();
    const rows = [...document.querySelectorAll("#invoice-search-form ~ .card .table-wrap tbody tr")];
    let visible = 0;
    for (const row of rows) {
      row.hidden = !row.dataset.invoiceSearch.includes(query);
      if (!row.hidden) visible += 1;
    }
    document.getElementById("invoice-search-count").textContent = query
      ? `${visible} فاتورة مطابقة`
      : "";
  });
  const search = document.getElementById("customer-search-input");
  if (search) search.addEventListener("input", () => {
    const query = search.value.trim().toLocaleLowerCase();
    const rows = [...document.querySelectorAll("#customer-search-form ~ .content-stack table tbody tr[data-customer-registry='true']")];
    let visible = 0;
    for (const row of rows) {
      row.hidden = !row.textContent.toLocaleLowerCase().includes(query);
      if (!row.hidden) visible += 1;
    }
    document.getElementById("customer-search-count").textContent = query ? `${visible} نتيجة` : "";
  });
  const truckSearchForm = document.getElementById("truck-search-form");
  if (truckSearchForm) truckSearchForm.addEventListener("submit", event => event.preventDefault());
  const truckSearchInput = document.getElementById("truck-search-input");
  if (truckSearchInput) truckSearchInput.addEventListener("input", () => {
    const query = truckSearchInput.value.trim().toLocaleLowerCase();
    const rows = [...document.querySelectorAll("[data-truck-search]")];
    let visibleTrucks = 0;
    for (const row of rows) {
      row.hidden = !row.dataset.truckSearch.includes(query);
      if (row.dataset.truckRegistry === "true" && !row.hidden) visibleTrucks += 1;
    }
    document.getElementById("truck-search-count").textContent = query
      ? `${visibleTrucks} شاحنة مطابقة`
      : "";
  });
  const externalDriverSearch = document.getElementById("external-driver-search-input");
  if (externalDriverSearch) externalDriverSearch.addEventListener("input", () => {
    const query = externalDriverSearch.value.trim().toLocaleLowerCase();
    const rows = [...document.querySelectorAll("#external-driver-list tbody tr")];
    let visible = 0;
    for (const row of rows) {
      row.hidden = !row.dataset.driverSearch.includes(query);
      if (!row.hidden) visible += 1;
    }
    document.getElementById("external-driver-search-count").textContent = query ? `${visible} نتيجة` : "";
  });
  document.querySelectorAll("[data-driver-account]").forEach(button => button.addEventListener("click", () => {
    showExternalDriverAccount(button.dataset.driverAccount);
  }));
  const employeeMonthForm = document.getElementById("employee-month-filter");
  if (employeeMonthForm) employeeMonthForm.addEventListener("submit", async event => {
    event.preventDefault();
    activeEmployeeMonth = document.getElementById("employee-month-input").value;
    await render();
  });
  document.querySelectorAll("[data-employee-report]").forEach(button => button.addEventListener("click", () => {
    showEmployeeReport(button.dataset.employeeReport);
  }));
  const recordForms = [...document.querySelectorAll("form[data-section]")];
  for (const recordForm of recordForms) {
    if (recordForm.dataset.section === "payments") {
      const customer = recordForm.elements.namedItem("customer");
      const invoice = recordForm.elements.namedItem("invoice_no");
      const method = recordForm.elements.namedItem("method");
      const checkPanel = document.getElementById("payment-check-panel");
      customer.addEventListener("change", () => {
        invoice.value = "";
        for (const option of invoice.options) {
          option.hidden = Boolean(option.dataset.customer && option.dataset.customer !== customer.value);
        }
      });
      const syncCheckPanel = () => {
        const isCheck = method.value === "شيك";
        checkPanel.hidden = !isCheck;
        checkPanel.querySelectorAll("input, select, textarea").forEach(field => {
          field.disabled = !isCheck;
        });
      };
      method.addEventListener("change", syncCheckPanel);
      syncCheckPanel();
    }
    recordForm.addEventListener("submit", async event => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(recordForm).entries());
      try {
        const section = recordForm.dataset.section;
        const recordId = recordForm.dataset.editId;
        await api(recordId ? `/api/records?section=${section}&id=${recordId}` : "/api/records", {
          method: recordId ? "PUT" : "POST",
          body: JSON.stringify(recordId ? { data } : { section, data }),
        });
        toast(`تم ${recordId ? "تحديث" : "حفظ"} ${labels[section]} بنجاح.`);
        await render();
      } catch (error) { toast(error.message, true); }
    });
  }
  const invoiceForm = document.getElementById("invoice-form");
  if (invoiceForm) invoiceForm.addEventListener("submit", async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(invoiceForm).entries());
    if (!invoiceForm.dataset.editId && !data.invoice_no) data.invoice_no = `INV-${Date.now().toString().slice(-6)}`;
    try {
      const recordId = invoiceForm.dataset.editId;
      await api(recordId ? `/api/records?section=invoices&id=${recordId}` : "/api/records", {
        method: recordId ? "PUT" : "POST",
        body: JSON.stringify(recordId ? { data } : { section: "invoices", data }),
      });
      toast(`تم ${recordId ? "تحديث" : "حفظ"} الفاتورة بنجاح.`);
      location.hash = "#invoices";
    } catch (error) { toast(error.message, true); }
  });
  document.querySelectorAll("[data-edit]").forEach(button => button.addEventListener("click", async () => {
    const section = button.dataset.edit;
    const form = recordForms.find(candidate => candidate.dataset.section === section);
    if (!form) return;
    try {
      const { record } = await api(`/api/records?section=${section}&id=${button.dataset.id}`);
      for (const [name, value] of Object.entries(record)) {
        const field = form.elements.namedItem(name);
        if (field && value != null) field.value = value;
      }
      if (section === "payments") {
        form.elements.namedItem("method").dispatchEvent(new Event("change", { bubbles: true }));
      }
      form.dataset.editId = record.id;
      form.querySelector('[type="submit"]').textContent = "حفظ التعديلات";
      addCancelEdit(form);
      form.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) { toast(error.message, true); }
  }));
  document.querySelectorAll("[data-edit-invoice]").forEach(button => button.addEventListener("click", () => {
    location.hash = `#new_invoice?id=${button.dataset.editInvoice}`;
  }));
  document.querySelectorAll("[data-customer-report]").forEach(button => button.addEventListener("click", () => {
    showCustomerReport(button.dataset.customerReport);
  }));
  document.querySelectorAll("[data-delete]").forEach(button => button.addEventListener("click", async () => {
    const section = button.dataset.delete;
    const confirmation = section === "external_drivers"
      ? "سيُحذف السائق من قائمة المسجلين، مع الاحتفاظ بفواتيره ودفعاته التاريخية. هل تريد المتابعة؟"
      : section === "regions"
        ? "سيُحذف اسم المنطقة من خيارات الفواتير الجديدة، وستبقى المسارات المسجلة كما هي. هل تريد المتابعة؟"
        : "هل أنت متأكد من حذف هذا السجل؟ لا يمكن التراجع عن الحذف.";
    if (!confirm(confirmation)) return;
    try {
      await api(`/api/records?section=${section}&id=${button.dataset.id}`, { method: "DELETE" });
      toast("تم حذف السجل.");
      await render();
    } catch (error) { toast(error.message, true); }
  }));
  document.querySelectorAll("[data-print]").forEach(button => button.addEventListener("click", async () => {
    if (currentSection !== "invoices") {
      window.print();
      return;
    }
    const query = document.getElementById("invoice-search-input")?.value.trim();
    if (!query) {
      window.print();
      return;
    }
    const normalizedQuery = query.toLocaleLowerCase();
    const phoneQuery = query.replace(/\D/g, "");
    const matches = invoiceSearchCustomers.filter(customer =>
      customer.name.toLocaleLowerCase().includes(normalizedQuery)
      || (phoneQuery && String(customer.phone || "").replace(/\D/g, "").includes(phoneQuery))
    );
    if (matches.length !== 1) {
      toast("للطباعة، اكتب اسم زبون واحد أو رقم هاتفه بشكل أوضح.", true);
      return;
    }
    await showCustomerReport(matches[0].name, true);
  }));
  document.querySelectorAll("[data-export]").forEach(button => button.addEventListener("click", () => exportCsv(button.dataset.export)));
}
async function exportCsv(section) {
  let data = currentRecords;
  if (section === "invoices") data = await records("invoices");
  if (section === "external_drivers") {
    const { accounts } = await api("/api/external-driver-accounts");
    data = accounts.map(account => ({
      السائق: account.name,
      الفواتير: account.invoice_count,
      النقلات: account.trips,
      "إجمالي المستحق": account.total_cost,
      المدفوع: account.paid,
      المتبقي: account.balance,
    }));
  }
  if (section === "truck_usage_report") {
    const query = `from=${encodeURIComponent(activeFrom)}&to=${encodeURIComponent(activeTo)}`;
    const [response, trucks] = await Promise.all([
      api(`/api/truck-usage-report?${query}`),
      records("trucks"),
    ]);
    const platesByName = new Map(trucks.map(truck => [truck.name, truck.plate || ""]));
    data = response.report.trucks.map(truck => ({
      الشاحنة: truck.name,
      "رقم اللوحة": platesByName.get(truck.name) || "",
      "تواريخ التعبئة": truck.fuel_dates.map(formatDate).join("، "),
      "محطات المحروقات": truck.fuel_stations.join("، "),
      "استهلاك السولار (لتر)": truck.diesel_liters,
      "عمليات التعبئة": truck.refuel_count,
      "تكلفة السولار (₪)": truck.diesel_cost,
      "عمليات الصيانة": truck.repair_count,
      "تكلفة الصيانة (₪)": truck.maintenance_cost,
      "إجمالي تكلفة التشغيل (₪)": truck.total_cost,
    }));
  }
  if (section === "reports") {
    const names = ["invoices", "payments", "diesel", "repairs", "expenses"];
    const groups = await Promise.all(names.map(async name => ({
      name: labels[name],
      records: await records(name, activeFrom, activeTo),
    })));
    const query = `from=${encodeURIComponent(activeFrom)}&to=${encodeURIComponent(activeTo)}`;
    const driverReport = (await api(`/api/external-driver-report?${query}`)).report;
    groups.push({
      name: "السائقون الخارجيون",
      records: driverReport.drivers.flatMap(driver => driver.invoices.map(invoice => ({
        السائق: driver.name,
        ...invoice,
      }))),
    });
    groups.push({
      name: "حركات الموظفين",
      records: await records("employee_transactions", activeFrom, activeTo),
    });
    data = groups.flatMap(group => group.records.map(record => ({ القسم: group.name, ...record })));
  }
  if (!data.length) return toast("لا توجد سجلات لتصديرها.");
  const headers = [...new Set(data.flatMap(row => Object.keys(row)))];
  const csv = "\uFEFF" + [headers, ...data.map(row => headers.map(key => row[key] ?? ""))]
    .map(row => row.map(value => `"${String(value).replace(/"/g, '""')}"`).join(",")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  link.download = `${labels[section] || "تقرير"}-${isoToday}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
}
window.addEventListener("hashchange", render);
render();
