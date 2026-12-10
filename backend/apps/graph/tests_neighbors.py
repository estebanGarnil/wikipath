
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from .services import (
    decode_cursor,
    get_neighbor_count,
    get_neighbors,
)


class NeighborCountTests(SimpleTestCase):

    def setUp(self):
        cache.clear()

    @patch("apps.graph.services.read_query")
    def test_zero_total_is_cached(self, query):

        query.return_value = [{"total": 0}]

        self.assertEqual(get_neighbor_count(3, "out"), 0)
        self.assertEqual(get_neighbor_count(3, "out"), 0)

        query.assert_called_once()

    @patch("apps.graph.services.read_query")
    def test_cache_separates_pages_and_directions(self, query):

        query.side_effect = [
            [{"total": 212}],
            [{"total": 40}],
            [{"total": 7}],
        ]

        self.assertEqual(get_neighbor_count(3, "out"), 212)
        self.assertEqual(get_neighbor_count(3, "in"), 40)
        self.assertEqual(get_neighbor_count(7, "out"), 7)
        self.assertEqual(get_neighbor_count(3, "out"), 212)

        self.assertEqual(query.call_count, 3)

    @patch("apps.graph.services.read_query")
    def test_total_stays_independent_of_cursor_and_last_page(
        self,
        query,
    ):

        query.side_effect = [
            # Première page : aucun classement sémantique.
            [],

            # Récupération des voisins.
            [
                {
                    "page": {"page_id": 7},
                    "score": None,
                },
                {
                    "page": {"page_id": 9},
                    "score": None,
                },
            ],

            # Nombre total de voisins.
            [{"total": 2}],

            # Deuxième page : toujours aucun classement sémantique.
            [],

            # Dernier voisin.
            [
                {
                    "page": {"page_id": 9},
                    "score": None,
                },
            ],
        ]

        first = get_neighbors(3, "out", 1, 0)

        self.assertTrue(first["has_more"])
        self.assertIsNotNone(first["next_cursor"])

        last_id, last_score = decode_cursor(
            first["next_cursor"],
            page_id=3,
            direction="out",
            order="page_id",
            version=None,
        )

        self.assertEqual(last_id, 7)
        self.assertIsNone(last_score)

        last = get_neighbors(
            3,
            "out",
            1,
            first["next_cursor"],
        )

        self.assertFalse(last["has_more"])
        self.assertIsNone(last["next_cursor"])

        self.assertEqual(first["total_neighbors"], 2)
        self.assertEqual(last["total_neighbors"], 2)

        self.assertEqual(
            first["neighbors"],
            [{"page_id": 7}],
        )

        self.assertEqual(
            last["neighbors"],
            [{"page_id": 9}],
        )

        self.assertEqual(query.call_count, 5)
