from shapely import affinity
from shapely.geometry.base import BaseGeometry


def rotate_geometry(geometry: BaseGeometry, angle_deg: float, origin="centroid") -> BaseGeometry:
    return affinity.rotate(geometry, angle_deg, origin=origin, use_radians=False)
