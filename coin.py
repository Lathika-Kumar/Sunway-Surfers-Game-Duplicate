import pygame
import math
from settings import Z_MAX

class Coin:
    """Represents a collectible gold coin in the pseudo-3D space."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX, y_offset: float = 0.5):
        self.reset(lane, z, y_offset)

    def reset(self, lane: float, z: float, y_offset: float = 0.5):
        self.lane = lane
        self.z = z
        self.y_offset = y_offset # height above the ground
        self.is_active = True
        
        # Dimensions
        self.radius = 0.22 # World size radius
        
        # Animating rotation angle
        self.rotation_angle = 0.0
        
        # Magnet attraction state
        self.is_pulled = False

    def update(self, dt: float, game_speed: float, player_lane: float, player_y: float, magnet_active: bool):
        """Moves the coin towards the player, pulling it if magnet is active."""
        
        # 1. Update Rotation
        self.rotation_angle += dt * 4.5  # Rotation velocity
        if self.rotation_angle > 2 * math.pi:
            self.rotation_angle -= 2 * math.pi
            
        # 2. Magnet Attraction logic
        # Pull coins in range (z < 38.0) when magnet power-up is active
        if magnet_active and self.z < 38.0 and self.z > 0.0:
            self.is_pulled = True
            
            # Interpolation speed increases as coin gets closer
            pull_factor = min(15.0, 4.0 + (38.0 - self.z) * 0.4)
            
            # Pull in all three dimensions (lane, y_offset, z) towards player position (z=0)
            self.lane += (player_lane - self.lane) * pull_factor * dt
            # Target is chest-height (player_y + 0.6)
            self.y_offset += ((player_y + 0.6) - self.y_offset) * pull_factor * dt
            
            # Pull faster in Z direction
            self.z += (0.0 - self.z) * pull_factor * dt
        else:
            self.is_pulled = False
            # Normal movement towards player
            self.z -= game_speed * dt
            
        # 3. Deactivate if passed screen
        if self.z < -2.0:
            self.is_active = False

    def get_collision_box(self):
        """Returns the 3D bounding box for collision check."""
        return {
            "lane_min": self.lane - self.radius,
            "lane_max": self.lane + self.radius,
            "y_min": self.y_offset - self.radius,
            "y_max": self.y_offset + self.radius,
            "z_min": self.z - 0.4,
            "z_max": self.z + 0.4
        }
