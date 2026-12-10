import unittest
from unittest.mock import patch

from app import create_app


class UserFavoriteRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    @patch("app.api.v1.routes.get_current_user_id", return_value=17)
    @patch("app.api.v1.routes.get_db_connection")
    def test_list_favorites_returns_only_isbns_for_current_user(
        self, get_connection, _get_current_user_id
    ):
        cursor = get_connection.return_value.cursor.return_value
        cursor.fetchall.return_value = [{"isbn": "978-0441172719"}]

        response = self.client.get("/api/user/favorites")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"favorites": ["978-0441172719"]})
        query, params = cursor.execute.call_args.args
        self.assertIn("WHERE user_id = %s", query)
        self.assertEqual(params, (17,))

    @patch("app.api.v1.routes.get_current_user_id", return_value=17)
    @patch("app.api.v1.routes.get_db_connection")
    def test_add_favorite_inserts_for_current_user_and_commits(
        self, get_connection, _get_current_user_id
    ):
        cursor = get_connection.return_value.cursor.return_value

        response = self.client.put("/api/user/favorites/978-0441172719")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"message": "Favorite saved"})
        query, params = cursor.execute.call_args.args
        self.assertIn("INSERT INTO Favorites", query)
        self.assertIn("ON DUPLICATE KEY UPDATE", query)
        self.assertEqual(params, (17, "978-0441172719"))
        get_connection.return_value.commit.assert_called_once()

    @patch("app.api.v1.routes.get_current_user_id", return_value=17)
    @patch("app.api.v1.routes.get_db_connection")
    def test_delete_favorite_is_scoped_to_current_user_and_commits(
        self, get_connection, _get_current_user_id
    ):
        cursor = get_connection.return_value.cursor.return_value

        response = self.client.delete("/api/user/favorites/978-0441172719")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"message": "Favorite removed"})
        query, params = cursor.execute.call_args.args
        self.assertIn("DELETE FROM Favorites", query)
        self.assertIn("user_id = %s AND isbn = %s", query)
        self.assertEqual(params, (17, "978-0441172719"))
        get_connection.return_value.commit.assert_called_once()

    @patch("app.api.v1.routes.get_current_user_id", return_value=None)
    @patch("app.api.v1.routes.get_db_connection")
    def test_favorites_require_authentication(self, get_connection, _get_user_id):
        response = self.client.get("/api/user/favorites")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json, {"message": "Authentication required"})
        get_connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
