"""Immutable entry in the song catalog."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Song:
    name: str
    ID: str
    group: int
