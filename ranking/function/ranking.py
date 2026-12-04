"""Resumable merge sort driven by a user's left-or-right choices."""

from collections import deque


class SongRanker:
    def __init__(self, songs):
        self.pending = deque(deque([song]) for song in songs)
        self.ready = deque()
        self.left = deque()
        self.right = deque()
        self.merged = []
        self.result = None
        self.step = 0
        self._advance()

    def _advance(self):
        if len(self.pending) == 1:
            self.ready.append(self.pending.popleft())
        if not self.pending:
            if len(self.ready) <= 1:
                self.result = list(self.ready[0]) if self.ready else []
                return
            self.pending, self.ready = self.ready, self.pending
        self.left = self.pending.popleft()
        self.right = self.pending.popleft()

    def get_current_pair(self):
        if self.result is None:
            return self.left[0], self.right[0]
        return None

    def choose(self, left_wins):
        if type(left_wins) is not bool:
            raise ValueError("choice must be a boolean")
        if self.result is not None:
            return True

        chosen = self.left if left_wins else self.right
        self.merged.append(chosen.popleft())
        self.step += 1
        if not self.left or not self.right:
            self.ready.append(deque([*self.merged, *self.left, *self.right]))
            self.merged = []
            self.left.clear()
            self.right.clear()
            self._advance()
        return self.result is not None

    def to_dict(self):
        return {
            "pending": [list(run) for run in self.pending],
            "ready": [list(run) for run in self.ready],
            "left": list(self.left),
            "right": list(self.right),
            "merged": self.merged,
            "result": self.result,
            "step": self.step,
        }

    @classmethod
    def from_dict(cls, data):
        ranker = cls.__new__(cls)
        if "pending" in data:
            ranker.pending = deque(deque(run) for run in data["pending"])
            ranker.ready = deque(deque(run) for run in data["ready"])
            ranker.left = deque(data["left"])
            ranker.right = deque(data["right"])
            ranker.merged = list(data["merged"])
            ranker.result = data["result"]
            ranker.step = data["step"]
        else:
            # Older sessions stored one queue of pairs and one list of completed runs.
            ranker.pending = deque(
                deque(run) for pair in data["current_pairs"] for run in pair if run
            )
            ranker.ready = deque(deque(run) for run in data["temp_list"])
            ranker.left = deque(data["tmp_left"])
            ranker.right = deque(data["tmp_right"])
            ranker.merged = list(data["merged_list"])
            ranker.result = None
            ranker.step = 0
            if not (ranker.left and ranker.right):
                ranker.result = list(ranker.ready[0]) if len(ranker.ready) == 1 else []
        return ranker
