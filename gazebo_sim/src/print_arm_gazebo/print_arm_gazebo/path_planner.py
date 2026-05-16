"""
Pure-NumPy path generators for the 6-DOF robot arm.

All functions return closed loops (start == end) with waypoints spaced
at approximately *step* metres apart along each edge or arc.

Units: metres (positions), radians (angles).
"""

import numpy as np

# ═══════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════


def plan_square_xy(
    center_xy: tuple[float, float] = (0.0, 0.0),
    z: float = 0.2,
    size: float = 0.05,
    step: float = 0.002,
) -> np.ndarray:
    """Square on the XY plane.

    Parameters
    ----------
    center_xy : (cx, cy)
        Centre of the square.
    z : float
        Fixed Z height.
    size : float
        Side length of the square.
    step : float
        Approximate spacing between consecutive waypoints (metres).

    Returns
    -------
    ndarray of shape (N, 3)  —  closed path.
    """
    cx, cy = center_xy
    half = size / 2.0

    # Four corners (counter-clockwise, starting at bottom-left)
    corners = [
        (cx - half, cy - half),   # bottom-left
        (cx + half, cy - half),   # bottom-right
        (cx + half, cy + half),   # top-right
        (cx - half, cy + half),   # top-left
    ]

    points = []
    for i in range(4):
        x0, y0 = corners[i]
        x1, y1 = corners[(i + 1) % 4]
        edge_pts = _linspace_2d(x0, y0, x1, y1, step)
        # Include the start but exclude the end to avoid dupes;
        # the final corner-closing segment will link back.
        if i < 3:
            points.extend(edge_pts[:-1])
        else:
            points.extend(edge_pts)

    arr = np.array(points, dtype=np.float64)
    zcol = np.full((arr.shape[0], 1), z, dtype=np.float64)
    return np.hstack([arr, zcol])


def plan_circle_xy(
    center_xy: tuple[float, float] = (0.0, 0.0),
    z: float = 0.2,
    radius: float = 0.03,
    step: float = 0.002,
) -> np.ndarray:
    """Circle on the XY plane.

    Parameters
    ----------
    center_xy : (cx, cy)
        Centre of the circle.
    z : float
        Fixed Z height.
    radius : float
        Circle radius.
    step : float
        Approximate arc-length spacing between waypoints.

    Returns
    -------
    ndarray of shape (N, 3)  —  closed path.
    """
    cx, cy = center_xy

    # Angular increment that gives ~step arc-length spacing
    dtheta = step / max(radius, 1e-9)
    # Ensure at least 8 points for a recognisable circle
    n = max(int(np.ceil(2.0 * np.pi / dtheta)), 8)
    theta = np.linspace(0.0, 2.0 * np.pi, n, endpoint=True)

    xs = cx + radius * np.cos(theta)
    ys = cy + radius * np.sin(theta)
    zs = np.full_like(xs, z)

    return np.column_stack([xs, ys, zs])


def plan_polygon_xy(
    center_xy: tuple[float, float] = (0.0, 0.0),
    z: float = 0.2,
    radius: float = 0.03,
    sides: int = 6,
    step: float = 0.002,
) -> np.ndarray:
    """Regular polygon on the XY plane.

    Parameters
    ----------
    center_xy : (cx, cy)
        Centre of the polygon.
    z : float
        Fixed Z height.
    radius : float
        Circumscribed-circle radius.
    sides : int
        Number of sides (>= 3).
    step : float
        Approximate spacing between waypoints along each edge.

    Returns
    -------
    ndarray of shape (N, 3)  —  closed path.
    """
    assert sides >= 3, "A polygon must have at least 3 sides."

    cx, cy = center_xy

    # Vertices of the regular polygon (counter-clockwise)
    angles = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False)
    # Start at angle 0 (rightmost point)
    verts_x = cx + radius * np.cos(angles)
    verts_y = cy + radius * np.sin(angles)

    points = []
    for i in range(sides):
        x0, y0 = verts_x[i], verts_y[i]
        x1, y1 = verts_x[(i + 1) % sides], verts_y[(i + 1) % sides]
        edge_pts = _linspace_2d(x0, y0, x1, y1, step)
        if i < sides - 1:
            points.extend(edge_pts[:-1])
        else:
            points.extend(edge_pts)

    arr = np.array(points, dtype=np.float64)
    zcol = np.full((arr.shape[0], 1), z, dtype=np.float64)
    return np.hstack([arr, zcol])


def plan_rectangle_xy(
    center_xy: tuple[float, float] = (0.0, 0.0),
    z: float = 0.2,
    width: float = 0.08,
    height: float = 0.04,
    step: float = 0.002,
) -> np.ndarray:
    """Rectangle on the XY plane.

    Parameters
    ----------
    center_xy : (cx, cy)
        Centre of the rectangle.
    z : float
        Fixed Z height.
    width : float
        Size along X.
    height : float
        Size along Y.
    step : float
        Approximate spacing between waypoints.

    Returns
    -------
    ndarray of shape (N, 3)  —  closed path.
    """
    cx, cy = center_xy
    hw = width / 2.0
    hh = height / 2.0

    corners = [
        (cx - hw, cy - hh),   # bottom-left
        (cx + hw, cy - hh),   # bottom-right
        (cx + hw, cy + hh),   # top-right
        (cx - hw, cy + hh),   # top-left
    ]

    points = []
    for i in range(4):
        x0, y0 = corners[i]
        x1, y1 = corners[(i + 1) % 4]
        edge_pts = _linspace_2d(x0, y0, x1, y1, step)
        if i < 3:
            points.extend(edge_pts[:-1])
        else:
            points.extend(edge_pts)

    arr = np.array(points, dtype=np.float64)
    zcol = np.full((arr.shape[0], 1), z, dtype=np.float64)
    return np.hstack([arr, zcol])


# ═══════════════════════════════════════════════════════════════════════
# Internal helpers
# ═══════════════════════════════════════════════════════════════════════


def _linspace_2d(
    x0: float, y0: float,
    x1: float, y1: float,
    step: float,
) -> list[tuple[float, float]]:
    """Return evenly spaced 2-D points from (x0, y0) to (x1, y1)."""
    dx = x1 - x0
    dy = y1 - y0
    dist = np.hypot(dx, dy)
    n = max(int(np.ceil(dist / max(step, 1e-12))), 2)
    xs = np.linspace(x0, x1, n)
    ys = np.linspace(y0, y1, n)
    return list(zip(xs, ys))


# ═══════════════════════════════════════════════════════════════════════
# Self-test
# ═══════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    sq = plan_square_xy(z=0.2, size=0.05)
    print(f"Square: {sq.shape} points")
    assert abs(sq[0][2] - 0.2) < 1e-6
    assert np.allclose(sq[0], sq[-1]), "Square should be a closed loop"

    ci = plan_circle_xy(z=0.2, radius=0.03)
    print(f"Circle: {ci.shape} points")
    assert np.allclose(ci[0], ci[-1]), "Circle should be a closed loop"

    pg = plan_polygon_xy(z=0.2, radius=0.03, sides=6)
    print(f"Hexagon: {pg.shape} points")
    assert np.allclose(pg[0], pg[-1]), "Polygon should be a closed loop"

    re = plan_rectangle_xy(z=0.2, width=0.08, height=0.04)
    print(f"Rectangle: {re.shape} points")
    assert np.allclose(re[0], re[-1]), "Rectangle should be a closed loop"

    print("All tests passed")
