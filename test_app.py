import tempfile
import unittest
from pathlib import Path

import app


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.sqlite3"
        app.init_db(self.db_path, demo=False)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_employee_profile_transactions_and_invoice_trips_are_reported_by_month(self):
        employee = app.create_record(
            self.db_path,
            "employees",
            {
                "name": "سائق الشركة",
                "phone": "0599123456",
                "position": "سائق شركة",
                "monthly_salary": 3000,
                "notes": "دوام منتظم",
            },
        )
        app.create_record(
            self.db_path,
            "employee_transactions",
            {
                "date": "2026-12-10",
                "employee": "سائق الشركة",
                "type": "راتب",
                "amount": 3000,
                "month": "2026-12",
                "method": "نقداً",
            },
        )
        app.create_record(
            self.db_path,
            "employee_transactions",
            {
                "date": "2026-12-12",
                "employee": "سائق الشركة",
                "type": "سلفة",
                "amount": 400,
                "month": "2026-12",
                "method": "نقداً",
            },
        )
        app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "EMP-100",
                "date": "2026-12-14",
                "customer": "زبون الموظف",
                "internal_employee": "سائق الشركة",
                "qty": 3,
                "unit_price": 500,
            },
        )

        report = app.get_employee_report(
            self.db_path,
            "سائق الشركة",
            "2026-12",
        )
        self.assertEqual(employee["name"], "سائق الشركة")
        self.assertEqual(report["trips"], 3)
        self.assertEqual(report["invoice_count"], 1)
        self.assertEqual(report["salaries"], 3000)
        self.assertEqual(report["advances"], 400)
        self.assertEqual(report["net_paid"], 2600)

    def test_employee_salaries_affect_operating_expenses_but_advances_do_not(self):
        app.create_record(
            self.db_path,
            "employees",
            {"name": "موظف المصاريف"},
        )
        app.create_record(
            self.db_path,
            "employee_transactions",
            {
                "date": "2026-12-16",
                "employee": "موظف المصاريف",
                "type": "راتب",
                "amount": 3000,
                "month": "2026-12",
                "method": "نقداً",
            },
        )
        app.create_record(
            self.db_path,
            "employee_transactions",
            {
                "date": "2026-12-16",
                "employee": "موظف المصاريف",
                "type": "سلفة",
                "amount": 500,
                "month": "2026-12",
                "method": "نقداً",
            },
        )
        summary = app.get_summary(
            self.db_path,
            "2026-12-01",
            "2026-12-31",
        )
        self.assertEqual(summary["employee_costs"], 3000)

    def test_employee_transaction_defaults_month_from_date(self):
        app.create_record(
            self.db_path,
            "employees",
            {"name": "موظف الشهر"},
        )
        transaction = app.create_record(
            self.db_path,
            "employee_transactions",
            {
                "date": "2026-12-16",
                "employee": "موظف الشهر",
                "type": "راتب",
                "amount": 2500,
                "month": "",
                "method": "نقداً",
            },
        )
        self.assertEqual(transaction["month"], "2026-12")

    def test_regions_can_be_created_edited_and_deleted(self):
        region = app.create_record(self.db_path, "regions", {"name": "نابلس"})
        updated = app.update_record(
            self.db_path,
            "regions",
            region["id"],
            {"name": "جنين"},
        )

        self.assertEqual(updated["name"], "جنين")
        self.assertEqual([item["name"] for item in app.list_records(self.db_path, "regions")], ["جنين"])
        self.assertTrue(app.delete_record(self.db_path, "regions", region["id"]))
        self.assertEqual(app.list_records(self.db_path, "regions"), [])

    def test_registered_external_driver_appears_in_accounts_and_rename_updates_ledger(self):
        driver = app.create_record(
            self.db_path,
            "external_drivers",
            {"name": "سائق مسجل", "phone": "0599000000"},
        )
        self.assertEqual(app.get_external_driver_accounts(self.db_path)[0]["name"], "سائق مسجل")

        app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "DRIVER-RENAME-1",
                "customer": "زبون السائق",
                "qty": 1,
                "unit_price": 100,
                "external_driver_enabled": "yes",
                "external_driver": "سائق مسجل",
                "external_driver_rate": 40,
            },
        )
        app.create_record(
            self.db_path,
            "driver_payments",
            {"external_driver": "سائق مسجل", "amount": 10},
        )

        app.update_record(
            self.db_path,
            "external_drivers",
            driver["id"],
            {"name": "السائق المعدل", "phone": "0566000000"},
        )

        invoice = app.list_records(self.db_path, "invoices")[0]
        payment = app.list_records(self.db_path, "driver_payments")[0]
        self.assertEqual(invoice["external_driver"], "السائق المعدل")
        self.assertEqual(payment["external_driver"], "السائق المعدل")
        account = app.get_external_driver_account(self.db_path, "السائق المعدل")
        self.assertEqual(account["total_cost"], 40)
        self.assertEqual(account["paid"], 10)

    def test_registered_driver_and_region_names_must_be_unique(self):
        app.create_record(self.db_path, "regions", {"name": "رام الله"})
        app.create_record(self.db_path, "external_drivers", {"name": "سائق"})

        with self.assertRaisesRegex(ValueError, "اسم المنطقة"):
            app.create_record(self.db_path, "regions", {"name": "رام الله"})
        with self.assertRaisesRegex(ValueError, "اسم السائق"):
            app.create_record(self.db_path, "external_drivers", {"name": "سائق"})

    def test_invoice_total_and_outstanding_are_calculated(self):
        record = app.create_record(
            self.db_path,
            "invoices",
            {"customer": "زبون تجريبي", "qty": 3, "unit_price": 125, "discount": 25, "paid": 100},
        )
        self.assertEqual(record["amount"], 350)
        summary = app.get_summary(self.db_path)
        self.assertEqual(summary["sections"]["invoices"]["total"], 350)
        self.assertEqual(summary["outstanding"], 250)

    def test_invoice_rejects_discount_or_payment_over_total(self):
        with self.assertRaisesRegex(ValueError, "الخصم"):
            app.create_record(
                self.db_path,
                "invoices",
                {"customer": "زبون", "qty": 1, "unit_price": 100, "discount": 101},
            )
        with self.assertRaisesRegex(ValueError, "المدفوع"):
            app.create_record(
                self.db_path,
                "invoices",
                {"customer": "زبون", "qty": 1, "unit_price": 100, "paid": 101},
            )

    def test_invoice_check_requires_a_paid_amount_and_check_number(self):
        with self.assertRaisesRegex(ValueError, "مبلغ الشيك"):
            app.create_record(
                self.db_path,
                "invoices",
                {"customer": "زبون", "qty": 1, "unit_price": 100, "payment_method": "شيك"},
            )
        with self.assertRaisesRegex(ValueError, "رقم الشيك"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "paid": 50,
                    "payment_method": "شيك",
                },
            )

    def test_summary_totals_received_cheques_from_invoices_and_payments(self):
        app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "SUMMARY-CHECK-1",
                "date": "2026-12-10",
                "customer": "زبون ملخص الشيكات",
                "qty": 1,
                "unit_price": 200,
                "paid": 100,
                "payment_method": "شيك",
                "check_no": "SUMMARY-INV-CHECK",
            },
        )
        app.create_record(
            self.db_path,
            "payments",
            {
                "date": "2026-12-11",
                "customer": "زبون ملخص الشيكات",
                "invoice_no": "SUMMARY-CHECK-1",
                "amount": 50,
                "method": "شيك",
                "check_no": "SUMMARY-PAY-CHECK",
            },
        )
        app.create_record(
            self.db_path,
            "checks",
            {
                "date": "2026-12-11",
                "customer": "زبون ملخص الشيكات",
                "check_no": "SUMMARY-CANCELLED",
                "amount": 400,
                "status": "ملغي",
            },
        )

        self.assertEqual(app.get_summary(self.db_path)["check_receipts"], 150)
        self.assertEqual(
            app.get_summary(self.db_path, "2026-12-11", "2026-12-11")["check_receipts"],
            50,
        )

    def test_invoice_check_is_added_to_checks_and_stays_linked(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "CHECK-100",
                "date": "2026-12-10",
                "customer": "زبون شيك",
                "qty": 1,
                "unit_price": 500,
                "paid": 125,
                "payment_method": "شيك",
                "check_no": "CHK-100",
                "check_due_date": "2027-01-10",
                "check_status": "معلق",
                "check_note": "دفعة الفاتورة",
            },
        )
        checks = app.list_records(self.db_path, "checks")
        self.assertEqual(len(checks), 1)
        check = checks[0]
        self.assertEqual(
            (check["customer"], check["invoice_no"], check["check_no"], check["amount"]),
            ("زبون شيك", "CHECK-100", "CHK-100", 125),
        )
        self.assertEqual(check["invoice_id"], invoice["id"])
        self.assertEqual(check["due_date"], "2027-01-10")
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 375)

        updated_check = app.update_record(
            self.db_path,
            "checks",
            check["id"],
            {
                "date": "2026-12-11",
                "customer": "زبون شيك",
                "check_no": "CHK-101",
                "due_date": "2027-02-10",
                "amount": 200,
                "status": "مصروف",
                "note": "تعديل بيانات الشيك",
            },
        )
        updated_invoice = app.get_record(self.db_path, "invoices", invoice["id"])
        self.assertEqual(updated_check["invoice_no"], "CHECK-100")
        self.assertEqual(updated_check["invoice_id"], invoice["id"])
        self.assertEqual((updated_invoice["paid"], updated_invoice["check_no"]), (200, "CHK-101"))
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 300)

        with self.assertRaisesRegex(ValueError, "تغيير طريقة الدفع"):
            app.update_record(
                self.db_path,
                "invoices",
                invoice["id"],
                {
                    "invoice_no": "CHECK-100",
                    "date": "2026-12-10",
                    "customer": "زبون شيك",
                    "qty": 1,
                    "unit_price": 500,
                    "paid": 200,
                    "payment_method": "نقداً",
                },
            )
        with self.assertRaisesRegex(ValueError, "الشيك المرتبط"):
            app.delete_record(self.db_path, "invoices", invoice["id"])

        self.assertTrue(app.delete_record(self.db_path, "checks", check["id"]))
        cleared_invoice = app.get_record(self.db_path, "invoices", invoice["id"])
        self.assertEqual((cleared_invoice["paid"], cleared_invoice["payment_method"]), (0, "نقداً"))
        self.assertEqual(app.list_records(self.db_path, "checks"), [])
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 500)

    def test_invoice_check_amount_cannot_exceed_invoice_balance(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "CHECK-LIMIT",
                "customer": "زبون",
                "qty": 1,
                "unit_price": 100,
                "paid": 50,
                "payment_method": "شيك",
                "check_no": "CHK-LIMIT",
            },
        )
        check = app.list_records(self.db_path, "checks")[0]
        with self.assertRaisesRegex(ValueError, "تتجاوز المتبقي"):
            app.update_record(
                self.db_path,
                "checks",
                check["id"],
                {
                    "customer": "زبون",
                    "check_no": "CHK-LIMIT",
                    "amount": 101,
                },
            )
        self.assertEqual(app.get_record(self.db_path, "invoices", invoice["id"])["paid"], 50)

    def test_container_is_saved_and_optional_fees_are_not_included_in_invoice_total(self):
        record = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "CN-20",
                "customer": "زبون تجريبي",
                "qty": 2,
                "unit_price": 100,
                "discount": 20,
                "container_enabled": "yes",
                "container": "MSCU1234567, TGHU7654321",
                "container_size": "40 قدم",
            },
        )
        self.assertEqual(record["amount"], 180)
        self.assertEqual(record["container_size"], "40 قدم")
        self.assertEqual(record["container"], "MSCU1234567, TGHU7654321")

    def test_20x20_container_size_is_supported(self):
        record = app.create_record(
            self.db_path,
            "invoices",
            {
                "customer": "زبون حجمي",
                "qty": 1,
                "unit_price": 100,
                "container_enabled": "yes",
                "container_size": "20X20",
            },
        )
        self.assertEqual(record["container_size"], "20X20")

    def test_invoice_supports_cash_and_check_payment(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "MIXED-PAYMENT-1",
                "customer": "زبون الدفع المختلط",
                "qty": 1,
                "unit_price": 1000,
                "payment_enabled": "yes",
                "payment_method": "نقداً وشيك",
                "cash_paid": 400,
                "check_paid": 600,
                "check_no": "MIXED-CHECK-1",
            },
        )
        self.assertEqual(invoice["paid"], 1000)
        self.assertEqual(invoice["cash_paid"], 400)
        self.assertEqual(invoice["check_paid"], 600)
        cheque = app.list_records(self.db_path, "checks")[0]
        self.assertEqual(cheque["amount"], 600)

    def test_external_driver_and_security_costs_are_per_trip_and_reported(self):
        record = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "EXT-1",
                "date": "2026-12-10",
                "customer": "زبون تجريبي",
                "origin": "نابلس",
                "destination": "رام الله",
                "qty": 3,
                "unit_price": 100,
                "external_driver_enabled": "yes",
                "external_driver": "سائق مؤقت",
                "external_driver_rate": 80,
                "security_enabled": "yes",
                "security_checks_per_trip": 2,
                "security_rate": 15,
            },
        )
        self.assertEqual(record["amount"], 630)
        report = app.get_external_driver_report(
            self.db_path,
            "2026-12-01",
            "2026-12-31",
        )
        self.assertEqual(report["invoice_count"], 1)
        self.assertEqual(report["trips"], 3)
        self.assertEqual(report["total_cost"], 330)
        driver = report["drivers"][0]
        self.assertEqual(driver["name"], "سائق مؤقت")
        self.assertEqual(driver["driver_cost"], 240)
        self.assertEqual(driver["security_checks"], 6)
        self.assertEqual(driver["security_cost"], 90)
        self.assertEqual(driver["invoices"][0]["invoice_no"], "EXT-1")
        self.assertEqual(driver["invoices"][0]["origin"], "نابلس")
        self.assertEqual(driver["invoices"][0]["destination"], "رام الله")
        account = app.get_external_driver_account(self.db_path, "سائق مؤقت")
        self.assertEqual(account["invoices"][0]["origin"], "نابلس")
        self.assertEqual(account["invoices"][0]["destination"], "رام الله")
        self.assertEqual(app.get_summary(self.db_path, "2026-12-01", "2026-12-31")["external_driver_costs"], 330)

    def test_external_driver_and_security_fields_require_valid_values(self):
        with self.assertRaisesRegex(ValueError, "اسم السائق الخارجي"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "external_driver_enabled": "yes",
                    "external_driver_rate": 50,
                },
            )
        with self.assertRaisesRegex(ValueError, "عدد الفحوص الأمنية"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "security_enabled": "yes",
                    "security_checks_per_trip": 1.5,
                    "security_rate": 10,
                },
            )

    def test_external_driver_invoice_cost_is_expense_even_before_or_after_payment(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "EXT-EXPENSE-1",
                "date": "2026-12-10",
                "customer": "زبون",
                "qty": 2,
                "unit_price": 100,
                "external_driver_enabled": "yes",
                "external_driver": "سائق تكلفة",
                "external_driver_rate": 75,
                "external_driver_paid": 50,
            },
        )
        summary = app.get_summary(
            self.db_path,
            "2026-12-01",
            "2026-12-31",
        )
        self.assertEqual(invoice["amount"], 350)
        self.assertEqual(summary["external_driver_costs"], 150)
        app.delete_record(self.db_path, "invoices", invoice["id"])
        self.assertEqual(app.get_summary(self.db_path)["external_driver_costs"], 0)

    def test_external_driver_payments_reduce_account_balance_and_cannot_overpay(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "EXT-ACCOUNT-1",
                "date": "2026-12-10",
                "customer": "زبون تجريبي",
                "qty": 3,
                "unit_price": 100,
                "external_driver_enabled": "yes",
                "external_driver": "سائق حساب",
                "external_driver_rate": 80,
                "security_enabled": "yes",
                "security_checks_per_trip": 2,
                "security_rate": 15,
            },
        )
        payment = app.create_record(
            self.db_path,
            "driver_payments",
            {
                "date": "2026-12-12",
                "external_driver": "سائق حساب",
                "amount": 100,
                "method": "نقداً",
                "note": "دفعة جزئية",
            },
        )
        accounts = app.get_external_driver_accounts(self.db_path)
        self.assertEqual(accounts[0]["total_cost"], 330)
        self.assertEqual(accounts[0]["paid"], 100)
        self.assertEqual(accounts[0]["balance"], 230)
        account = app.get_external_driver_account(self.db_path, "سائق حساب")
        self.assertEqual([entry["type"] for entry in account["entries"]], ["استحقاق", "دفعة"])
        self.assertEqual(account["entries"][-1]["balance"], 230)
        self.assertEqual(app.get_summary(self.db_path)["external_driver_costs"], 330)
        with self.assertRaisesRegex(ValueError, "المتبقي للسائق"):
            app.create_record(
                self.db_path,
                "driver_payments",
                {
                    "external_driver": "سائق حساب",
                    "amount": 231,
                },
            )
        with self.assertRaisesRegex(ValueError, "أقل من الدفعات المسجلة"):
            app.update_record(
                self.db_path,
                "invoices",
                invoice["id"],
                {
                    "invoice_no": "EXT-ACCOUNT-1",
                    "date": "2026-12-10",
                    "customer": "زبون تجريبي",
                    "qty": 3,
                    "unit_price": 100,
                    "external_driver_enabled": "yes",
                    "external_driver": "سائق حساب",
                    "external_driver_rate": 10,
                },
            )
        with self.assertRaisesRegex(ValueError, "لا يمكن حذف الفاتورة"):
            app.delete_record(self.db_path, "invoices", invoice["id"])
        self.assertTrue(app.delete_record(self.db_path, "driver_payments", payment["id"]))
        self.assertEqual(app.get_external_driver_accounts(self.db_path)[0]["balance"], 330)

    def test_invoice_can_record_initial_driver_payment_and_reduce_account_balance(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "EXT-INITIAL-PAYMENT",
                "customer": "زبون تجريبي",
                "qty": 1,
                "unit_price": 100,
                "external_driver_enabled": "yes",
                "external_driver": "سائق دفعة أولى",
                "external_driver_rate": 100,
                "external_driver_paid": 30,
                "security_enabled": "yes",
                "security_checks_per_trip": 1,
                "security_rate": 20,
            },
        )
        self.assertEqual(invoice["amount"], 220)
        account = app.get_external_driver_account(self.db_path, "سائق دفعة أولى")
        self.assertEqual((account["total_cost"], account["paid"], account["balance"]), (120, 30, 90))
        self.assertEqual([entry["type"] for entry in account["entries"]], ["استحقاق", "دفعة"])
        self.assertEqual(account["entries"][-1]["balance"], 90)
        app.create_record(
            self.db_path,
            "driver_payments",
            {
                "external_driver": "سائق دفعة أولى",
                "amount": 25,
            },
        )
        account = app.get_external_driver_account(self.db_path, "سائق دفعة أولى")
        self.assertEqual((account["paid"], account["balance"]), (55, 65))
        self.assertEqual([entry["type"] for entry in account["entries"]], ["استحقاق", "دفعة", "دفعة"])
        self.assertEqual(account["entries"][-1]["balance"], 65)
        with self.assertRaisesRegex(ValueError, "أقل من الدفعات المسجلة"):
            app.update_record(
                self.db_path,
                "invoices",
                invoice["id"],
                {
                    "invoice_no": "EXT-INITIAL-PAYMENT",
                    "customer": "زبون تجريبي",
                    "qty": 1,
                    "unit_price": 100,
                    "external_driver_enabled": "yes",
                    "external_driver": "سائق دفعة أولى",
                    "external_driver_rate": 30,
                    "external_driver_paid": 30,
                    "security_enabled": "yes",
                    "security_checks_per_trip": 1,
                    "security_rate": 20,
                },
            )
        with self.assertRaisesRegex(ValueError, "دفعة السائق لا يمكن أن تتجاوز"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "external_driver_enabled": "yes",
                    "external_driver": "سائق آخر",
                    "external_driver_rate": 100,
                    "external_driver_paid": 101,
                },
            )
        with self.assertRaisesRegex(ValueError, "دفعة دون تحديد سائق"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "external_driver_paid": 10,
                },
            )

    def test_selected_container_requires_a_supported_size(self):
        with self.assertRaisesRegex(ValueError, "حجم الحاوية"):
            app.create_record(
                self.db_path,
                "invoices",
                {
                    "customer": "زبون",
                    "qty": 1,
                    "unit_price": 100,
                    "container_enabled": "yes",
                    "container_size": "غير معروف",
                },
            )

    def test_diesel_cost_is_derived_from_liters_and_price(self):
        record = app.create_record(
            self.db_path,
            "diesel",
            {"liters": 12.5, "unit_price": 6.4, "truck": "شاحنة 1"},
        )
        self.assertEqual(record["amount"], 80)
        self.assertEqual(app.get_summary(self.db_path)["sections"]["diesel"]["total"], 80)

    def test_truck_usage_report_summarizes_diesel_and_repairs_for_selected_period(self):
        app.create_record(self.db_path, "trucks", {"name": "شاحنة أ"})
        app.create_record(self.db_path, "trucks", {"name": "شاحنة ب"})
        app.create_record(
            self.db_path,
            "diesel",
            {
                "date": "2026-03-05",
                "truck": "شاحنة أ",
                "liters": 12.5,
                "unit_price": 6.4,
                "station": "محطة النور",
            },
        )
        app.create_record(
            self.db_path,
            "diesel",
            {
                "date": "2026-03-10",
                "truck": "شاحنة أ",
                "liters": 5,
                "unit_price": 6,
                "station": "محطة الوادي",
            },
        )
        app.create_record(
            self.db_path,
            "diesel",
            {
                "date": "2026-04-05",
                "truck": "شاحنة أ",
                "liters": 10,
                "unit_price": 5,
                "station": "محطة خارج الفترة",
            },
        )
        app.create_record(
            self.db_path,
            "repairs",
            {
                "date": "2026-03-06",
                "truck": "شاحنة أ",
                "category": "صيانة دورية",
                "amount": 35,
            },
        )

        report = app.get_truck_usage_report(self.db_path, "2026-03-01", "2026-03-31")
        truck_a, truck_b = report["trucks"]
        self.assertEqual(
            (
                truck_a["name"],
                truck_a["fuel_dates"],
                truck_a["fuel_stations"],
                truck_a["diesel_liters"],
                truck_a["diesel_cost"],
                truck_a["refuel_count"],
                truck_a["maintenance_cost"],
                truck_a["repair_count"],
                truck_a["total_cost"],
            ),
            (
                "شاحنة أ",
                ["2026-03-05", "2026-03-10"],
                ["محطة النور", "محطة الوادي"],
                17.5,
                110,
                2,
                35,
                1,
                145,
            ),
        )
        self.assertEqual(
            (
                truck_b["fuel_dates"],
                truck_b["fuel_stations"],
                truck_b["diesel_liters"],
                truck_b["diesel_cost"],
                truck_b["maintenance_cost"],
            ),
            ([], [], 0, 0, 0),
        )
        self.assertEqual(
            (report["diesel_liters"], report["diesel_cost"], report["maintenance_cost"], report["total_cost"]),
            (17.5, 110, 35, 145),
        )

    def test_section_and_dates_filter_records(self):
        app.create_record(
            self.db_path,
            "expenses",
            {"date": "2026-03-05", "category": "طريق", "amount": 55},
        )
        app.create_record(
            self.db_path,
            "expenses",
            {"date": "2026-03-15", "category": "وقوف", "amount": 20},
        )
        found = app.list_records(self.db_path, "expenses", "2026-03-10", "2026-03-31")
        self.assertEqual([row["category"] for row in found], ["وقوف"])
        self.assertEqual(app.list_records(self.db_path, "trucks"), [])

    def test_invoice_payments_update_balance_and_cannot_overpay(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "T-100",
                "customer": "زبون تجريبي",
                "qty": 1,
                "unit_price": 1000,
                "paid": 100,
            },
        )
        payment = app.create_record(
            self.db_path,
            "payments",
            {
                "invoice_no": "T-100",
                "customer": "زبون تجريبي",
                "amount": 200,
            },
        )
        self.assertEqual(app.list_records(self.db_path, "invoices")[0]["paid"], 300)
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 700)
        with self.assertRaisesRegex(ValueError, "المتبقي"):
            app.create_record(
                self.db_path,
                "payments",
                {
                    "invoice_no": "T-100",
                    "customer": "زبون تجريبي",
                    "amount": 701,
                },
            )
        with self.assertRaisesRegex(ValueError, "الدفعات المرتبطة"):
            app.delete_record(self.db_path, "invoices", invoice["id"])
        self.assertTrue(app.delete_record(self.db_path, "payments", payment["id"]))
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 900)

    def test_payment_by_check_creates_linked_check_and_keeps_amounts_synchronized(self):
        invoice = app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "PAY-CHECK-1",
                "customer": "زبون دفعة شيك",
                "qty": 1,
                "unit_price": 500,
                "paid": 100,
            },
        )
        payment = app.create_record(
            self.db_path,
            "payments",
            {
                "date": "2026-12-10",
                "customer": "زبون دفعة شيك",
                "invoice_no": "PAY-CHECK-1",
                "amount": 150,
                "method": "شيك",
                "check_no": "PAY-CHK-1",
                "check_due_date": "2027-01-10",
                "check_status": "معلق",
                "check_note": "دفعة شيك",
            },
        )
        checks = app.list_records(self.db_path, "checks")
        self.assertEqual(len(checks), 1)
        check = checks[0]
        self.assertEqual(
            (check["payment_id"], check["invoice_no"], check["check_no"], check["amount"]),
            (payment["id"], "PAY-CHECK-1", "PAY-CHK-1", 150),
        )
        self.assertEqual(check["due_date"], "2027-01-10")
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 250)

        updated_payment = app.update_record(
            self.db_path,
            "payments",
            payment["id"],
            {
                "date": "2026-12-11",
                "customer": "زبون دفعة شيك",
                "invoice_no": "PAY-CHECK-1",
                "amount": 200,
                "method": "شيك",
                "check_no": "PAY-CHK-2",
                "check_due_date": "2027-02-10",
                "check_status": "مصروف",
                "check_note": "تم تحديث بيانات الشيك",
            },
        )
        synced_check = app.list_records(self.db_path, "checks")[0]
        self.assertEqual(updated_payment["amount"], 200)
        self.assertEqual(synced_check["id"], check["id"])
        self.assertEqual((synced_check["check_no"], synced_check["amount"]), ("PAY-CHK-2", 200))
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 200)

        app.update_record(
            self.db_path,
            "checks",
            check["id"],
            {
                "date": "2026-12-12",
                "customer": "زبون دفعة شيك",
                "check_no": "PAY-CHK-3",
                "due_date": "2027-03-10",
                "amount": 250,
                "status": "معلق",
                "note": "تعديل من قائمة الشيكات",
            },
        )
        self.assertEqual(app.get_record(self.db_path, "payments", payment["id"])["amount"], 250)
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 150)
        with self.assertRaisesRegex(ValueError, "أكبر من المتبقي"):
            app.update_record(
                self.db_path,
                "checks",
                check["id"],
                {
                    "customer": "زبون دفعة شيك",
                    "check_no": "PAY-CHK-3",
                    "amount": 401,
                },
            )

        self.assertTrue(app.delete_record(self.db_path, "checks", check["id"]))
        self.assertIsNone(app.get_record(self.db_path, "payments", payment["id"]))
        self.assertEqual(app.list_records(self.db_path, "checks"), [])
        self.assertEqual(app.get_summary(self.db_path)["outstanding"], 400)

    def test_changing_payment_from_check_to_cash_removes_check_entry(self):
        payment = app.create_record(
            self.db_path,
            "payments",
            {
                "customer": "زبون",
                "amount": 25,
                "method": "شيك",
                "check_no": "PAY-CHK-CASH",
            },
        )
        self.assertEqual(len(app.list_records(self.db_path, "checks")), 1)
        app.update_record(
            self.db_path,
            "payments",
            payment["id"],
            {
                "customer": "زبون",
                "amount": 25,
                "method": "نقداً",
            },
        )
        self.assertEqual(app.list_records(self.db_path, "checks"), [])
        self.assertEqual(app.get_record(self.db_path, "payments", payment["id"])["method"], "نقداً")

    def test_updates_persist_and_keep_original_record_id(self):
        record = app.create_record(
            self.db_path,
            "expenses",
            {"category": "وقود", "amount": 40},
        )
        updated = app.update_record(
            self.db_path,
            "expenses",
            record["id"],
            {"category": "مواقف", "amount": 60},
        )
        self.assertEqual(updated["id"], record["id"])
        self.assertEqual(app.list_records(self.db_path, "expenses")[0]["category"], "مواقف")
        self.assertEqual(app.get_summary(self.db_path)["sections"]["expenses"]["total"], 60)

    def test_customer_report_includes_invoice_linked_and_unlinked_payments(self):
        app.create_record(
            self.db_path,
            "customers",
            {"name": "زبون التقرير", "phone": "0599000000"},
        )
        app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "R-100",
                "customer": "زبون التقرير",
                "qty": 1,
                "unit_price": 1000,
                "paid": 100,
            },
        )
        app.create_record(
            self.db_path,
            "payments",
            {"customer": "زبون التقرير", "invoice_no": "R-100", "amount": 200},
        )
        app.create_record(
            self.db_path,
            "payments",
            {"customer": "زبون التقرير", "amount": 50},
        )
        report = app.get_customer_report(self.db_path, "زبون التقرير")
        self.assertEqual(report["invoice_total"], 1000)
        self.assertEqual(report["paid_total"], 350)
        self.assertEqual(report["outstanding"], 650)
        self.assertEqual(report["unapplied_payments"], 50)
        self.assertEqual(report["invoices"][0]["paid"], 300)

    def test_customer_report_invoice_preserves_trip_container_security_and_note_details(self):
        app.create_record(
            self.db_path,
            "customers",
            {"name": "زبون تفاصيل الفاتورة"},
        )
        app.create_record(
            self.db_path,
            "invoices",
            {
                "invoice_no": "DETAIL-100",
                "customer": "زبون تفاصيل الفاتورة",
                "qty": 3,
                "unit_price": 500,
                "container_enabled": "yes",
                "container": "MSCU1234567",
                "container_size": "40 قدم",
                "security_enabled": "yes",
                "security_checks_per_trip": 2,
                "security_rate": 10,
                "note": "ملاحظة اختبار",
            },
        )

        report = app.get_customer_report(self.db_path, "زبون تفاصيل الفاتورة")
        invoice = report["invoices"][0]
        self.assertEqual(invoice["qty"], 3)
        self.assertEqual(invoice["container_size"], "40 قدم")
        self.assertEqual(invoice["container"], "MSCU1234567")
        self.assertEqual(invoice["security_enabled"], "yes")
        self.assertEqual(invoice["security_checks_per_trip"], 2)
        self.assertEqual(invoice["qty"] * invoice["security_checks_per_trip"], 6)
        self.assertEqual(invoice["note"], "ملاحظة اختبار")


if __name__ == "__main__":
    unittest.main()
