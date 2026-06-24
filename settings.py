import pygame
from enum import Enum, auto

# Game States
class GameState(Enum):
    MENU = auto()
    CHARACTER_SELECT = auto()
    PLAYING = auto()
    PAUSED = auto()
    GAME_OVER = auto()
    SETTINGS = auto()
    SHOP = auto()

# Weather System Types
class WeatherType(Enum):
    SUNNY = auto()
    RAIN = auto()
    FOG = auto()
    STORM = auto()
    NIGHT = auto()

# Screen Dimensions
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
FPS = 60

# Pseudo-3D Perspective Constants
FOV = 8.0              # Field of view controls perspective distortion
Z_MAX = 100.0          # Spawn depth of obstacles/coins
HORIZON_Y_FRAC = 0.35  # Horizon line height as a fraction of screen height
BOTTOM_Y_FRAC = 0.90   # Ground line height as a fraction of screen height
MAX_LANE_OFFSET_FRAC = 0.32  # Lane distance from center at the bottom of the screen
FOG_START_Z = 60.0     # Z distance where fog effect begins
SEGMENT_LENGTH = 20.0  # Z length of a single track segment
MAX_ACTIVE_SEGMENTS = 6 # Maximum number of segments concurrently loaded

# Lanes
LANE_LEFT = -1.0
LANE_CENTER = 0.0
LANE_RIGHT = 1.0
LANES = [LANE_LEFT, LANE_CENTER, LANE_RIGHT]

# Physics & Gameplay
GRAVITY = 28.0         # Acceleration downwards
JUMP_FORCE = 11.5      # Initial upward velocity
SLIDE_DURATION = 0.7   # Slide duration in seconds
LANE_SWITCH_SPEED = 12.0 # Lane change interpolation speed
BASE_SPEED = 22.0      # World Z units traveled per second
SPEED_INCREMENT = 0.04 # Speed increase per second
MAX_SPEED = 50.0       # Cap on speed
COIN_SCORE_VALUE = 50  # Score points per coin collected

# Character Configurations
CHARACTERS = {
    "Jake": {
        "primary_color": (30, 144, 255),    # Dodger Blue
        "accent_color": (255, 69, 0),       # Orange Red
        "pants_color": (50, 50, 50),        # Dark Grey
        "hair_color": (218, 165, 32),       # Goldenrod
        "description": "Standard runner. Agile and balanced.",
        "cost": 0
    },
    "Tricky": {
        "primary_color": (255, 20, 147),   # Deep Pink
        "accent_color": (50, 205, 50),      # Lime Green
        "pants_color": (70, 130, 180),      # Steel Blue
        "hair_color": (255, 255, 0),        # Bright Yellow
        "description": "Fast-paced skater. High energy.",
        "cost": 300
    },
    "Spike": {
        "primary_color": (128, 0, 128),     # Purple
        "accent_color": (255, 255, 255),    # White
        "pants_color": (17, 17, 17),        # Near Black
        "hair_color": (255, 0, 0),          # Red Mohawk
        "description": "Punk rocker. Rebel energy.",
        "cost": 800
    }
}

# Color Palettes for Day/Night Cycles
SKY_DAY = (135, 206, 235)       # Light Sky Blue
SKY_SUNSET = (253, 94, 83)       # Sunset Red/Orange
SKY_NIGHT = (10, 10, 30)         # Very dark blue
SKY_DAWN = (212, 140, 175)       # Pinkish Dawn

GROUND_DAY = (34, 139, 34)       # Forest Green
GROUND_SUNSET = (107, 142, 35)   # Olive Drab Green
GROUND_NIGHT = (5, 20, 5)        # Dark silhouette green
GROUND_DAWN = (80, 100, 50)      # Muted dawn green

TRACK_DAY = (120, 120, 120)      # Steel Grey
TRACK_SUNSET = (90, 80, 80)      # Muted sunset grey
TRACK_NIGHT = (30, 30, 40)       # Dark night grey
TRACK_DAWN = (70, 70, 80)        # Muted dawn grey

FOG_COLOR_DAY = (200, 230, 255)
FOG_COLOR_SUNSET = (255, 180, 150)
FOG_COLOR_NIGHT = (5, 5, 20)
FOG_COLOR_DAWN = (230, 200, 220)

# Power-ups
POWERUP_DURATION = 8.0 # Active duration in seconds
POWERUP_COLORS = {
    "magnet": (0, 191, 255),       # Deep Sky Blue
    "shield": (0, 255, 127),       # Spring Green
    "double_coin": (255, 215, 0),   # Gold
    "hoverboard": (255, 20, 147),   # Deep Pink
    "sneakers": (255, 255, 0),     # Bright Yellow
    "jetpack": (255, 69, 0)        # Orange Red
}

STARTING_HOVERBOARDS = 3
SNEAKERS_JUMP_FORCE = 16.5     # Much higher jump height
STUMBLE_INSPECTOR_DURATION = 8.5 # Inspector runs behind you for 8.5s after a stumble

# Particles
PARTICLE_POOL_SIZE = 150

# Sprite Asset Configurations
CHAR_FRAME_WIDTH = 96
CHAR_FRAME_HEIGHT = 96
COIN_FRAME_WIDTH = 64
COIN_FRAME_HEIGHT = 64

