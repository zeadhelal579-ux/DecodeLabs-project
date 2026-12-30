"""Regression checks for encoder-phase grouping."""

import unittest

import numpy as np

from .boosted import phase_events
from .detection import Candidates


def candidates(times):
    return Candidates(np.asarray(times), np.zeros((len(times), 1)), np.ones(len(times)))


class PhaseTests(unittest.TestCase):
    def test_two_repeating_faults_and_isolated_noise(self):
        peaks = candidates([1.2, 1.215, 5.4, 7.1, 9.2, 13.4, 17.2, 21.4])
        scores = np.array([.95, .61, .94, .99, .55, .81, .87, .78])
        events = phase_events(peaks, scores, .72, np.array([0., 8., 16., 24.]), tolerance=.009)
        self.assertEqual([event["time_s"] for event in events], [1.2, 5.4, 9.2, 13.4, 17.2, 21.4])
        self.assertEqual({event["sector"] for event in events}, {2, 6})

    def test_near_zero_phase_uses_one_sector(self):
        peaks = candidates([7.988, 8.015, 23.994])
        events = phase_events(peaks, np.array([.94, .89, .96]), .75, np.array([0., 8., 16., 24.]))
        self.assertEqual(len(events), 3)
        self.assertEqual(len({event["sector"] for event in events}), 1)

    def test_no_reference_has_time_only(self):
        events = phase_events(candidates([1.2, 3.4]), np.array([.94, .10]), .75)
        self.assertEqual(len(events), 1)
        self.assertIsNone(events[0]["sector"])
        self.assertEqual(events[0]["time_s"], 1.2)
