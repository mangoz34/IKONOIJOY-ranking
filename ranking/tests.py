import base64
import json
from io import BytesIO
from unittest.mock import patch

from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from PIL import Image

from .files.songs import slist
from .function.ranking import SongRanker
from .function.song import Song
from .models import UserChoice
from .views import ranking_card_limit


class RankerTests(SimpleTestCase):
    def test_ranking_card_limits_match_deployment(self):
        self.assertEqual(ranking_card_limit(56), 12)
        self.assertEqual(ranking_card_limit(65), 12)
        self.assertEqual(ranking_card_limit(66), 10)

    def test_every_catalog_finishes_with_each_song_in_order(self):
        for catalog in slist:
            with self.subTest(size=len(catalog)):
                inputs = list(reversed(range(len(catalog))))
                ranker = SongRanker(inputs)
                while pair := ranker.get_current_pair():
                    ranker.choose(pair[0] < pair[1])
                    ranker = SongRanker.from_dict(
                        json.loads(json.dumps(ranker.to_dict()))
                    )
                self.assertEqual(ranker.result, sorted(inputs))

    def test_small_and_legacy_state(self):
        self.assertEqual(SongRanker([]).result, [])
        self.assertEqual(SongRanker([0]).result, [0])
        ranker = SongRanker.from_dict(
            {
                "temp_list": [[3]],
                "current_pairs": [[[1], [2]]],
                "tmp_left": [0],
                "tmp_right": [4],
                "merged_list": [],
            }
        )
        while pair := ranker.get_current_pair():
            ranker.choose(pair[0] < pair[1])
        self.assertEqual(ranker.result, [0, 1, 2, 3, 4])


class WorkflowTests(TestCase):
    def post_json(self, route, data):
        return self.client.post(reverse(route), data, content_type="application/json")

    def test_landing_and_invalid_or_missing_session(self):
        self.assertContains(self.client.get(reverse("index")), "歌曲清單")
        for route in ("rank", "result", "record", "full_list"):
            self.assertRedirects(self.client.get(reverse(route)), reverse("index"))
        for route in ("choose_song", "bookmark"):
            self.assertEqual(self.client.get(reverse(route)).status_code, 405)
            self.assertEqual(self.post_json(route, {}).status_code, 409)
        self.assertEqual(UserChoice.objects.count(), 0)

    def test_ranking_posts_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(
            client.post(reverse("start_ranking"), {"list_ref": "1"}).status_code, 403
        )
        client.get(reverse("index"))
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("start_ranking"),
            {"list_ref": "100"},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 302)

    def test_ranking_resumes_on_home_visit_and_records_only_once(self):
        catalog = [
            Song("曲一", "example-1", 0),
            Song("曲二", "example-2", 0),
            Song("曲三", "example-3", 0),
        ]
        with (
            patch("ranking.views.songs.slist", [catalog]),
            patch("ranking.views.random.shuffle"),
        ):
            response = self.client.post(
                reverse("start_ranking"), {"list_ref": "1", "oshi1": "メンバー"}
            )
            self.assertRedirects(response, reverse("rank"))
            self.assertContains(self.client.get(reverse("rank")), "曲一")
            self.client.get(reverse("index"))
            self.assertEqual(self.client.get(reverse("rank")).status_code, 200)
            self.assertEqual(
                self.post_json("choose_song", {"choice": "false"}).status_code, 400
            )
            self.assertEqual(self.post_json("choose_song", "[invalid").status_code, 400)
            self.assertEqual(
                self.post_json(
                    "choose_song", {"choice": True, "comparison": 9}
                ).status_code,
                409,
            )

            state = self.post_json(
                "choose_song", {"choice": True, "comparison": 0}
            ).json()
            self.assertEqual(state["comparison"], 1)
            self.assertEqual(
                self.post_json(
                    "choose_song", {"choice": True, "comparison": 0}
                ).status_code,
                409,
            )
            while not state["finished"]:
                state = self.post_json(
                    "choose_song", {"choice": True, "comparison": state["comparison"]}
                ).json()
            self.assertEqual(UserChoice.objects.count(), 1)
            self.assertIsNone(UserChoice.objects.get().ip)

            for _ in range(2):
                response = self.client.get(reverse("result"))
                self.assertContains(response, "曲一")
                with Image.open(
                    BytesIO(base64.b64decode(response.context["base64_image"]))
                ) as image:
                    self.assertEqual(image.format, "PNG")
                self.assertEqual(UserChoice.objects.count(), 1)
            self.assertContains(self.client.get(reverse("full_list")), "曲三")
            stats = self.client.get(reverse("oshi_statistics")).json()["statistics"]
            self.assertEqual(stats["oshi_love"], [{"name": "メンバー", "count": 1}])

    def test_bookmark_validates_catalog_and_accepts_exact_selection_count(self):
        catalog = [Song("First", "a", 0), Song("Second", "b", 0)]
        with patch("ranking.views.songs.slist", [catalog]):
            response = self.client.post(reverse("make_bookmark"), {"background": "1"})
            self.assertContains(response, "First")
            self.assertEqual(response.context["total_selections"], 2)
            self.assertEqual(
                self.post_json(
                    "bookmark", {"song_name": "Other", "selection_number": 1}
                ).status_code,
                400,
            )
            self.assertEqual(
                self.post_json(
                    "bookmark", {"song_name": "First", "selection_number": 2}
                ).status_code,
                409,
            )
            self.assertEqual(
                self.post_json(
                    "bookmark", {"song_name": "First", "selection_number": 1}
                ).json()["next_selection"],
                2,
            )
            self.assertRedirects(self.client.get(reverse("result")), reverse("index"))
            self.assertEqual(
                self.post_json(
                    "bookmark", {"song_name": "Second", "selection_number": 2}
                ).json()["status"],
                "complete",
            )
            self.assertContains(self.client.get(reverse("full_list")), "Second")
            self.assertEqual(UserChoice.objects.count(), 1)

    def test_completion_retry_keeps_the_first_saved_submission(self):
        from .function.database import record_user_choice

        favorites = ["", "", ""]
        first = record_user_choice(
            "repeat-session", favorites, ["First"], ["First", "Second"]
        )
        retry = record_user_choice(
            "repeat-session", favorites, ["Changed"], ["Changed"]
        )
        self.assertEqual(first, retry)
        self.assertEqual(
            UserChoice.objects.filter(session_id="repeat-session").count(), 1
        )

    def test_statistics_handles_legacy_song_values(self):
        UserChoice.objects.create(session_id="legacy-a", song='["song", null, []]')
        UserChoice.objects.create(session_id="legacy-b", song="not JSON")
        response = self.client.get(reverse("oshi_statistics"))
        self.assertEqual(
            response.json()["statistics"]["song_list"], [{"name": "song", "count": 1}]
        )
