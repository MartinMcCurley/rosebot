"""Observe the supported career clock while the desktop server is attached."""
import time

from engine import builds
import season_snapshots


class CalendarMonitor:
    def __init__(self, rose, path, scope, own_team, rank, new_reader, *, track_prospects=False,
                 archive_comparisons=None):
        self.rose = rose
        self.path = path
        self.scope = scope
        self.own_team = own_team
        self.rank = rank
        self.new_reader = new_reader
        self.track_prospects = track_prospects
        self.archive_comparisons = archive_comparisons
        self.last_observation = None
        self.staff_retry_at = None
        self.error = None

    @staticmethod
    def clock(rose):
        return builds.read_game_date(rose.read_at, rose.module_base, rose.build)

    def observe(self):
        rose = self.rose
        with rose.lock:
            if not rose.players or not rose.build or not rose.build.name.startswith('FM27'):
                self.last_observation = None
                return
            observed = self.clock(rose)
            if observed is None:
                self.error = 'Waiting for a supported live game clock.'
                self.last_observation = None
                return
            if (self.last_observation == (rose.loaded_at, observed)
                    and (self.staff_retry_at is None or time.monotonic() < self.staff_retry_at)):
                return

            stamp, pid = rose.loaded_at, rose.pid

        def collect(*tracking):
            # A fresh reader keeps this automatic sweep isolated from open
            # player drawers, filter lists and any session capture in progress.
            current = self.new_reader()
            if not current.attach():
                raise ValueError(current.error or 'Could not read the current population.')
            if current.pid != pid or current.date_source != 'live game clock' or current.game_date != observed:
                raise ValueError('The game changed during the player read. Retrying.')
            team = self.own_team(current)
            payload = self.rank(current, team, *tracking)
            if self.clock(current) != observed or self.own_team(current) != team:
                raise ValueError('The save changed during the snapshot. Retrying.')
            return payload

        result = season_snapshots.capture_due(self.path, self.scope, observed, collect,
                                              track_prospects=self.track_prospects)
        if self.archive_comparisons:
            self.archive_comparisons(self.path, self.scope)
        self.staff_retry_at = time.monotonic() + 300 if result['status'] == 'staff_pending' else None
        self.last_observation = (stamp, observed)
        self.error = None

    def run(self, stop):
        while not stop.is_set():
            try:
                self.observe()
            except Exception as error:
                # Keep the server alive and the boundary pending for the next poll.
                self.error = str(error)
            stop.wait(10 if self.error is None else 30)
