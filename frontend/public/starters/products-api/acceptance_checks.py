import unittest

from fastapi.testclient import TestClient

from app import app


class ProductsTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def product_ids(self, **params):
        response = self.client.get("/products", params=params)
        self.assertEqual(response.status_code, 200)
        return [product["id"] for product in response.json()]

    def test_category(self):
        self.assertEqual(self.product_ids(category="office"), [2, 5])

    def test_inclusive_price_bounds(self):
        self.assertEqual(self.product_ids(min_price=10, max_price=20), [1, 2, 3])

    def test_filters_are_combined(self):
        self.assertEqual(self.product_ids(category="books", min_price=15), [3, 4, 6])

    def test_pagination_runs_after_filtering(self):
        self.assertEqual(self.product_ids(category="books", page=2, page_size=2), [4, 6])

    def test_empty_pages_return_an_empty_array(self):
        self.assertEqual(self.product_ids(page=3, page_size=3), [])

    def test_inverted_price_range_is_a_client_error(self):
        response = self.client.get("/products", params={"min_price": 30, "max_price": 10})
        self.assertIn(response.status_code, (400, 422))


if __name__ == "__main__":
    unittest.main()
