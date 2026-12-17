import unittest

from solution.engine import KnowledgeBase, load_index, predict_one


class GeneralizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.knowledge = KnowledgeBase(load_index())

    def predict(self, subject: str, description: str, module: str = "other"):
        return predict_one(
            {
                "ticket_id": "UNSEEN-PHRASE",
                "subject": subject,
                "description": description,
                "module": module,
            },
            self.knowledge,
        )

    def test_staff_system_tour_is_not_erp_support(self):
        prediction = self.predict(
            "New staff ERP walkthrough",
            "Can you arrange a guided system tour for our new accounting staff next week?",
            "finance",
        )

        self.assertFalse(prediction["solvable_by_ai"]["value"])

    def test_unseen_rewards_program_request_is_not_erp_support(self):
        prediction = self.predict(
            "Rewards program request",
            "Could you add an automatic rewards program for repeat customers?",
            "sales",
        )

        self.assertFalse(prediction["solvable_by_ai"]["value"])

    def test_single_submission_creating_extra_order_needs_technical_review(self):
        prediction = self.predict(
            "Duplicate orders after save",
            "Submitting once produces an additional sales order every time.",
            "sales",
        )

        self.assertTrue(prediction["requires_technical_team"])

    def test_unavailable_upload_file_makes_ticket_unclear(self):
        prediction = self.predict(
            "Import spreadsheet unavailable",
            "The spreadsheet needed for this upload is unavailable, so I cannot attach an example.",
            "inventory",
        )

        self.assertFalse(prediction["clarity"]["is_clear"])

    def test_existing_report_failure_is_not_mistaken_for_a_feature_request(self):
        prediction = self.predict(
            "Financial report is blank",
            "The existing monthly report has stopped showing its rows.",
            "finance",
        )

        self.assertTrue(prediction["solvable_by_ai"]["value"])

    def test_unmatched_system_code_does_not_reuse_an_unrelated_historical_fix(self):
        prediction = self.predict(
            "FIN-UNSEEN-947 reconciliation error",
            "Posted customer balances do not reconcile after the settlement batch.",
            "finance",
        )

        self.assertEqual(prediction["citations"], [])
        self.assertIn(
            "No sufficiently similar documented fix",
            prediction["solution"]["summary"],
        )


if __name__ == "__main__":
    unittest.main()
