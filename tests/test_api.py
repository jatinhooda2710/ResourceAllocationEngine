import unittest

from httpx import ASGITransport, AsyncClient

from allocation.api import app


class DispatchApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")
        self.addAsyncCleanup(self.client.aclose)

    async def test_every_listed_scenario_compares_exactly_greedy_and_batch(self) -> None:
        response = await self.client.get("/api/scenarios")
        self.assertEqual(response.status_code, 200)
        scenarios = response.json()
        self.assertGreater(len(scenarios), 1)
        for summary in scenarios:
            with self.subTest(scenario=summary["id"]):
                response = await self.client.get(f"/api/scenarios/{summary['id']}/comparison")
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertEqual(payload["summary"], summary)
                self.assertEqual([result["strategy"] for result in payload["results"]], ["greedy", "batch"])
                for result in payload["results"]:
                    self.assertEqual(
                        len(result["assignments"]) + len(result["unassigned"]),
                        len(payload["scenario"]["visits"]),
                    )

    async def test_walkthrough_has_explainable_difference(self) -> None:
        response = await self.client.get("/api/scenarios/two-visit-demo/comparison")
        results = response.json()["results"]
        greedy, batch = results
        self.assertEqual(len(greedy["assignments"]), 1)
        self.assertEqual(len(batch["assignments"]), 2)
        self.assertEqual(greedy["unassigned"][0]["visit_id"], "wound-care")
        self.assertTrue(greedy["unassigned"][0]["explanation"])

    async def test_unknown_scenario_returns_not_found(self) -> None:
        response = await self.client.get("/api/scenarios/unknown/comparison")
        self.assertEqual(response.status_code, 404)

    async def test_archive_has_the_recorded_ml_metrics(self) -> None:
        response = await self.client.get("/api/archive/ml")
        self.assertEqual(response.status_code, 200)
        archive = response.json()
        ml = next(row for row in archive["results"] if row["strategy"] == "ML-guided")
        self.assertEqual((ml["covered"], ml["highPriorityCovered"], ml["travelMinutes"]), (1025, 420, 8733))
        self.assertEqual(sum(row["cases"] for row in archive["audit"]), 600)

    async def test_shift_endpoint_keeps_normal_and_callout_metrics_for_both_strategies(self) -> None:
        available = (await self.client.get("/api/shifts")).json()
        self.assertEqual(len(available), 2)
        response = await self.client.get(f"/api/shifts/{available[0]['id']}/comparison")
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["scenario"]["callout_clinician"], "mina")
        self.assertEqual([row["strategy"] for row in result["results"]], ["greedy", "batch"])
        for row in result["results"]:
            self.assertEqual(row["normal"]["metrics"]["covered"], 16)
            self.assertIn("cedar", row["changes"]["recovered"])
        self.assertEqual([row["callout"]["metrics"]["covered"] for row in result["results"]], [14, 15])
