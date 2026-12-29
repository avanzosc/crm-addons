# Copyright 2026 Oihane Crucelaegui - AvanzOSC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from unittest.mock import patch

from odoo.tests import Form, TransactionCase, new_test_user, tagged

from ..hooks import _post_install_put_department_in_claims


@tagged("post_install", "-at_install")
class TestCrmClaimDepartment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.claim_model = cls.env["crm.claim"]
        cls.sales, cls.quality = cls.env["hr.department"].create(
            [{"name": "Test Sales"}, {"name": "Test Quality"}]
        )
        groups = "base.group_user,sales_team.group_sale_manager"
        cls.sales_user = new_test_user(cls.env, login="claim_sales", groups=groups)
        cls.quality_user = new_test_user(cls.env, login="claim_quality", groups=groups)
        cls.no_employee_user = new_test_user(cls.env, login="claim_none", groups=groups)
        cls.env["hr.employee"].create(
            [
                {
                    "name": user.name,
                    "user_id": user.id,
                    "department_id": department.id,
                    "company_id": cls.env.company.id,
                }
                for user, department in (
                    (cls.sales_user, cls.sales),
                    (cls.quality_user, cls.quality),
                )
            ]
        )

    def _create_claim_without_department(self, user):
        return self.claim_model.create(
            {"name": "Test Claim", "user_id": user.id, "department_id": False}
        )

    def test_default_department(self):
        claim = self.claim_model.with_user(self.sales_user).create({"name": "Test"})
        self.assertEqual(claim.user_id, self.sales_user)
        self.assertEqual(claim.department_id, self.sales)

    def test_default_department_user_without_employee(self):
        claim = self.claim_model.with_user(self.no_employee_user).create(
            {"name": "Test"}
        )
        self.assertFalse(claim.department_id)

    def test_onchange_user(self):
        claim_form = Form(self.claim_model.with_user(self.sales_user))
        self.assertEqual(claim_form.department_id, self.sales)
        claim_form.user_id = self.quality_user
        self.assertEqual(claim_form.department_id, self.quality)

    def test_hook_fills_department(self):
        claim = self._create_claim_without_department(self.quality_user)
        no_employee_claim = self._create_claim_without_department(self.no_employee_user)
        filled_claim = self.claim_model.create(
            {
                "name": "Test Claim",
                "user_id": self.quality_user.id,
                "department_id": self.sales.id,
            }
        )
        _post_install_put_department_in_claims(self.env)
        self.assertEqual(claim.department_id, self.quality)
        self.assertFalse(no_employee_claim.department_id)
        self.assertEqual(filled_claim.department_id, self.sales)

    def test_hook_logs_error(self):
        claim = self._create_claim_without_department(self.quality_user)
        with (
            patch.object(
                self.env.registry["res.users"],
                "_search_user_department",
                side_effect=ValueError("Test error"),
            ),
            self.assertLogs(
                "odoo.addons.crm_claim_department.hooks", level="ERROR"
            ) as logs,
        ):
            _post_install_put_department_in_claims(self.env)
        self.assertTrue(any(claim.name in line for line in logs.output))
        self.assertFalse(claim.department_id)
