import math
import unittest

from openpilot.selfdrive.nav.curve_lookahead import SharpCurve, upcoming_sharp_curve


def _route(straight_m, radius_m, arc_turn_deg, step_m=5.0):
  """Polyline in metres: straight_m straight, then an arc of radius_m turning arc_turn_deg."""
  points = [(0.0, y) for y in range(0, int(straight_m) + 1, int(step_m))]
  x, y = points[-1]
  arc_len = radius_m * math.radians(arc_turn_deg)
  steps = max(2, int(round(arc_len / step_m)))
  for i in range(1, steps + 1):
    heading = math.radians(arc_turn_deg) * i / steps
    x += (arc_len / steps) * math.sin(heading)
    y += (arc_len / steps) * math.cos(heading)
    points.append((x, y))

  cumulative = [0.0]
  for i in range(1, len(points)):
    cumulative.append(cumulative[-1] + math.dist(points[i], points[i - 1]))
  bearings = [(math.degrees(math.atan2(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])) + 360.0) % 360.0
              for i in range(len(points) - 1)]
  return bearings, cumulative


class TestCurveLookahead(unittest.TestCase):
  def test_straight_route_has_no_curve(self):
    bearings, cumulative = _route(400.0, 30.0, 0.0)
    self.assertIsNone(upcoming_sharp_curve(bearings, cumulative, 0.0))

  def test_gentle_bend_is_not_sharp(self):
    bearings, cumulative = _route(200.0, 250.0, 60.0)
    self.assertIsNone(upcoming_sharp_curve(bearings, cumulative, 0.0))

  def test_sharp_bend_is_reported(self):
    bearings, cumulative = _route(60.0, 30.0, 80.0)
    curve = upcoming_sharp_curve(bearings, cumulative, 0.0)
    self.assertIsInstance(curve, SharpCurve)
    self.assertAlmostEqual(curve.distance, 60.0, delta=12.0)
    self.assertAlmostEqual(curve.target_speed, math.sqrt(1.6 * 30.0), delta=1.5)
    self.assertLess(curve.radius, 60.0)

  def test_bend_beyond_lookahead_is_ignored(self):
    bearings, cumulative = _route(400.0, 30.0, 80.0)
    self.assertIsNone(upcoming_sharp_curve(bearings, cumulative, 0.0, lookahead_m=140.0))

  def test_already_inside_the_bend_still_reports(self):
    bearings, cumulative = _route(60.0, 30.0, 80.0)
    curve = upcoming_sharp_curve(bearings, cumulative, 65.0)
    self.assertIsNotNone(curve)
    self.assertLess(curve.distance, 40.0)

  def test_tighter_bend_wins_over_a_milder_one(self):
    bearings, cumulative = _route(40.0, 120.0, 40.0)   # mild
    self.assertIsNone(upcoming_sharp_curve(bearings, cumulative, 0.0))

  def test_degenerate_inputs(self):
    self.assertIsNone(upcoming_sharp_curve([], [], 0.0))
    self.assertIsNone(upcoming_sharp_curve([10.0], [0.0], 0.0))
    self.assertIsNone(upcoming_sharp_curve([10.0, 10.0], [0.0, 5.0], 100.0))


if __name__ == '__main__':
  unittest.main()
