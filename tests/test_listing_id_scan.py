"""Listing staleness gate + MTGO tournament-id scan fallback."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

from pauper_meta.db import db_session, init_db, upsert_event
from pauper_meta.ingest import (
    discover_pauper_events_by_id_scan,
    listing_event_from_decklists_data,
    listing_needs_id_scan,
    run_ingest,
)
from pauper_meta.parse_mtgo import ListingEvent


def _le(slug: str) -> ListingEvent:
    return ListingEvent(
        slug=slug,
        url=f"https://www.mtgo.com/decklist/{slug}/",
        event_type="challenge",
    )


class ListingIdScanTests(unittest.TestCase):
    def test_listing_event_from_decklists_data_builds_canonical_slug(self) -> None:
        le = listing_event_from_decklists_data(
            {
                "description": "Pauper Challenge 32",
                "format": "CPAUPER",
                "event_id": "12859891",
                "starttime": "2026-11-30 18:00:00.0",
            }
        )
        assert le is not None
        self.assertEqual(le.event_type, "challenge")
        self.assertEqual(le.slug, "pauper-challenge-32-2026-11-3012859891")
        self.assertTrue(le.url.endswith("/pauper-challenge-32-2026-11-3012859891/"))

    def test_listing_event_ignores_non_pauper(self) -> None:
        self.assertIsNone(
            listing_event_from_decklists_data(
                {
                    "description": "Modern Challenge 32",
                    "format": "CMODERN",
                    "event_id": "12859888",
                    "starttime": "2026-11-30 02:00:00.0",
                }
            )
        )

    def test_listing_needs_id_scan_when_newest_holding_stale(self) -> None:
        events = [_le("pauper-challenge-32-2026-11-2712859860")]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "t.sqlite"
            init_db(db)
            self.assertTrue(
                listing_needs_id_scan(
                    events, db_path=db, today=date(2026, 12, 1), stale_days=2
                )
            )

    def test_listing_needs_id_scan_when_listing_behind_db(self) -> None:
        events = [_le("pauper-challenge-32-2026-11-2712859860")]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "t.sqlite"
            init_db(db)
            with db_session(db) as conn:
                upsert_event(
                    conn,
                    {
                        "id": "12859883",
                        "name": "Pauper Challenge 32",
                        "start_time": "2026-11-29 18:00:00.0",
                        "channel": "mtgo",
                        "event_type": "challenge",
                        "player_count": 64,
                        "source_url": (
                            "https://www.mtgo.com/decklist/"
                            "pauper-challenge-32-2026-11-2912859883/"
                        ),
                        "raw_path": None,
                        "ingested_at": "2026-11-30T00:00:00+00:00",
                    },
                )
            # Holding date is fresh enough, but listing id < DB id.
            self.assertTrue(
                listing_needs_id_scan(
                    events, db_path=db, today=date(2026, 11, 28), stale_days=2
                )
            )

    def test_listing_healthy_skips_id_scan(self) -> None:
        events = [_le("pauper-challenge-32-2026-11-2912859883")]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "t.sqlite"
            init_db(db)
            self.assertFalse(
                listing_needs_id_scan(
                    events, db_path=db, today=date(2026, 11, 30), stale_days=2
                )
            )

    def test_discover_pauper_events_by_id_scan(self) -> None:
        html_pauper = (
            "window.MTGO.decklists.data = "
            '{"description":"Pauper Challenge 16","format":"CPAUPER",'
            '"event_id":"12859898","starttime":"2026-12-01 11:00:00.0",'
            '"decklists":[]};'
            "window.MTGO.decklists.type = 'tournament';"
        )
        html_other = (
            "window.MTGO.decklists.data = "
            '{"description":"Legacy Challenge 32","format":"CLEGACY",'
            '"event_id":"12859899","starttime":"2026-12-01 14:00:00.0",'
            '"decklists":[]};'
            "window.MTGO.decklists.type = 'tournament';"
        )

        def get_text(url: str) -> str:
            if url.endswith("12859898/"):
                return html_pauper
            if url.endswith("12859899/"):
                return html_other
            raise ValueError("missing decklists.data")

        fetcher = MagicMock()
        fetcher.delay_sec = 1.5
        fetcher.get_text.side_effect = get_text

        found = discover_pauper_events_by_id_scan(
            fetcher=fetcher,
            start_after_id=12859897,
            ahead=2,
            probe_delay_sec=0,
        )
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].slug, "pauper-challenge-16-2026-12-0112859898")
        self.assertEqual(fetcher.delay_sec, 1.5)  # restored

    def test_run_ingest_merges_id_scan_before_lookback(self) -> None:
        stale_listing = """
        <a href="/decklist/pauper-challenge-32-2026-11-2712859860">x</a>
        """
        html_new = (
            "window.MTGO.decklists.data = "
            '{"description":"Pauper Challenge 32","format":"CPAUPER",'
            '"event_id":"12859891","starttime":"2026-11-30 18:00:00.0",'
            '"decklists":[]};'
            "window.MTGO.decklists.type = 'tournament';"
        )

        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            db = Path(tmp) / "t.sqlite"
            raw.mkdir()
            init_db(db)
            with db_session(db) as conn:
                upsert_event(
                    conn,
                    {
                        "id": "12859883",
                        "name": "Pauper Challenge 32",
                        "start_time": "2026-11-29 18:00:00.0",
                        "channel": "mtgo",
                        "event_type": "challenge",
                        "player_count": 64,
                        "source_url": (
                            "https://www.mtgo.com/decklist/"
                            "pauper-challenge-32-2026-11-2912859883/"
                        ),
                        "raw_path": None,
                        "ingested_at": "2026-11-30T00:00:00+00:00",
                    },
                )

            fetcher = MagicMock()
            fetcher.raw_dir = raw
            fetcher.delay_sec = 0
            fetcher.fetch_listing.return_value = (stale_listing, raw / "listing.html")
            fetcher.fetch_monthly_listing.return_value = (stale_listing, raw / "m.html")

            def get_text(url: str) -> str:
                if "12859891" in url:
                    return html_new
                raise ValueError("window.MTGO.decklists.data not found in HTML")

            fetcher.get_text.side_effect = get_text

            from unittest.mock import patch

            with (
                patch("pauper_meta.ingest.ID_SCAN_AHEAD", 8),
                patch("pauper_meta.ingest.listing_needs_id_scan", return_value=True),
                patch(
                    "pauper_meta.ingest.discover_pauper_events_by_id_scan",
                    return_value=[
                        _le("pauper-challenge-32-2026-11-3012859891"),
                    ],
                ) as scan,
                patch("pauper_meta.ingest.event_has_complete_decks", return_value=True),
                patch("pauper_meta.ingest._prune_pending_queues"),
            ):
                summary = run_ingest(db_path=db, fetcher=fetcher, lookback=1)

            scan.assert_called_once()
            self.assertTrue(summary["id_scan"]["triggered"])
            self.assertEqual(
                summary["id_scan"]["found"],
                ["pauper-challenge-32-2026-11-3012859891"],
            )
            # lookback=1 but discovered event is first → candidate kept
            self.assertEqual(summary["candidates"], 1)
            self.assertEqual(summary["skipped"][0]["event_id"], "12859891")
            self.assertTrue(
                any(f.get("slug") == "listing-id-scan" for f in summary["failed"])
            )


if __name__ == "__main__":
    unittest.main()
