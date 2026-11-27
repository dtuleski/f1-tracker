"""Camera constants that other units can import without loading OpenCV."""

TAG_FAMILY = "tag25h9"
TAG_GRID = 7  # cells per side: 5x5 data plus a one-cell black border
MAX_TAG_ID = 34  # tag25h9 has 35 tags: 0 to 34

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 800
DEFAULT_FPS = 100
