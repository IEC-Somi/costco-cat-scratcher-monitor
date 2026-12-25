import unittest

from scripts.monitor import evaluate_product, should_send_notification


class EvaluateProductTests(unittest.TestCase):
    def test_reports_available_only_for_known_in_stock_status(self):
        self.assertEqual(
            evaluate_product(
                {"stock": {"stockLevelStatus": "inStock"}, "purchasable": True}
            ),
            ("available", "Costco reports the product is in stock"),
        )

    def test_reports_low_stock_as_available(self):
        status, _ = evaluate_product(
            {"stock": {"stockLevelStatus": "lowStock"}, "purchasable": True}
        )
        self.assertEqual(status, "available")

    def test_reports_out_of_stock_as_unavailable(self):
        status, _ = evaluate_product(
            {"stock": {"stockLevelStatus": "outOfStock"}, "purchasable": False}
        )
        self.assertEqual(status, "unavailable")

    def test_missing_or_unrecognized_stock_is_unknown(self):
        self.assertEqual(evaluate_product({})[0], "unknown")
        self.assertEqual(
            evaluate_product({"stock": {"stockLevelStatus": "backorder"}})[0],
            "unknown",
        )

    def test_in_stock_but_not_purchasable_is_not_available(self):
        self.assertEqual(
            evaluate_product(
                {"stock": {"stockLevelStatus": "inStock"}, "purchasable": False}
            )[0],
            "unavailable",
        )

    def test_notification_is_sent_once_for_repeated_available_checks(self):
        state = {"notified_available": False}
        self.assertTrue(should_send_notification("available", state))
        state["notified_available"] = True
        self.assertFalse(should_send_notification("available", state))

    def test_unknown_check_does_not_rearm_an_existing_alert(self):
        state = {"notified_available": True}
        self.assertFalse(should_send_notification("unknown", state))
        self.assertTrue(state["notified_available"])

    def test_unavailable_check_rearms_for_a_future_available_transition(self):
        state = {"notified_available": True}
        self.assertFalse(should_send_notification("unavailable", state))
        self.assertFalse(state["notified_available"])
        self.assertTrue(should_send_notification("available", state))


if __name__ == "__main__":
    unittest.main()
