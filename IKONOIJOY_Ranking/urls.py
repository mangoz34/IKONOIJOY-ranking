"""Public URL routes for the ranking site."""

from django.contrib import admin
from django.urls import path

from ranking import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.index, name="index"),
    path("home", views.index, name="home"),
    path("start_ranking", views.start_ranking, name="start_ranking"),
    path("rank", views.rank, name="rank"),
    path("bookmark", views.bookmark, name="bookmark"),
    path("make_bookmark", views.make_bookmark, name="make_bookmark"),
    path("choose_song", views.choose_song, name="choose_song"),
    path("result", views.result, name="result"),
    path("record", views.record, name="record"),
    path("full_list", views.see_full_result, name="full_list"),
    path("api/oshi-statistics", views.oshi_statistics_view, name="oshi_statistics"),
]
