"""v0.7 primary/secondary pointer marker behaviour; no hardware dependencies."""
import unittest
from bboy_markers import click_start,click_end

class MouseMarkerTests(unittest.TestCase):
    def test_left_click_starts_inside_existing_window_without_moving_end(self):
        self.assertEqual(click_start(0,5.333,2,40),(2.,5.333))
    def test_left_click_rehomes_window_after_current_end(self):
        a,b=click_start(0,5.333,30,60)
        self.assertAlmostEqual(a,30)
        self.assertAlmostEqual(b,35.333)
    def test_left_click_away_before_start_when_would_exceed_limit(self):
        a,b=click_start(20,36,2,60)
        self.assertAlmostEqual(a,2)
        self.assertAlmostEqual(b,18)
    def test_left_click_near_tail(self):
        a,b=click_start(0,5.333,39.99,40)
        self.assertAlmostEqual(a,39.98)
        self.assertAlmostEqual(b,40)
    def test_right_click_sets_exact_end(self):
        self.assertEqual(click_end(10,17.75,40),(10,17.75))
    def test_right_click_rejects_reversed_end(self):
        with self.assertRaisesRegex(ValueError,'END must be after START'):
            click_end(10,9,30)
    def test_right_click_rejects_exceeding_limit(self):
        with self.assertRaisesRegex(ValueError,'16 seconds'):
            click_end(0,17,60)
    def test_short_selection_supported(self):
        self.assertEqual(click_end(0.1,0.12,2),(0.1,0.12))

if __name__=='__main__':unittest.main()
