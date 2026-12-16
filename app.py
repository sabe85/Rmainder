import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("FLEET_DB", ROOT / "data" / "fleet.db"))
HOST = os.environ.get("HOST") or ("0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))
MONEY = Decimal("0.01")

FIELDS = {
    "customers": {"name", "phone", "city", "notes"},
    "trucks": {"name", "plate", "notes"},
    "external_drivers": {"name", "phone", "notes"},
    "regions": {"name"},
    "employees": {"name", "phone", "position", "monthly_salary", "notes"},
    "employee_transactions": {"date", "employee", "type", "amount", "month", "method", "note"},
    "invoices": {
        "invoice_no", "date", "customer", "truck", "origin", "destination",
        "internal_employee",
        "cargo", "qty", "unit_price", "discount", "paid", "container",
        "container_enabled", "container_size", "external_driver_enabled",
        "external_driver", "external_driver_rate", "external_driver_paid", "security_enabled",
        "security_checks_per_trip", "security_rate", "payment_method", "check_no",
        "check_due_date", "check_status", "check_note", "note",
        "payment_enabled", "cash_paid", "check_paid",
    },
    "payments": {
        "date", "customer", "invoice_no", "amount", "method", "note",
        "check_no", "check_due_date", "check_status", "check_note",
    },
    "driver_payments": {"date", "external_driver", "amount", "method", "note"},
    "diesel": {"date", "truck", "liters", "unit_price", "station", "method", "note"},
    "repairs": {"date", "truck", "category", "amount", "note"},
    "expenses": {"date", "category", "amount", "method", "note"},
    "checks": {
        "date", "customer", "check_no", "due_date", "amount", "status", "note",
        "invoice_no", "invoice_id", "payment_id",
    },
}
REQUIRED = {
    "customers": {"name"},
    "trucks": {"name"},
    "external_drivers": {"name"},
    "regions": {"name"},
    "employees": {"name"},
    "employee_transactions": {"employee", "type", "amount"},
    "invoices": {"customer", "qty", "unit_price"},
    "payments": {"customer", "amount"},
    "driver_payments": {"external_driver", "amount"},
    "diesel": {"liters", "unit_price"},
    "repairs": {"category", "amount"},
    "expenses": {"category", "amount"},
    "checks": {"customer", "check_no", "amount"},
}
TEXT_FIELDS = {
    "name", "phone", "city", "notes", "invoice_no", "date", "customer", "truck",
    "origin", "destination", "cargo", "container", "note", "method", "station",
    "payment_method", "check_no", "check_due_date", "check_status", "check_note",
    "container_enabled", "container_size",
    "external_driver_enabled", "external_driver", "security_enabled",
    "category", "due_date", "status", "invoice_no",
    "payment_enabled",
    "internal_employee", "employee", "position", "type", "month",
}
NUMERIC_FIELDS = {
    "amount", "qty", "unit_price", "discount", "paid", "liters",
    "external_driver_rate",
    "external_driver_paid", "security_checks_per_trip", "security_rate",
    "invoice_id", "payment_id", "cash_paid", "check_paid",
    "monthly_salary",
}
STATUS_VALUES = {"معلق", "مصروف", "ملغي"}


@contextmanager
def connect(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db(db_path=DB_PATH, demo=True):
    with connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                section TEXT NOT NULL,
                record_date TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT '',
                customer TEXT NOT NULL DEFAULT '',
                truck TEXT NOT NULL DEFAULT '',
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_section_date ON records(section, record_date)"
        )
        count = connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        if demo and count == 0:
            today = date.today().isoformat()
            samples = [
                ("customers", {"name": "شركة النور للنقل", "phone": "0599000000", "city": "نابلس", "notes": "حساب تجريبي"}),
                ("customers", {"name": "مؤسسة طريق الخير", "phone": "0566000000", "city": "رام الله", "notes": ""}),
                ("trucks", {"name": "شاحنة مرسيدس", "plate": "8-123-45", "notes": ""}),
                ("trucks", {"name": "شاحنة فولفو", "plate": "9-456-78", "notes": ""}),
                ("invoices", {"invoice_no": "1544", "date": today, "customer": "شركة النور للنقل", "truck": "شاحنة مرسيدس", "origin": "نابلس", "destination": "رام الله", "cargo": "بضائع عامة", "qty": 4, "unit_price": 3100, "discount": 0, "paid": 2000, "container": "", "note": "فاتورة تجريبية"}),
                ("invoices", {"invoice_no": "1543", "date": today, "customer": "مؤسسة طريق الخير", "truck": "شاحنة فولفو", "origin": "نابلس", "destination": "جنين", "cargo": "مواد بناء", "qty": 1, "unit_price": 2000, "discount": 0, "paid": 2000, "container": "", "note": "فاتورة تجريبية"}),
                ("payments", {"date": today, "customer": "شركة النور للنقل", "invoice_no": "1544", "amount": 1200, "method": "نقداً", "note": "دفعة تجريبية"}),
                ("diesel", {"date": today, "truck": "شاحنة مرسيدس", "liters": 100, "unit_price": 6.5, "station": "محطة المدينة", "method": "نقداً", "note": ""}),
                ("repairs", {"date": today, "truck": "شاحنة فولفو", "category": "صيانة دورية", "amount": 250, "note": ""}),
                ("expenses", {"date": today, "category": "مصاريف طريق", "amount": 80, "method": "نقداً", "note": ""}),
                ("checks", {"date": today, "customer": "شركة النور للنقل", "check_no": "CHK-001", "due_date": today, "amount": 500, "status": "معلق", "note": ""}),
            ]
            for section, payload in samples:
                clean, amount = normalize_record(section, payload)
                save_record(connection, section, clean, amount)


def decimal_value(value, field, optional=False):
    if value in (None, "") and optional:
        return Decimal("0")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"قيمة {field} يجب أن تكون رقمية.")
    if not number.is_finite() or number < 0:
        raise ValueError(f"قيمة {field} يجب أن تكون صفراً أو أكبر.")
    return number


def normalize_record(section, data):
    if section not in FIELDS or not isinstance(data, dict):
        raise ValueError("نوع السجل غير معروف.")
    result = {}
    for key in FIELDS[section]:
        value = data.get(key, "")
        if key in NUMERIC_FIELDS:
            result[key] = float(decimal_value(value, key, key not in REQUIRED[section]))
        elif key in TEXT_FIELDS:
            result[key] = str(value or "").strip()[:500]

    if section == "employee_transactions":
        transaction_date = str(result.get("date") or data.get("date") or date.today().isoformat()).strip()
        try:
            date.fromisoformat(transaction_date)
        except ValueError:
            raise ValueError("صيغة التاريخ غير صحيحة.")
        result["date"] = transaction_date
        month = str(result.get("month") or "").strip()
        if not month:
            month = transaction_date[:7]
        try:
            date.fromisoformat(f"{month}-01")
        except ValueError:
            raise ValueError("صيغة الشهر غير صحيحة.")
        result["month"] = month

    missing = [key for key in REQUIRED[section] if result.get(key) in ("", None, 0, 0.0)]
    if missing:
        raise ValueError("يرجى تعبئة الحقول المطلوبة.")
    result["date"] = result.get("date") or date.today().isoformat()
    if result["date"]:
        try:
            date.fromisoformat(result["date"])
        except ValueError:
            raise ValueError("صيغة التاريخ غير صحيحة.")
    if section == "checks":
        result["status"] = result.get("status") or "معلق"
        if result["status"] not in STATUS_VALUES:
            raise ValueError("حالة الشيك غير صحيحة.")
        if result.get("due_date"):
            try:
                date.fromisoformat(result["due_date"])
            except ValueError:
                raise ValueError("صيغة تاريخ الاستحقاق غير صحيحة.")

    if section == "payments":
        result["method"] = result.get("method") or "نقداً"
        if result["method"] not in {"نقداً", "شيك", "حوالة"}:
            raise ValueError("طريقة الدفع غير صحيحة.")
        if result["method"] == "شيك":
            if result["amount"] <= 0:
                raise ValueError("أدخل مبلغ الشيك.")
            if not result.get("check_no"):
                raise ValueError("أدخل رقم الشيك.")
            result["check_status"] = result.get("check_status") or "معلق"
            if result["check_status"] not in STATUS_VALUES:
                raise ValueError("حالة الشيك غير صحيحة.")
            if result.get("check_due_date"):
                try:
                    date.fromisoformat(result["check_due_date"])
                except ValueError:
                    raise ValueError("صيغة تاريخ استحقاق الشيك غير صحيحة.")
    if section == "employee_transactions":
        if result["type"] not in {"راتب", "سلفة", "خصم"}:
            raise ValueError("نوع حركة الموظف غير صحيحة.")
        result["method"] = result.get("method") or "نقداً"
        if result["method"] not in {"نقداً", "شيك", "حوالة"}:
            raise ValueError("طريقة دفع الرواتب غير صحيحة.")
        else:
            result["check_no"] = ""
            result["check_due_date"] = ""
            result["check_status"] = ""
            result["check_note"] = ""

    if section == "invoices":
        payment_enabled = str(data.get("payment_enabled", "")).lower() in {"yes", "on", "true", "1"}
        if "payment_enabled" not in data:
            payment_enabled = bool(
                Decimal(str(result.get("paid", 0) or 0)) > 0
                or str(data.get("payment_method", "")).lower() in {"شيك", "نقداً وشيك"}
            )
        result["payment_method"] = result.get("payment_method") or "نقداً"
        if not payment_enabled:
            result["paid"] = 0
            result["cash_paid"] = 0
            result["check_paid"] = 0
            result["payment_method"] = "نقداً"
        if result["payment_method"] not in {"نقداً", "شيك", "نقداً وشيك"}:
            raise ValueError("طريقة الدفع غير صحيحة.")
        if result["payment_method"] == "نقداً وشيك":
            result["check_paid"] = float(decimal_value(result.get("check_paid", 0), "مبلغ الشيك"))
            result["cash_paid"] = float(decimal_value(result.get("cash_paid", 0), "المبلغ النقدي"))
            result["paid"] = result["check_paid"] + result["cash_paid"]
        elif result["payment_method"] == "شيك":
            result["check_paid"] = result["paid"]
            result["cash_paid"] = 0
        else:
            result["check_paid"] = 0
            result["cash_paid"] = result["paid"]
        if result["payment_method"] in {"شيك", "نقداً وشيك"}:
            if result["check_paid"] <= 0:
                raise ValueError("أدخل مبلغ الشيك المدفوع.")
            if not result.get("check_no"):
                raise ValueError("أدخل رقم الشيك.")
            result["check_status"] = result.get("check_status") or "معلق"
            if result["check_status"] not in STATUS_VALUES:
                raise ValueError("حالة الشيك غير صحيحة.")
            if result.get("check_due_date"):
                try:
                    date.fromisoformat(result["check_due_date"])
                except ValueError:
                    raise ValueError("صيغة تاريخ استحقاق الشيك غير صحيحة.")
        else:
            result["check_no"] = ""
            result["check_due_date"] = ""
            result["check_status"] = ""
            result["check_note"] = ""
        for toggle in (
            "container_enabled",
            "external_driver_enabled", "security_enabled", "payment_enabled",
        ):
            result[toggle] = "yes" if str(data.get(toggle, "")).lower() in {"yes", "on", "true", "1"} else ""
        if result["container_enabled"] and result.get("container_size") not in {"20 قدم", "40 قدم", "20X20"}:
            raise ValueError("اختر حجم الحاوية: 20 قدم، 40 قدم، أو 20X20.")
        if result["external_driver_enabled"]:
            if not result.get("external_driver"):
                raise ValueError("أدخل اسم السائق الخارجي.")
            if result["external_driver_rate"] <= 0:
                raise ValueError("أدخل أجرة السائق الخارجي لكل نقلة.")
        else:
            result["external_driver"] = ""
            result["external_driver_rate"] = 0
            if result["external_driver_paid"] > 0:
                raise ValueError("لا يمكن تسجيل دفعة دون تحديد سائق خارجي.")
            result["external_driver_paid"] = 0
        if result["security_enabled"]:
            checks = Decimal(str(result["security_checks_per_trip"]))
            if checks <= 0 or checks != checks.to_integral_value():
                raise ValueError("أدخل عدد الفحوص الأمنية الصحيح لكل نقلة.")
            if result["security_rate"] <= 0:
                raise ValueError("أدخل تكلفة الفحص الأمني الواحد.")
        else:
            result["security_checks_per_trip"] = 0
            result["security_rate"] = 0
        qty = Decimal(str(result["qty"]))
        unit_price = Decimal(str(result["unit_price"]))
        discount = Decimal(str(result.get("discount", 0)))
        paid = Decimal(str(result.get("paid", 0)))
        fees = Decimal("0")
        if result["external_driver_enabled"]:
            fees += Decimal(str(result["external_driver_rate"])) * qty
        if result["security_enabled"]:
            fees += (
                Decimal(str(result["security_checks_per_trip"]))
                * Decimal(str(result["security_rate"]))
                * qty
            )
        driver_payable = (
            Decimal(str(result["external_driver_rate"])) * qty
            if result["external_driver_enabled"]
            else Decimal("0")
        )
        if result["security_enabled"] and result["external_driver_enabled"]:
            driver_payable += (
                Decimal(str(result["security_checks_per_trip"]))
                * Decimal(str(result["security_rate"]))
                * qty
            )
        if Decimal(str(result["external_driver_paid"])) > driver_payable:
            raise ValueError("دفعة السائق لا يمكن أن تتجاوز مستحقه على هذه الفاتورة.")
        subtotal = (qty * unit_price + fees).quantize(MONEY, rounding=ROUND_HALF_UP)
        if subtotal <= 0:
            raise ValueError("يجب أن يكون إجمالي الفاتورة أكبر من صفر.")
        if discount > subtotal:
            raise ValueError("لا يمكن أن يتجاوز الخصم إجمالي الفاتورة.")
        if paid > subtotal - discount:
            raise ValueError("المبلغ المدفوع لا يمكن أن يتجاوز صافي الفاتورة.")
        result["amount"] = float(subtotal - discount)
        result["qty"] = float(qty)
        result["unit_price"] = float(unit_price)
    elif section == "diesel":
        liters = Decimal(str(result["liters"]))
        unit_price = Decimal(str(result["unit_price"]))
        result["amount"] = float((liters * unit_price).quantize(MONEY, rounding=ROUND_HALF_UP))
    else:
        result["amount"] = float(
            Decimal(str(result.get("amount", 0))).quantize(MONEY, rounding=ROUND_HALF_UP)
        )
    return result, result["amount"]


def save_record(connection, section, payload, amount):
    connection.execute(
        """INSERT INTO records(section, record_date, amount, status, customer, truck, payload)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            section,
            payload.get("date") or date.today().isoformat(),
            amount,
            payload.get("status", ""),
            payload.get("customer", ""),
            payload.get("truck", ""),
            json.dumps(payload, ensure_ascii=False),
        ),
    )


def find_invoice_check(connection, invoice_id):
    rows = connection.execute(
        "SELECT id, payload FROM records WHERE section = 'checks'"
    ).fetchall()
    for row in rows:
        if float(json.loads(row["payload"]).get("invoice_id", 0) or 0) == invoice_id:
            return row
    return None


def find_payment_check(connection, payment_id):
    rows = connection.execute(
        "SELECT id, payload FROM records WHERE section = 'checks'"
    ).fetchall()
    for row in rows:
        if float(json.loads(row["payload"]).get("payment_id", 0) or 0) == payment_id:
            return row
    return None


def build_invoice_check(invoice_id, invoice):
    check_amount = (
        float(invoice.get("check_paid", 0) or 0)
        if invoice.get("payment_method") == "نقداً وشيك"
        else float(invoice.get("paid", 0) or 0)
    )
    return normalize_record(
        "checks",
        {
            "date": invoice["date"],
            "customer": invoice["customer"],
            "check_no": invoice["check_no"],
            "due_date": invoice.get("check_due_date", ""),
            "amount": check_amount,
            "status": invoice.get("check_status") or "معلق",
            "note": invoice.get("check_note", ""),
            "invoice_no": invoice.get("invoice_no", ""),
            "invoice_id": invoice_id,
        },
    )


def build_payment_check(payment_id, payment):
    return normalize_record(
        "checks",
        {
            "date": payment["date"],
            "customer": payment["customer"],
            "check_no": payment["check_no"],
            "due_date": payment.get("check_due_date", ""),
            "amount": payment["amount"],
            "status": payment.get("check_status") or "معلق",
            "note": payment.get("check_note", ""),
            "invoice_no": payment.get("invoice_no", ""),
            "payment_id": payment_id,
        },
    )


def sync_invoice_check(connection, invoice_id, invoice):
    check_payload, check_amount = build_invoice_check(invoice_id, invoice)
    existing = find_invoice_check(connection, invoice_id)
    if existing:
        connection.execute(
            """UPDATE records
               SET record_date = ?, amount = ?, status = ?, customer = ?, payload = ?
               WHERE section = 'checks' AND id = ?""",
            (
                check_payload["date"],
                check_amount,
                check_payload["status"],
                check_payload["customer"],
                json.dumps(check_payload, ensure_ascii=False),
                existing["id"],
            ),
        )
    else:
        save_record(connection, "checks", check_payload, check_amount)


def sync_payment_check(connection, payment_id, payment):
    existing = find_payment_check(connection, payment_id)
    if payment["method"] != "شيك":
        if existing:
            connection.execute(
                "DELETE FROM records WHERE section = 'checks' AND id = ?",
                (existing["id"],),
            )
        return
    check_payload, check_amount = build_payment_check(payment_id, payment)
    if existing:
        connection.execute(
            """UPDATE records
               SET record_date = ?, amount = ?, status = ?, customer = ?, payload = ?
               WHERE section = 'checks' AND id = ?""",
            (
                check_payload["date"],
                check_amount,
                check_payload["status"],
                check_payload["customer"],
                json.dumps(check_payload, ensure_ascii=False),
                existing["id"],
            ),
        )
    else:
        save_record(connection, "checks", check_payload, check_amount)


def create_record(db_path, section, data):
    payload, amount = normalize_record(section, data)
    with connect(db_path) as connection:
        if section in {"external_drivers", "regions", "employees"}:
            connection.execute("BEGIN IMMEDIATE")
            ensure_unique_reference_name(connection, section, payload["name"])
        if section == "employee_transactions":
            ensure_employee_exists(connection, payload["employee"])
        if section == "invoices" and payload.get("internal_employee"):
            ensure_employee_exists(connection, payload["internal_employee"])
        if section == "driver_payments":
            connection.execute("BEGIN IMMEDIATE")
            validate_driver_payment(connection, payload, amount)
        if section == "payments":
            connection.execute("BEGIN IMMEDIATE")
        if section == "payments" and payload.get("invoice_no"):
            validate_linked_payment(connection, payload, amount)
        if section == "invoices" and payload.get("invoice_no"):
            ensure_invoice_number_available(connection, payload["invoice_no"])
        cursor = connection.execute(
            """INSERT INTO records(section, record_date, amount, status, customer, truck, payload)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                section,
                payload.get("date") or date.today().isoformat(),
                amount,
                payload.get("status", ""),
                payload.get("customer", ""),
                payload.get("truck", ""),
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        record_id = cursor.lastrowid
        if section == "invoices" and payload["payment_method"] in {"شيك", "نقداً وشيك"}:
            sync_invoice_check(connection, record_id, payload)
        if section == "payments" and payload["method"] == "شيك":
            sync_payment_check(connection, record_id, payload)
    return {"id": record_id, **payload}


def ensure_invoice_number_available(connection, invoice_no, exclude_id=None):
    rows = connection.execute("SELECT id, payload FROM records WHERE section = 'invoices'").fetchall()
    for row in rows:
        if row["id"] != exclude_id and json.loads(row["payload"]).get("invoice_no") == invoice_no:
            raise ValueError("رقم الفاتورة مستخدم من قبل.")


def ensure_unique_reference_name(connection, section, name, exclude_id=None):
    rows = connection.execute(
        "SELECT id, payload FROM records WHERE section = ?",
        (section,),
    ).fetchall()
    normalized_name = name.casefold()
    for row in rows:
        if row["id"] == exclude_id:
            continue
        existing_name = json.loads(row["payload"]).get("name", "")
        if existing_name.casefold() == normalized_name:
            if section == "external_drivers":
                label = "اسم السائق"
            elif section == "employees":
                label = "اسم الموظف"
            else:
                label = "اسم المنطقة"
            raise ValueError(f"{label} مسجل من قبل.")


def ensure_employee_exists(connection, employee_name):
    employee_name = str(employee_name or "").strip()
    if not employee_name:
        raise ValueError("اختر موظفاً مسجلاً.")
    for row in connection.execute(
        "SELECT payload FROM records WHERE section = 'employees'"
    ).fetchall():
        employee = json.loads(row["payload"])
        if employee.get("name") == employee_name:
            return
    raise ValueError("الموظف غير مسجل. أضفه أولاً من شاشة الموظفين.")

def validate_linked_payment(connection, payload, amount, exclude_id=None):
    invoice = None
    for row in connection.execute("SELECT payload FROM records WHERE section = 'invoices'").fetchall():
        candidate = json.loads(row["payload"])
        if (
            candidate.get("invoice_no") == payload["invoice_no"]
            and candidate.get("customer") == payload["customer"]
        ):
            invoice = candidate
            break
    if invoice is None:
        raise ValueError("لم يتم العثور على فاتورة بهذا الرقم لهذا الزبون.")
    previous_payments = 0.0
    for row in connection.execute(
        "SELECT id, payload FROM records WHERE section = 'payments'"
    ).fetchall():
        payment = json.loads(row["payload"])
        if (
            row["id"] != exclude_id
            and payment.get("invoice_no") == payload["invoice_no"]
            and payment.get("customer") == payload["customer"]
        ):
            previous_payments += float(payment.get("amount", 0))
    remaining = float(invoice.get("amount", 0)) - float(invoice.get("paid", 0)) - previous_payments
    if amount > remaining:
        raise ValueError(f"قيمة الدفعة أكبر من المتبقي على الفاتورة ({remaining:.2f} ₪).")


def driver_earnings(connection, driver_name, exclude_invoice_id=None):
    earned = Decimal("0")
    for row in connection.execute(
        "SELECT id, payload FROM records WHERE section = 'invoices'"
    ).fetchall():
        invoice = json.loads(row["payload"])
        if (
            row["id"] != exclude_invoice_id
            and invoice.get("external_driver_enabled") == "yes"
            and invoice.get("external_driver") == driver_name
        ):
            _, _, _, _, total_cost = invoice_driver_costs(invoice)
            earned += total_cost
    return earned


def driver_payments_total(connection, driver_name, exclude_payment_id=None, exclude_invoice_id=None):
    total = Decimal("0")
    for row in connection.execute(
        "SELECT id, payload FROM records WHERE section = 'invoices'"
    ).fetchall():
        invoice = json.loads(row["payload"])
        if (
            row["id"] != exclude_invoice_id
            and invoice.get("external_driver_enabled") == "yes"
            and invoice.get("external_driver") == driver_name
        ):
            total += Decimal(str(invoice.get("external_driver_paid", 0) or 0))
    for row in connection.execute(
        "SELECT id, payload FROM records WHERE section = 'driver_payments'"
    ).fetchall():
        payment = json.loads(row["payload"])
        if row["id"] != exclude_payment_id and payment.get("external_driver") == driver_name:
            total += Decimal(str(payment.get("amount", 0)))
    return total


def validate_driver_payment(connection, payload, amount, exclude_id=None):
    driver_name = payload.get("external_driver", "")
    earned = driver_earnings(connection, driver_name)
    if earned == 0:
        raise ValueError("لم يتم العثور على مستحقات لهذا السائق الخارجي.")
    previous_payments = driver_payments_total(connection, driver_name, exclude_id)
    remaining = earned - previous_payments
    if Decimal(str(amount)) > remaining:
        raise ValueError(f"قيمة الدفعة أكبر من المتبقي للسائق ({remaining:.2f} ₪).")


def get_record(db_path, section, record_id):
    if section not in FIELDS:
        raise ValueError("القسم غير معروف.")
    with connect(db_path) as connection:
        row = connection.execute(
            "SELECT id, payload FROM records WHERE section = ? AND id = ?",
            (section, record_id),
        ).fetchone()
        if not row:
            return None
        payload = json.loads(row["payload"])
        if section == "invoices":
            payments = connection.execute(
                "SELECT payload FROM records WHERE section = 'payments'"
            ).fetchall()
            effective_paid = float(payload.get("paid", 0)) + sum(
                float(payment.get("amount", 0))
                for payment in (json.loads(item["payload"]) for item in payments)
                if payment.get("invoice_no") == payload.get("invoice_no")
                and payment.get("customer") == payload.get("customer")
            )
            return {"id": row["id"], **payload, "effective_paid": effective_paid}
        return {"id": row["id"], **payload}


def update_record(db_path, section, record_id, data):
    payload, amount = normalize_record(section, data)
    with connect(db_path) as connection:
        if section in {"invoices", "driver_payments", "payments", "checks", "external_drivers", "regions", "employees", "employee_transactions"}:
            connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT payload FROM records WHERE section = ? AND id = ?",
            (section, record_id),
        ).fetchone()
        if not existing:
            return None
        old_payload = json.loads(existing["payload"])
        if section in {"external_drivers", "regions", "employees"}:
            ensure_unique_reference_name(connection, section, payload["name"], record_id)
        if section == "employee_transactions":
            ensure_employee_exists(connection, payload["employee"])
        if section == "invoices" and payload.get("internal_employee"):
            ensure_employee_exists(connection, payload["internal_employee"])
        if section == "external_drivers" and old_payload.get("name") != payload.get("name"):
            for linked_section in ("invoices", "driver_payments"):
                linked_rows = connection.execute(
                    "SELECT id, payload FROM records WHERE section = ?",
                    (linked_section,),
                ).fetchall()
                for linked_row in linked_rows:
                    linked_payload = json.loads(linked_row["payload"])
                    if linked_payload.get("external_driver") == old_payload["name"]:
                        linked_payload["external_driver"] = payload["name"]
                        connection.execute(
                            "UPDATE records SET payload = ? WHERE section = ? AND id = ?",
                            (
                                json.dumps(linked_payload, ensure_ascii=False),
                                linked_section,
                                linked_row["id"],
                            ),
                        )
        if section == "employees" and old_payload.get("name") != payload.get("name"):
            for linked_section in ("invoices", "employee_transactions"):
                linked_rows = connection.execute(
                    "SELECT id, payload FROM records WHERE section = ?",
                    (linked_section,),
                ).fetchall()
                for linked_row in linked_rows:
                    linked_payload = json.loads(linked_row["payload"])
                    key = "internal_employee" if linked_section == "invoices" else "employee"
                    if linked_payload.get(key) == old_payload["name"]:
                        linked_payload[key] = payload["name"]
                        connection.execute(
                            "UPDATE records SET payload = ? WHERE section = ? AND id = ?",
                            (
                                json.dumps(linked_payload, ensure_ascii=False),
                                linked_section,
                                linked_row["id"],
                            ),
                        )
        if section == "checks":
            payload["invoice_id"] = old_payload.get("invoice_id", 0)
            payload["payment_id"] = old_payload.get("payment_id", 0)
            payload["invoice_no"] = old_payload.get("invoice_no", "")
            if payload["invoice_id"]:
                invoice_row = connection.execute(
                    "SELECT payload FROM records WHERE section = 'invoices' AND id = ?",
                    (int(payload["invoice_id"]),),
                ).fetchone()
                if not invoice_row:
                    raise ValueError("الفاتورة المرتبطة بالشيك غير موجودة.")
                invoice = json.loads(invoice_row["payload"])
                if payload["customer"] != invoice.get("customer"):
                    raise ValueError("لا يمكن تغيير الزبون في شيك مرتبط بفاتورة.")
                linked_payments = connection.execute(
                    "SELECT payload FROM records WHERE section = 'payments'"
                ).fetchall()
                other_payments = sum(
                    float(payment.get("amount", 0))
                    for payment in (json.loads(row["payload"]) for row in linked_payments)
                    if payment.get("invoice_no") == invoice.get("invoice_no")
                    and payment.get("customer") == invoice.get("customer")
                )
                if other_payments + payload["amount"] > float(invoice.get("amount", 0)):
                    raise ValueError("قيمة الشيك تتجاوز المتبقي على الفاتورة.")
                invoice.update({
                    "cash_paid": (
                        float(invoice.get("cash_paid", 0) or 0)
                        if invoice.get("payment_method") == "نقداً وشيك"
                        else 0
                    ),
                    "check_paid": payload["amount"],
                    "paid": (
                        float(invoice.get("cash_paid", 0) or 0) + payload["amount"]
                        if invoice.get("payment_method") == "نقداً وشيك"
                        else payload["amount"]
                    ),
                    "payment_method": (
                        "نقداً وشيك"
                        if invoice.get("payment_method") == "نقداً وشيك"
                        else "شيك"
                    ),
                    "check_no": payload["check_no"],
                    "check_due_date": payload["due_date"],
                    "check_status": payload["status"],
                    "check_note": payload["note"],
                })
                connection.execute(
                    "UPDATE records SET payload = ? WHERE section = 'invoices' AND id = ?",
                    (json.dumps(invoice, ensure_ascii=False), int(payload["invoice_id"])),
                )
            elif payload["payment_id"]:
                payment_id = int(payload["payment_id"])
                payment_row = connection.execute(
                    "SELECT payload FROM records WHERE section = 'payments' AND id = ?",
                    (payment_id,),
                ).fetchone()
                if not payment_row:
                    raise ValueError("الدفعة المرتبطة بالشيك غير موجودة.")
                payment = json.loads(payment_row["payload"])
                if payload["customer"] != payment.get("customer"):
                    raise ValueError("لا يمكن تغيير الزبون في شيك مرتبط بدفعة.")
                payment.update({
                    "date": payload["date"],
                    "amount": payload["amount"],
                    "method": "شيك",
                    "check_no": payload["check_no"],
                    "check_due_date": payload["due_date"],
                    "check_status": payload["status"],
                    "check_note": payload["note"],
                })
                if payment.get("invoice_no"):
                    validate_linked_payment(
                        connection,
                        payment,
                        payload["amount"],
                        payment_id,
                    )
                connection.execute(
                    """UPDATE records
                       SET record_date = ?, amount = ?, customer = ?, payload = ?
                       WHERE section = 'payments' AND id = ?""",
                    (
                        payment["date"],
                        payment["amount"],
                        payment["customer"],
                        json.dumps(payment, ensure_ascii=False),
                        payment_id,
                    ),
                )
        if section == "invoices":
            linked_check = find_invoice_check(connection, record_id)
            if linked_check and payload["payment_method"] not in {"شيك", "نقداً وشيك"}:
                raise ValueError("احذف الشيك المرتبط من قائمة الشيكات قبل تغيير طريقة الدفع.")
            old_driver = (
                old_payload.get("external_driver", "")
                if old_payload.get("external_driver_enabled") == "yes"
                else ""
            )
            new_driver = (
                payload.get("external_driver", "")
                if payload.get("external_driver_enabled") == "yes"
                else ""
            )
            for driver_name in {old_driver, new_driver} - {""}:
                earned = driver_earnings(connection, driver_name)
                if old_driver == driver_name:
                    _, _, _, _, old_cost = invoice_driver_costs(old_payload)
                    earned -= old_cost
                if new_driver == driver_name:
                    _, _, _, _, new_cost = invoice_driver_costs(payload)
                    earned += new_cost
                paid = driver_payments_total(connection, driver_name, exclude_invoice_id=record_id)
                if new_driver == driver_name:
                    paid += Decimal(str(payload.get("external_driver_paid", 0) or 0))
                if paid > earned:
                    raise ValueError("لا يمكن تعديل مستحقات السائق إلى مبلغ أقل من الدفعات المسجلة له.")
            linked_payments = connection.execute(
                "SELECT payload FROM records WHERE section = 'payments'"
            ).fetchall()
            linked_total = sum(
                float(payment.get("amount", 0))
                for payment in (json.loads(row["payload"]) for row in linked_payments)
                if payment.get("invoice_no") == old_payload.get("invoice_no")
                and payment.get("customer") == old_payload.get("customer")
            )
            if linked_total + float(payload.get("paid", 0)) > amount:
                raise ValueError("إجمالي المدفوع لا يمكن أن يتجاوز صافي الفاتورة.")
            if old_payload.get("invoice_no") != payload.get("invoice_no") or old_payload.get("customer") != payload.get("customer"):
                if any(
                    payment.get("invoice_no") == old_payload.get("invoice_no")
                    and payment.get("customer") == old_payload.get("customer")
                    for payment in (json.loads(row["payload"]) for row in linked_payments)
                ):
                    raise ValueError("لا يمكن تغيير رقم الفاتورة أو الزبون بعد تسجيل دفعة مرتبطة بها.")
            if payload.get("invoice_no"):
                ensure_invoice_number_available(connection, payload["invoice_no"], record_id)
        if section == "payments" and payload.get("invoice_no"):
            validate_linked_payment(connection, payload, amount, record_id)
        if section == "driver_payments":
            validate_driver_payment(connection, payload, amount, record_id)
        connection.execute(
            """UPDATE records
               SET record_date = ?, amount = ?, status = ?, customer = ?, truck = ?, payload = ?
               WHERE section = ? AND id = ?""",
            (
                payload.get("date") or date.today().isoformat(),
                amount,
                payload.get("status", ""),
                payload.get("customer", ""),
                payload.get("truck", ""),
                json.dumps(payload, ensure_ascii=False),
                section,
                record_id,
            ),
        )
        if section == "invoices" and payload["payment_method"] in {"شيك", "نقداً وشيك"}:
            sync_invoice_check(connection, record_id, payload)
        if section == "payments":
            sync_payment_check(connection, record_id, payload)
    return {"id": record_id, **payload}


def delete_record(db_path, section, record_id):
    if section not in FIELDS or record_id <= 0:
        raise ValueError("بيانات الحذف غير صالحة.")
    with connect(db_path) as connection:
        if section in {"invoices", "payments"}:
            connection.execute("BEGIN IMMEDIATE")
        if section == "payments":
            linked_check = find_payment_check(connection, record_id)
            if linked_check:
                connection.execute(
                    "DELETE FROM records WHERE section = 'checks' AND id = ?",
                    (linked_check["id"],),
                )
        if section == "invoices":
            invoice_row = connection.execute(
                "SELECT payload FROM records WHERE section = ? AND id = ?",
                (section, record_id),
            ).fetchone()
            if invoice_row:
                invoice = json.loads(invoice_row["payload"])
                if find_invoice_check(connection, record_id):
                    raise ValueError("احذف الشيك المرتبط من قائمة الشيكات قبل حذف الفاتورة.")
                driver_name = (
                    invoice.get("external_driver", "")
                    if invoice.get("external_driver_enabled") == "yes"
                    else ""
                )
                if driver_name:
                    remaining_earned = driver_earnings(connection, driver_name, record_id)
                    if driver_payments_total(connection, driver_name, exclude_invoice_id=record_id) > remaining_earned:
                        raise ValueError("لا يمكن حذف الفاتورة لأن الدفعات المسجلة ستتجاوز مستحقات السائق المتبقية.")
                payment_rows = connection.execute(
                    "SELECT payload FROM records WHERE section = 'payments'"
                ).fetchall()
                if any(
                    (payment := json.loads(row["payload"])).get("invoice_no") == invoice.get("invoice_no")
                    and payment.get("customer") == invoice.get("customer")
                    for row in payment_rows
                ):
                    raise ValueError("احذف الدفعات المرتبطة بالفاتورة قبل حذفها.")
        if section == "checks":
            connection.execute("BEGIN IMMEDIATE")
            check_row = connection.execute(
                "SELECT payload FROM records WHERE section = 'checks' AND id = ?",
                (record_id,),
            ).fetchone()
            if check_row:
                check = json.loads(check_row["payload"])
                invoice_id = int(float(check.get("invoice_id", 0) or 0))
                payment_id = int(float(check.get("payment_id", 0) or 0))
                if invoice_id:
                    invoice_row = connection.execute(
                        "SELECT payload FROM records WHERE section = 'invoices' AND id = ?",
                        (invoice_id,),
                    ).fetchone()
                    if invoice_row:
                        invoice = json.loads(invoice_row["payload"])
                        cash_paid = (
                            float(invoice.get("cash_paid", 0) or 0)
                            if invoice.get("payment_method") == "نقداً وشيك"
                            else 0
                        )
                        invoice.update({
                            "paid": cash_paid,
                            "check_paid": 0,
                            "payment_method": "نقداً",
                            "check_no": "",
                            "check_due_date": "",
                            "check_status": "",
                            "check_note": "",
                        })
                        connection.execute(
                            "UPDATE records SET payload = ? WHERE section = 'invoices' AND id = ?",
                            (json.dumps(invoice, ensure_ascii=False), invoice_id),
                        )
                elif payment_id:
                    connection.execute(
                        "DELETE FROM records WHERE section = 'payments' AND id = ?",
                        (payment_id,),
                    )
        cursor = connection.execute(
            "DELETE FROM records WHERE id = ? AND section = ?",
            (record_id, section),
        )
    return cursor.rowcount > 0


def list_records(db_path, section, start="", end=""):
    if section not in FIELDS:
        raise ValueError("القسم غير معروف.")
    clauses = ["section = ?"]
    params = [section]
    if start:
        clauses.append("record_date >= ?")
        params.append(start)
    if end:
        clauses.append("record_date <= ?")
        params.append(end)
    query = "SELECT id, payload FROM records WHERE " + " AND ".join(clauses) + " ORDER BY record_date DESC, id DESC"
    with connect(db_path) as connection:
        rows = connection.execute(query, params).fetchall()
        payments = []
        if section == "invoices":
            payments = [
                json.loads(row["payload"])
                for row in connection.execute(
                    "SELECT payload FROM records WHERE section = 'payments'"
                ).fetchall()
            ]
    result = []
    for row in rows:
        payload = json.loads(row["payload"])
        if section == "invoices":
            payload["paid"] = float(payload.get("paid", 0)) + sum(
                float(payment.get("amount", 0))
                for payment in payments
                if payment.get("invoice_no") == payload.get("invoice_no")
                and payment.get("customer") == payload.get("customer")
            )
        result.append({"id": row["id"], **payload})
    return result


def get_summary(db_path, start="", end=""):
    clauses = []
    params = []
    if start:
        clauses.append("record_date >= ?")
        params.append(start)
    if end:
        clauses.append("record_date <= ?")
        params.append(end)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with connect(db_path) as connection:
        grouped = connection.execute(
            "SELECT section, SUM(amount) AS total, COUNT(*) AS count FROM records" + where + " GROUP BY section",
            params,
        ).fetchall()
        invoices = connection.execute(
            "SELECT payload FROM records WHERE section = 'invoices'"
            + ((" AND " + " AND ".join(clauses)) if clauses else ""),
            params,
        ).fetchall()
        payments = [
            json.loads(row["payload"])
            for row in connection.execute(
                "SELECT payload FROM records WHERE section = 'payments'"
            ).fetchall()
        ]
        check_clauses = ["section = 'checks'", "status != ?"]
        check_params = ["ملغي"]
        if start:
            check_clauses.append("record_date >= ?")
            check_params.append(start)
        if end:
            check_clauses.append("record_date <= ?")
            check_params.append(end)
        check_receipts = connection.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM records WHERE "
            + " AND ".join(check_clauses),
            check_params,
        ).fetchone()[0]
        customers = connection.execute("SELECT COUNT(*) FROM records WHERE section='customers'").fetchone()[0]
    totals = {section: {"total": 0, "count": 0} for section in FIELDS}
    for row in grouped:
        totals[row["section"]] = {"total": round(row["total"] or 0, 2), "count": row["count"]}
    invoice_payloads = [json.loads(row["payload"]) for row in invoices]
    paid_on_invoices = sum(float(invoice.get("paid", 0) or 0) for invoice in invoice_payloads)
    outstanding = sum(
        max(
            0,
            float(invoice.get("amount", 0) or 0)
            - float(invoice.get("paid", 0) or 0)
            - sum(
                float(payment.get("amount", 0) or 0)
                for payment in payments
                if payment.get("invoice_no") == invoice.get("invoice_no")
                and payment.get("customer") == invoice.get("customer")
            ),
        )
        for invoice in invoice_payloads
    )
    external_driver_costs = get_external_driver_report(db_path, start, end)["total_cost"]
    employee_costs = sum(
        float(row.get("amount", 0) or 0)
        for row in list_records(db_path, "employee_transactions", start, end)
        if row.get("type") == "راتب"
    )
    return {
        "sections": totals,
        "outstanding": round(outstanding, 2),
        "paid_on_invoices": round(paid_on_invoices, 2),
        "check_receipts": round(check_receipts or 0, 2),
        "external_driver_costs": external_driver_costs,
        "employee_costs": round(employee_costs, 2),
        "customers": customers,
    }


def get_customer_report(db_path, customer_name):
    customer_name = str(customer_name or "").strip()
    if not customer_name or len(customer_name) > 200:
        raise ValueError("اسم الزبون غير صالح.")
    customer = next(
        (row for row in list_records(db_path, "customers") if row["name"] == customer_name),
        {"name": customer_name, "phone": "", "city": ""},
    )
    invoices = [
        row for row in list_records(db_path, "invoices")
        if row.get("customer") == customer_name
    ]
    payments = [
        row for row in list_records(db_path, "payments")
        if row.get("customer") == customer_name
    ]
    invoice_total = sum(float(invoice.get("amount", 0) or 0) for invoice in invoices)
    invoice_paid = sum(float(invoice.get("paid", 0) or 0) for invoice in invoices)
    linked_payments = sum(
        float(payment.get("amount", 0) or 0)
        for payment in payments
        if payment.get("invoice_no")
    )
    unapplied_payments = sum(
        float(payment.get("amount", 0) or 0)
        for payment in payments
        if not payment.get("invoice_no")
    )
    total_paid = invoice_paid + unapplied_payments
    outstanding = sum(
        max(0, float(invoice.get("amount", 0) or 0) - float(invoice.get("paid", 0) or 0))
        for invoice in invoices
    ) - unapplied_payments
    return {
        "customer": customer,
        "invoices": invoices,
        "payments": payments,
        "invoice_total": round(invoice_total, 2),
        "paid_total": round(total_paid, 2),
        "outstanding": round(outstanding, 2),
        "unapplied_payments": round(unapplied_payments, 2),
        "linked_payments": round(linked_payments, 2),
    }


def get_employee_report(db_path, employee_name, month=""):
    employee_name = str(employee_name or "").strip()
    if not employee_name:
        raise ValueError("اختر موظفاً.")
    if month:
        try:
            date.fromisoformat(f"{month}-01")
        except ValueError:
            raise ValueError("صيغة الشهر غير صحيحة.")

    employee = next(
        (row for row in list_records(db_path, "employees") if row["name"] == employee_name),
        {"name": employee_name, "phone": "", "position": "", "monthly_salary": 0, "notes": ""},
    )
    transactions = [
        row for row in list_records(db_path, "employee_transactions")
        if row.get("employee") == employee_name
        and (not month or row.get("month") == month)
    ]
    salaries = sum(
        float(row.get("amount", 0) or 0)
        for row in transactions if row.get("type") == "راتب"
    )
    advances = sum(
        float(row.get("amount", 0) or 0)
        for row in transactions if row.get("type") == "سلفة"
    )
    deductions = sum(
        float(row.get("amount", 0) or 0)
        for row in transactions if row.get("type") == "خصم"
    )
    invoices = [
        row for row in list_records(db_path, "invoices")
        if row.get("internal_employee") == employee_name
        and (not month or str(row.get("date", ""))[:7] == month)
    ]
    trips = sum(float(row.get("qty", 0) or 0) for row in invoices)
    return {
        "employee": employee,
        "month": month,
        "transactions": transactions,
        "invoices": invoices,
        "invoice_count": len(invoices),
        "trips": round(trips, 2),
        "salaries": round(salaries, 2),
        "advances": round(advances, 2),
        "deductions": round(deductions, 2),
        "net_paid": round(salaries - advances - deductions, 2),
    }


def get_truck_usage_report(db_path, start="", end=""):
    for selected_date in (start, end):
        if selected_date:
            try:
                date.fromisoformat(selected_date)
            except ValueError:
                raise ValueError("صيغة تاريخ التقرير غير صحيحة.")
    if start and end and start > end:
        raise ValueError("تاريخ بداية التقرير يجب أن يسبق تاريخ النهاية.")

    trucks = {}

    def get_truck(name):
        name = str(name or "").strip()
        return trucks.setdefault(name, {
            "name": name or "غير محددة",
            "diesel_liters": Decimal("0"),
            "diesel_cost": Decimal("0"),
            "refuel_count": 0,
            "fuel_dates": [],
            "fuel_stations": [],
            "maintenance_cost": Decimal("0"),
            "repair_count": 0,
        })

    for truck in list_records(db_path, "trucks"):
        get_truck(truck.get("name"))
    for record in list_records(db_path, "diesel", start, end):
        truck = get_truck(record.get("truck"))
        truck["diesel_liters"] += Decimal(str(record.get("liters", 0) or 0))
        truck["diesel_cost"] += Decimal(str(record.get("amount", 0) or 0))
        truck["refuel_count"] += 1
        fuel_date = str(record.get("date") or "").strip()
        if fuel_date and fuel_date not in truck["fuel_dates"]:
            truck["fuel_dates"].append(fuel_date)
        station = str(record.get("station") or "").strip()
        if station and station not in truck["fuel_stations"]:
            truck["fuel_stations"].append(station)
    for record in list_records(db_path, "repairs", start, end):
        truck = get_truck(record.get("truck"))
        truck["maintenance_cost"] += Decimal(str(record.get("amount", 0) or 0))
        truck["repair_count"] += 1

    result = []
    for truck in sorted(trucks.values(), key=lambda item: item["name"].casefold()):
        truck["total_cost"] = truck["diesel_cost"] + truck["maintenance_cost"]
        truck["fuel_dates"].sort()
        truck["fuel_stations"].sort(key=str.casefold)
        for field in ("diesel_liters", "diesel_cost", "maintenance_cost", "total_cost"):
            truck[field] = round(float(truck[field]), 2)
        result.append(truck)
    return {
        "trucks": result,
        "diesel_liters": round(sum(truck["diesel_liters"] for truck in result), 2),
        "diesel_cost": round(sum(truck["diesel_cost"] for truck in result), 2),
        "maintenance_cost": round(sum(truck["maintenance_cost"] for truck in result), 2),
        "total_cost": round(sum(truck["total_cost"] for truck in result), 2),
    }


def invoice_driver_costs(invoice):
    qty = Decimal(str(invoice.get("qty", 0) or 0))
    driver_cost = (
        Decimal(str(invoice.get("external_driver_rate", 0) or 0)) * qty
        if invoice.get("external_driver_enabled") == "yes"
        else Decimal("0")
    )
    security_checks = (
        Decimal(str(invoice.get("security_checks_per_trip", 0) or 0)) * qty
        if invoice.get("security_enabled") == "yes"
        else Decimal("0")
    )
    security_cost = (
        security_checks * Decimal(str(invoice.get("security_rate", 0) or 0))
        if invoice.get("security_enabled") == "yes"
        else Decimal("0")
    )
    return qty, driver_cost, security_checks, security_cost, driver_cost + security_cost


def get_external_driver_report(db_path, start="", end=""):
    for selected_date in (start, end):
        if selected_date:
            try:
                date.fromisoformat(selected_date)
            except ValueError:
                raise ValueError("صيغة تاريخ التقرير غير صحيحة.")
    if start and end and start > end:
        raise ValueError("تاريخ بداية التقرير يجب أن يسبق تاريخ النهاية.")

    drivers = {}
    for invoice in list_records(db_path, "invoices", start, end):
        if invoice.get("external_driver_enabled") != "yes" or not invoice.get("external_driver"):
            continue
        name = invoice["external_driver"]
        qty, driver_cost, security_checks, security_cost, total_cost = invoice_driver_costs(invoice)
        item = {
            "id": invoice["id"],
            "invoice_no": invoice.get("invoice_no", ""),
            "date": invoice.get("date", ""),
            "customer": invoice.get("customer", ""),
            "origin": invoice.get("origin", ""),
            "destination": invoice.get("destination", ""),
            "qty": float(qty),
            "driver_cost": float(driver_cost),
            "security_checks": float(security_checks),
            "security_cost": float(security_cost),
            "external_driver_paid": float(invoice.get("external_driver_paid", 0) or 0),
            "total_cost": float(total_cost),
        }
        driver = drivers.setdefault(name, {
            "name": name,
            "invoice_count": 0,
            "trips": Decimal("0"),
            "driver_cost": Decimal("0"),
            "security_checks": Decimal("0"),
            "security_cost": Decimal("0"),
            "total_cost": Decimal("0"),
            "invoices": [],
        })
        driver["invoice_count"] += 1
        driver["trips"] += qty
        driver["driver_cost"] += driver_cost
        driver["security_checks"] += security_checks
        driver["security_cost"] += security_cost
        driver["total_cost"] += total_cost
        driver["invoices"].append(item)

    result = []
    for driver in sorted(drivers.values(), key=lambda item: item["name"].casefold()):
        for field in ("trips", "driver_cost", "security_checks", "security_cost", "total_cost"):
            driver[field] = round(float(driver[field]), 2)
        result.append(driver)
    return {
        "drivers": result,
        "invoice_count": sum(driver["invoice_count"] for driver in result),
        "trips": round(sum(driver["trips"] for driver in result), 2),
        "total_cost": round(sum(driver["total_cost"] for driver in result), 2),
    }


def get_external_driver_accounts(db_path):
    report = get_external_driver_report(db_path)
    payments = list_records(db_path, "driver_payments")
    paid_by_driver = {}
    for payment in payments:
        name = payment.get("external_driver", "")
        paid_by_driver[name] = paid_by_driver.get(name, 0) + float(payment.get("amount", 0) or 0)
    accounts = []
    for driver in report["drivers"]:
        invoice_paid = sum(
            float(invoice.get("external_driver_paid", 0) or 0)
            for invoice in driver["invoices"]
        )
        paid = round(invoice_paid + paid_by_driver.get(driver["name"], 0), 2)
        accounts.append({
            **driver,
            "paid": paid,
            "balance": round(driver["total_cost"] - paid, 2),
        })
    known_names = {account["name"] for account in accounts}
    for driver in list_records(db_path, "external_drivers"):
        if driver["name"] in known_names:
            continue
        accounts.append({
            "name": driver["name"],
            "invoice_count": 0,
            "trips": 0,
            "driver_cost": 0,
            "security_checks": 0,
            "security_cost": 0,
            "total_cost": 0,
            "invoices": [],
            "paid": 0,
            "balance": 0,
        })
    accounts.sort(key=lambda account: account["name"].casefold())
    return accounts


def get_external_driver_account(db_path, driver_name):
    driver_name = str(driver_name or "").strip()
    if not driver_name or len(driver_name) > 200:
        raise ValueError("اسم السائق الخارجي غير صالح.")
    account = next(
        (driver for driver in get_external_driver_accounts(db_path) if driver["name"] == driver_name),
        None,
    )
    if account is None:
        raise ValueError("لم يتم العثور على السائق الخارجي.")

    entries = []
    for invoice in account["invoices"]:
        entries.append({
            "id": invoice["id"],
            "date": invoice["date"],
            "type": "استحقاق",
            "reference": invoice.get("invoice_no", ""),
            "description": f"أجرة النقل والفحوص الأمنية · {invoice.get('customer', '')}",
            "debit": invoice["total_cost"],
            "credit": 0,
            "sort_order": 0,
        })
        invoice_payment = float(invoice.get("external_driver_paid", 0) or 0)
        if invoice_payment:
            entries.append({
                "id": invoice["id"],
                "date": invoice["date"],
                "type": "دفعة",
                "reference": invoice.get("invoice_no", ""),
                "description": "دفعة مدفوعة عند إنشاء الفاتورة",
                "debit": 0,
                "credit": invoice_payment,
                "sort_order": 1,
                "source": "invoice",
                "record_id": invoice["id"],
            })
    for payment in list_records(db_path, "driver_payments"):
        if payment.get("external_driver") == driver_name:
            entries.append({
                "id": payment["id"],
                "date": payment.get("date", ""),
                "type": "دفعة",
                "reference": payment.get("method", ""),
                "description": payment.get("note", "") or "دفعة للسائق الخارجي",
                "debit": 0,
                "credit": float(payment.get("amount", 0) or 0),
                "sort_order": 2,
                "source": "driver_payment",
                "record_id": payment["id"],
            })
    entries.sort(key=lambda entry: (entry["date"], entry["sort_order"], entry["id"]))
    running_balance = Decimal("0")
    for entry in entries:
        running_balance += Decimal(str(entry["debit"])) - Decimal(str(entry["credit"]))
        entry["balance"] = round(float(running_balance), 2)
        entry.pop("sort_order")
    return {**account, "entries": entries}


class Handler(BaseHTTPRequestHandler):
    server_version = "Wasel/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, filename, content_type):
        path = ROOT / filename
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self.send_file("index.html", "text/html; charset=utf-8")
        if parsed.path == "/styles.css":
            return self.send_file("styles.css", "text/css; charset=utf-8")
        if parsed.path == "/app.js":
            return self.send_file("app.js", "text/javascript; charset=utf-8")
        if parsed.path == "/api/records":
            query = parse_qs(parsed.query)
            try:
                section = query.get("section", [""])[0]
                if query.get("id"):
                    record = get_record(DB_PATH, section, int(query["id"][0]))
                    if record is None:
                        return self.send_json(404, {"error": "لم يتم العثور على السجل."})
                    return self.send_json(200, {"record": record})
                records = list_records(
                    DB_PATH,
                    section,
                    query.get("from", [""])[0],
                    query.get("to", [""])[0],
                )
                return self.send_json(200, {"records": records})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        if parsed.path == "/api/summary":
            query = parse_qs(parsed.query)
            return self.send_json(
                200,
                get_summary(
                    DB_PATH,
                    query.get("from", [""])[0],
                    query.get("to", [""])[0],
                ),
            )
        if parsed.path == "/api/customer-report":
            query = parse_qs(parsed.query)
            try:
                report = get_customer_report(
                    DB_PATH,
                    query.get("customer", [""])[0],
                )
                return self.send_json(200, {"report": report})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        if parsed.path == "/api/employee-report":
            query = parse_qs(parsed.query)
            try:
                report = get_employee_report(
                    DB_PATH,
                    query.get("employee", [""])[0],
                    query.get("month", [""])[0],
                )
                return self.send_json(200, {"report": report})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        if parsed.path == "/api/truck-usage-report":
            query = parse_qs(parsed.query)
            try:
                report = get_truck_usage_report(
                    DB_PATH,
                    query.get("from", [""])[0],
                    query.get("to", [""])[0],
                )
                return self.send_json(200, {"report": report})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        if parsed.path == "/api/external-driver-report":
            query = parse_qs(parsed.query)
            try:
                report = get_external_driver_report(
                    DB_PATH,
                    query.get("from", [""])[0],
                    query.get("to", [""])[0],
                )
                return self.send_json(200, {"report": report})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        if parsed.path == "/api/external-driver-accounts":
            return self.send_json(200, {"accounts": get_external_driver_accounts(DB_PATH)})
        if parsed.path == "/api/external-driver-account":
            query = parse_qs(parsed.query)
            try:
                account = get_external_driver_account(
                    DB_PATH,
                    query.get("driver", [""])[0],
                )
                return self.send_json(200, {"account": account})
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
        return self.send_json(404, {"error": "المسار غير موجود."})

    def do_POST(self):
        if urlparse(self.path).path != "/api/records":
            return self.send_json(404, {"error": "المسار غير موجود."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                raise ValueError("حجم الطلب غير صالح.")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("صيغة الطلب غير صالحة.")
            record = create_record(DB_PATH, body.get("section", ""), body.get("data", {}))
            return self.send_json(201, {"record": record})
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return self.send_json(400, {"error": str(error) or "البيانات المرسلة غير صالحة."})
        except sqlite3.Error:
            return self.send_json(500, {"error": "تعذّر حفظ السجل في قاعدة البيانات."})

    def do_PUT(self):
        if urlparse(self.path).path != "/api/records":
            return self.send_json(404, {"error": "المسار غير موجود."})
        query = parse_qs(urlparse(self.path).query)
        try:
            section = query.get("section", [""])[0]
            record_id = int(query.get("id", [""])[0])
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000 or record_id <= 0:
                raise ValueError("بيانات الطلب غير صالحة.")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("صيغة الطلب غير صالحة.")
            record = update_record(DB_PATH, section, record_id, body.get("data", {}))
            if record is None:
                return self.send_json(404, {"error": "لم يتم العثور على السجل."})
            return self.send_json(200, {"record": record})
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return self.send_json(400, {"error": str(error) or "البيانات المرسلة غير صالحة."})
        except sqlite3.Error:
            return self.send_json(500, {"error": "تعذّر تحديث السجل في قاعدة البيانات."})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/records":
            return self.send_json(404, {"error": "المسار غير موجود."})
        query = parse_qs(parsed.query)
        try:
            section = query.get("section", [""])[0]
            record_id = int(query.get("id", [""])[0])
            if not delete_record(DB_PATH, section, record_id):
                return self.send_json(404, {"error": "لم يتم العثور على السجل."})
            return self.send_json(200, {"deleted": True})
        except (ValueError, sqlite3.Error) as error:
            status = 400 if isinstance(error, ValueError) else 500
            message = str(error) if isinstance(error, ValueError) else "تعذّر حذف السجل."
            return self.send_json(status, {"error": message})

    def log_message(self, format_string, *args):
        print("%s - %s" % (self.address_string(), format_string % args))


def run():
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"واصل لإدارة النقل يعمل على http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nتم إيقاف الخادم.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
