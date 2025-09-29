# attendance/utils.py
from geopy.distance import geodesic
from django.conf import settings

def is_valid_location(point_lat, point_lon):
    school_coords = (settings.SCHOOL_LOCATION['latitude'], 
                    settings.SCHOOL_LOCATION['longitude'])
    point_coords = (point_lat, point_lon)
    
    distance = geodesic(school_coords, point_coords).meters
    return distance <= settings.SCHOOL_LOCATION['radius_m']