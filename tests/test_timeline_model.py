"""Unit tests for the editable timeline model; no GUI required."""
import unittest

from zervx_ai_editor.interface.timeline_model import TimelineModel


class TimelineModelTests(unittest.TestCase):
    def setUp(self):
        self.model = TimelineModel(12)
        self.first = self.model.clips[0].id

    def test_initial_clip_covers_source(self):
        self.assertEqual(self.model.export_segments(), [(0.0, 12.0)])

    def test_split_creates_adjacent_clips(self):
        right = self.model.split(self.first, 5)
        self.assertEqual(self.model.export_segments(), [(0.0, 5.0), (5.0, 12.0)])
        self.assertEqual(right.timeline_start, 5.0)

    def test_trim_left_preserves_timeline_right_edge(self):
        clip = self.model.trim(self.first, source_start=2)
        self.assertEqual((clip.source_start, clip.source_end), (2.0, 12.0))
        self.assertEqual(clip.timeline_start, 0.0)
        self.assertEqual(clip.timeline_end, 10.0)

    def test_trim_rejects_invalid_range(self):
        for kwargs in ({"source_start": 11.98}, {"source_end": 13},
                       {"source_start": float("nan")}, {"source_end": float("inf")},
                       {"source_start": "not-a-number"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.model.trim(self.first, **kwargs)

    def test_trim_right_ripples_following_clip_left(self):
        right = self.model.split(self.first, 5)
        self.model.trim(self.first, source_end=3)
        self.assertEqual([clip.timeline_start for clip in self.model.clips], [0.0, 3.0])
        self.assertEqual(self.model.export_segments(), [(0.0, 3.0), (5.0, 12.0)])
        self.assertEqual(right.timeline_end, 10.0)

    def test_trim_left_ripples_following_clip_left(self):
        right = self.model.split(self.first, 5)
        self.model.trim(right.id, source_start=7)
        self.assertEqual([clip.timeline_start for clip in self.model.clips], [0.0, 5.0])
        self.assertEqual(self.model.export_segments(), [(0.0, 5.0), (7.0, 12.0)])

    def test_split_then_trim_preserves_export_order(self):
        right = self.model.split(self.first, 5)
        self.model.trim(self.first, source_end=4)
        self.assertEqual(self.model.export_segments(), [(0.0, 4.0), (5.0, 12.0)])
        self.assertEqual(right.timeline_start, 4.0)

    def test_timeline_duration_tracks_edits(self):
        self.assertEqual(self.model.timeline_duration, 12.0)
        self.model.trim(self.first, source_start=2, source_end=10)
        self.assertEqual(self.model.timeline_duration, 8.0)

    def test_source_time_mapping_tracks_reordered_clips(self):
        right = self.model.split(self.first, 5)
        self.model.move(right.id, 0)
        self.assertEqual(self.model.source_time_at(1.0), 6.0)
        self.assertEqual(self.model.source_time_at(8.0), 1.0)
        self.assertIsNone(self.model.source_time_at(12.0))

    def test_timeline_duration_updates_after_delete(self):
        right = self.model.split(self.first, 5)
        self.model.delete(self.first)
        self.assertEqual(self.model.timeline_duration, 7.0)
        self.assertEqual(self.model.source_time_at(1.0), 6.0)

    def test_set_segments_restores_order_and_reflows(self):
        self.model.set_segments([(5, 9), (0, 3)])
        self.assertEqual(self.model.export_segments(), [(5.0, 9.0), (0.0, 3.0)])
        self.assertEqual([clip.timeline_start for clip in self.model.clips], [0.0, 4.0])
        self.assertEqual(self.model.timeline_duration, 7.0)

    def test_set_segments_rejects_invalid_data_without_partial_update(self):
        before = self.model.export_segments()
        with self.assertRaises(ValueError):
            self.model.set_segments([(0, 2), (11.99, 12)])
        with self.assertRaises(ValueError):
            self.model.set_segments([(float("nan"), 2)])
        with self.assertRaises(ValueError):
            self.model.set_segments([(False, 2)])
        self.assertEqual(self.model.export_segments(), before)

    def test_source_ranges_map_to_all_visible_edited_clips(self):
        right = self.model.split(self.first, 5)
        self.model.move(right.id, 0)
        self.assertEqual(
            self.model.source_range_to_timeline_ranges(1, 7),
            [(0.0, 2.0), (8.0, 12.0)],
        )
        self.assertEqual(self.model.source_time_positions(6), [1.0])

    def test_source_range_mapping_clips_to_trimmed_ranges(self):
        self.model.trim(self.first, source_start=3, source_end=9)
        self.assertEqual(
            self.model.source_range_to_timeline_ranges(0, 12),
            [(0.0, 6.0)],
        )
        self.assertEqual(self.model.source_time_positions(2), [])
        self.assertEqual(self.model.source_time_positions(4), [1.0])

    def test_move_changes_export_order_and_closes_gap(self):
        right = self.model.split(self.first, 5)
        self.model.move(right.id, 0)
        self.assertEqual(self.model.export_segments(), [(5.0, 12.0), (0.0, 5.0)])
        self.assertEqual([clip.timeline_start for clip in self.model.clips], [0.0, 7.0])

    def test_delete_removes_clip_and_closes_gap(self):
        right = self.model.split(self.first, 5)
        self.model.delete(self.first)
        self.assertEqual(self.model.export_segments(), [(5.0, 12.0)])
        self.assertEqual(right.timeline_start, 0.0)

    def test_undo_redo_split(self):
        right = self.model.split(self.first, 5)
        self.assertTrue(self.model.can_undo)
        self.assertTrue(self.model.undo())
        self.assertEqual(self.model.export_segments(), [(0.0, 12.0)])
        self.assertFalse(self.model.can_undo)
        self.assertTrue(self.model.can_redo)
        self.assertTrue(self.model.redo())
        self.assertEqual(self.model.export_segments(), [(0.0, 5.0), (5.0, 12.0)])
        self.assertEqual(self.model.clips[1].id, right.id)

    def test_new_edit_clears_redo_history(self):
        self.model.split(self.first, 5)
        self.model.undo()
        self.model.trim(self.first, source_end=8)
        self.assertFalse(self.model.can_redo)
        self.assertFalse(self.model.redo())

    def test_undo_redo_reorder_and_delete(self):
        right = self.model.split(self.first, 5)
        self.model.move(right.id, 0)
        self.assertTrue(self.model.undo())
        self.assertEqual(self.model.export_segments(), [(0.0, 5.0), (5.0, 12.0)])
        self.assertTrue(self.model.redo())
        self.assertEqual(self.model.export_segments(), [(5.0, 12.0), (0.0, 5.0)])
        self.model.delete(right.id)
        self.assertTrue(self.model.undo())
        self.assertEqual(self.model.export_segments(), [(5.0, 12.0), (0.0, 5.0)])

    def test_undo_redo_trim(self):
        self.model.trim(self.first, source_start=2, source_end=10)
        self.assertEqual(self.model.export_segments(), [(2.0, 10.0)])
        self.model.undo()
        self.assertEqual(self.model.export_segments(), [(0.0, 12.0)])
        self.model.redo()
        self.assertEqual(self.model.export_segments(), [(2.0, 10.0)])

    def test_undo_redo_project_segment_restore(self):
        self.model.set_segments([(5, 9), (0, 3)])
        self.model.undo()
        self.assertEqual(self.model.export_segments(), [(0.0, 12.0)])
        self.model.redo()
        self.assertEqual(self.model.export_segments(), [(5.0, 9.0), (0.0, 3.0)])

    def test_undo_without_history_is_noop(self):
        self.assertFalse(self.model.undo())
        self.assertFalse(self.model.redo())


    def test_constructor_rejects_non_finite_duration(self):
        for duration in (float("nan"), float("inf"), float("-inf"), "bad"):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                TimelineModel(duration)

    def test_mapping_rejects_non_finite_positions(self):
        for value in (float("nan"), float("inf"), "bad"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.model.source_time_at(value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.model.source_time_positions(value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.model.source_range_to_timeline_ranges(0, value)

    def test_split_and_move_reject_non_finite_positions(self):
        for value in (float("nan"), float("inf"), "bad"):
            with self.subTest(operation="split", value=value), self.assertRaises(ValueError):
                self.model.split(self.first, value)
            with self.subTest(operation="move", value=value), self.assertRaises(ValueError):
                self.model.move(self.first, value)
        self.assertEqual(self.model.export_segments(), [(0.0, 12.0)])

    def test_playback_segments_follow_trimmed_and_reordered_timeline(self):
        right = self.model.split(self.first, 5)
        self.model.trim(self.first, source_end=4)
        self.model.move(right.id, 0)
        self.assertEqual(self.model.playback_segments_from(1), [(6.0, 12.0), (0.0, 4.0)])

    def test_playback_segments_start_inside_later_clip(self):
        self.model.set_segments([(5, 9), (0, 3)])
        # The first clip occupies timeline 0-4 and the second 4-7;
        # at timeline 5, playback resumes one second into source range 0-3.
        self.assertEqual(self.model.playback_segments_from(5), [(1.0, 3.0)])

    def test_playback_segments_at_end_are_empty(self):
        self.assertEqual(self.model.playback_segments_from(12), [])

    def test_playback_segments_reject_invalid_playhead(self):
        for value in (True, -1, float("nan"), float("inf"), "bad"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.model.playback_segments_from(value)

    def test_unknown_clip_is_rejected(self):
        with self.assertRaises(KeyError):
            self.model.delete("missing")


if __name__ == "__main__":
    unittest.main()
