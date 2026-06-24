import pygame
import math
from settings import Z_MAX, POWERUP_DURATION

class PowerUp:
    """Represents a collectible power-up item in the pseudo-3D space."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX, y_offset: float = 0.5, ptype: str = "magnet"):
        self.reset(lane, z, y_offset, ptype)

    def reset(self, lane: float, z: float, y_offset: float = 0.5, ptype: str = "magnet"):
        self.lane = lane
        self.z = z
        self.y_offset = y_offset
        self.type = ptype # "magnet", "shield", "double_coin"
        self.is_active = True
        
        # Physical scale in world coordinates
        self.width = 0.4
        self.height = 0.4
        self.depth = 0.4
        self.bounce_timer = 0.0

    def update(self, dt: float, game_speed: float):
        """Moves the power-up along the tracks and runs a hovering animation."""
        self.z -= game_speed * dt
        self.bounce_timer += dt * 4.0
        
        # Floating bounce offset in Y axis
        # Hovering range of 0.15 units
        self.y_offset = 0.5 + math.sin(self.bounce_timer) * 0.15
        
        if self.z < -2.0:
            self.is_active = False

    def get_collision_box(self):
        """Returns the 3D bounding box for collision checking."""
        return {
            "lane_min": self.lane - self.width / 2.0,
            "lane_max": self.lane + self.width / 2.0,
            "y_min": self.y_offset - self.height / 2.0,
            "y_max": self.y_offset + self.height / 2.0,
            "z_min": self.z - self.depth / 2.0,
            "z_max": self.z + self.depth / 2.0
        }


class PowerUpManager:
    """Manages active power-ups, their remaining durations, and application logic."""
    
    def __init__(self):
        self.active_powerups = {
            "magnet": 0.0,
            "shield": 0.0,
            "double_coin": 0.0,
            "hoverboard": 0.0,
            "sneakers": 0.0,
            "jetpack": 0.0
        }

    def reset(self):
        for ptype in self.active_powerups:
            self.active_powerups[ptype] = 0.0

    def activate(self, ptype: str, duration: float = POWERUP_DURATION):
        """Activates a power-up or adds/refreshes its duration."""
        if ptype in self.active_powerups:
            # Shield does not stack, it just resets to duration. Magnet/Double Coin refresh.
            self.active_powerups[ptype] = duration

    def update(self, dt: float):
        """Ticks down active power-up timers."""
        for ptype in self.active_powerups:
            if self.active_powerups[ptype] > 0.0:
                self.active_powerups[ptype] = max(0.0, self.active_powerups[ptype] - dt)

    def is_active(self, ptype: str) -> bool:
        """Returns True if the specified power-up has remaining duration."""
        return self.active_powerups.get(ptype, 0.0) > 0.0

    def get_remaining_time(self, ptype: str) -> float:
        return self.active_powerups.get(ptype, 0.0)

    def get_active_powerups_dict(self):
        return self.active_powerups
