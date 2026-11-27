"""Camera and tags: capture, AprilTag detection, line crossing, tag sheet.

Depends only on race_engine types; the app registers CameraSource as a
crossing source.
"""

from .constants import MAX_TAG_ID, TAG_FAMILY
