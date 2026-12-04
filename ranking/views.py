"""Session-backed ranking, bookmark, and result endpoints."""

import json
import random

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .files import songs
from .function import database, plot
from .function.ranking import SongRanker

GROUPS = {"1": 0, "10": 1, "100": 2, "111": 3, "11": 4, "101": 5, "110": 6}
BOOKMARK_GROUPS = {"1": 10, "10": 12, "100": 12, "111": 10}
WORKFLOW_KEYS = (
    "access",
    "ranker",
    "songs",
    "song_list",
    "song_count",
    "oshi",
    "sorted_songs",
    "full_sorted_songs",
    "total_selections",
    "record",
    "mode",
)


def begin(request, mode, index):
    request.session.cycle_key()
    for key in WORKFLOW_KEYS:
        request.session.pop(key, None)
    request.session.update(
        {
            "mode": mode,
            "song_list": index,
            "oshi": [
                request.POST.get(f"oshi{i}", "").strip()[:16] for i in range(1, 4)
            ],
        }
    )


def read_json(request):
    try:
        payload = json.loads(request.body)
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def ranking_card_limit(song_count):
    return 10 if song_count > 65 else 12


def pair_context(ranker, catalog):
    context = {"finished": False, "comparison": ranker.step}
    for position, index in enumerate(ranker.get_current_pair(), start=1):
        song = catalog[index]
        context[f"song{position}"] = song.name
        context[f"song{position}_youtube_id"] = song.ID
        context[f"song{position}_color"] = song.group
    return context


def save_result(request, names, full_ranking):
    if request.session.session_key is None:
        request.session.create()
    names, full_ranking = database.record_user_choice(
        request.session.session_key,
        request.session.get("oshi", ["", "", ""]),
        names,
        full_ranking,
    )
    request.session.update(
        {
            "sorted_songs": names,
            "full_sorted_songs": full_ranking,
            "record": 1,
        }
    )
    request.session.pop("ranker", None)
    request.session.pop("access", None)


@never_cache
@require_GET
def index(request):
    return render(request, "index.html")


@require_POST
def start_ranking(request):
    group = request.POST.get("list_ref")
    if not group:
        groups = set(request.POST.getlist("groups"))
        if groups <= {"1", "10", "100"}:
            group = str(sum(map(int, groups)))
    index = GROUPS.get(group)
    if index is None:
        return redirect("index")
    catalog = songs.slist[index]
    if not catalog:
        return redirect("index")
    begin(request, "ranking", index)
    if len(catalog) == 1:
        names = [catalog[0].name]
        save_result(request, names, names)
        return redirect("result")
    order = list(range(len(catalog)))
    random.shuffle(order)
    request.session["ranker"] = SongRanker(order).to_dict()
    return redirect("rank")


def session_group(request):
    # Older bookmark sessions identified the template by its original song count.
    legacy_group = {72: 0, 51: 1, 52: 1, 15: 2}.get(
        request.session.get("song_count"), 3
    )
    return request.session.get("song_list", legacy_group)


def active_ranker(request):
    if (
        request.session.get("mode") != "ranking"
        and request.session.get("access") != "1"
    ):
        return None
    state = request.session.get("ranker")
    index = request.session.get("song_list")
    if (
        isinstance(state, dict)
        and isinstance(index, int)
        and 0 <= index < len(songs.slist)
    ):
        return SongRanker.from_dict(state), songs.slist[index]
    return None


@never_cache
@require_GET
def rank(request):
    if request.session.get("record") == 1 or request.session.get("sorted_songs"):
        return redirect("result")
    active = active_ranker(request)
    if not active or active[0].get_current_pair() is None:
        return redirect("index")
    return render(request, "ranking.html", pair_context(*active))


@require_POST
def choose_song(request):
    if request.session.get("record") == 1:
        return JsonResponse({"finished": True})
    active = active_ranker(request)
    if not active:
        return JsonResponse({"error": "Start a ranking first."}, status=409)
    data = read_json(request)
    choice = data.get("choice")
    if type(choice) is not bool:
        return JsonResponse({"error": "Choose left or right."}, status=400)
    ranker, catalog = active
    if data.get("comparison", ranker.step) != ranker.step:
        return JsonResponse(
            {"error": "This comparison has already changed."}, status=409
        )
    if ranker.choose(choice):
        names = [catalog[index].name for index in ranker.result]
        save_result(request, names[:ranking_card_limit(len(catalog))], names)
        return JsonResponse({"finished": True})

    request.session["ranker"] = ranker.to_dict()
    return JsonResponse(pair_context(ranker, catalog))


@never_cache
@require_GET
def result(request):
    names = request.session.get("sorted_songs")
    if not names or len(names) < request.session.get("total_selections", 0):
        return redirect("index")
    index = session_group(request)
    if type(index) is not int or not 0 <= index < len(songs.slist):
        index = 3
    oshi = request.session.get("oshi", ["", "", ""])
    return render(
        request,
        "result.html",
        {
            "base64_image": plot.plot_rank(names, index, oshi),
            "image_type": "image/png",
            "sorted_songs": names,
            "has_full_list": bool(request.session.get("full_sorted_songs")),
        },
    )


@require_GET
def record(request):
    return redirect("result" if request.session.get("sorted_songs") else "index")


@require_GET
def oshi_statistics_view(request):
    return JsonResponse(
        {"success": True, "statistics": database.get_oshi_statistics()},
        json_dumps_params={"ensure_ascii": False},
    )


@require_POST
def make_bookmark(request):
    group = request.POST.get("background", "111")
    if group not in BOOKMARK_GROUPS:
        return redirect("index")
    index = GROUPS[group]
    begin(request, "bookmark", index)
    catalog = songs.slist[index]
    request.session["total_selections"] = min(BOOKMARK_GROUPS[group], len(catalog))
    return render(
        request,
        "bookmark.html",
        {
            "song_json": json.dumps(
                [{"name": song.name, "youtube_id": song.ID} for song in catalog]
            ),
            "current_selection": 1,
            "total_selections": request.session["total_selections"],
        },
    )


@require_POST
def bookmark(request):
    if (
        request.session.get("mode") != "bookmark"
        and "total_selections" not in request.session
    ):
        return JsonResponse(
            {"status": "error", "message": "Start a bookmark first."}, status=409
        )
    if request.session.get("record") == 1:
        return JsonResponse({"status": "complete", "redirect_url": reverse("result")})

    data = read_json(request)
    name = data.get("song_name")
    catalog = songs.slist[session_group(request)]
    selected = request.session.get("sorted_songs", [])
    if not isinstance(name, str) or not any(song.name == name for song in catalog):
        return JsonResponse(
            {"status": "error", "message": "Choose a song from the list."}, status=400
        )
    if data.get("selection_number") != len(selected) + 1:
        return JsonResponse(
            {"status": "error", "message": "This selection has already changed."},
            status=409,
        )
    selected = [*selected, name]
    if len(selected) >= request.session["total_selections"]:
        save_result(request, selected, selected)
        return JsonResponse({"status": "complete", "redirect_url": reverse("result")})
    request.session["sorted_songs"] = selected
    return JsonResponse(
        {
            "status": "success",
            "message": f"{len(selected)} / {request.session['total_selections']} : {name}",
            "next_selection": len(selected) + 1,
        }
    )


@require_GET
def see_full_result(request):
    names = request.session.get("full_sorted_songs")
    if not names:
        return redirect("index")
    return render(request, "full_list.html", {"sorted_songs": names})
