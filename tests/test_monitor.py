import unittest

from scripts.monitor import evaluate_product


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


if __name__ == "__main__":
    unittest.main()
