import pygame
import random
from settings import Z_MAX

class Obstacle:
    """Base class for all obstacles moving in the pseudo-3D space."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX):
        self.lane = lane
        self.z = z
        self.y_offset = 0.0
        self.speed = 0.0       # Base speed relative to the ground (moving trains move towards player)
        self.is_active = True
        
        # Dimensions in 3D world units
        self.width = 0.6
        self.height = 1.0
        self.depth = 0.5
        self.type = "base"
        self.color = (255, 0, 0)
        self.shadow_size = 1.0

    def reset(self, lane: float, z: float, speed: float = 0.0):
        self.lane = lane
        self.z = z
        self.speed = speed
        self.is_active = True

    def update(self, dt: float, game_speed: float):
        """Moves the obstacle closer along the Z axis based on game speed and obstacle speed."""
        # Net speed is game speed + relative obstacle speed (e.g. moving train)
        self.z -= (game_speed + self.speed) * dt
        if self.z < -10.0:
            self.is_active = False

    def get_collision_box(self):
        """Returns the 3D bounding box for collision detection."""
        return {
            "lane_min": self.lane - self.width / 2.0,
            "lane_max": self.lane + self.width / 2.0,
            "y_min": self.y_offset,
            "y_max": self.y_offset + self.height,
            "z_min": self.z - self.depth / 2.0,
            "z_max": self.z + self.depth / 2.0
        }


class LowBarrier(Obstacle):
    """A low barrier obstacle that the player must jump over."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX):
        super().__init__(lane, z)
        self.type = "LOW_BARRIER"
        self.width = 0.75
        self.height = 0.70
        self.depth = 0.40
        self.color = (255, 140, 0) # Dark Orange
        self.shadow_size = 0.85

    def reset(self, lane: float, z: float, speed: float = 0.0):
        super().reset(lane, z, speed)
        self.type = "LOW_BARRIER"
        self.height = 0.70


class HighBarrier(Obstacle):
    """An overhead obstacle that the player must slide under."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX):
        super().__init__(lane, z)
        self.type = "HIGH_BARRIER"
        self.width = 0.85
        # The barrier hangs in the air, so the collision bounds block the upper level.
        self.height = 2.4   # Structural height
        self.depth = 0.40
        self.color = (220, 20, 60)  # Crimson
        self.shadow_size = 0.9

    def get_collision_box(self):
        # A High Barrier is an archway. The collision box is ONLY the overhead beam.
        # Bottom of the overhead beam is at Y = 0.85, top is at Y = 2.4.
        # If the player is sliding, their y_max is ~0.93. To avoid clipping, 
        # we block range Y = 0.90 to 2.4. If player slides (height is 0.93, but we can set 
        # y_max to 0.90), sliding player fits under the 0.90 threshold.
        return {
            "lane_min": self.lane - self.width / 2.0,
            "lane_max": self.lane + self.width / 2.0,
            "y_min": 0.88,  # Collision zone starts above slide height
            "y_max": self.height,
            "z_min": self.z - self.depth / 2.0,
            "z_max": self.z + self.depth / 2.0
        }


class Train(Obstacle):
    """A train carriage that occupies a lane completely. Can be stationary or moving."""
    
    def __init__(self, lane: float = 0.0, z: float = Z_MAX, speed: float = 0.0):
        super().__init__(lane, z)
        self.reset_train(lane, z, speed)

    def reset_train(self, lane: float, z: float, speed: float):
        super().reset(lane, z, speed)
        self.type = "TRAIN"
        self.width = 0.85
        self.height = 2.8   # Tall block, cannot jump over from ground level
        self.depth = 14.0   # Long carriage
        # Randomize train colors (Subway red, yellow, green)
        self.color = random.choice([
            (200, 30, 30),   # Crimson red
            (30, 100, 200),  # Steel blue
            (40, 150, 40)    # Sub-green
        ])
        self.shadow_size = 1.0
        
        # Moving train details
        self.headlight_timer = 0.0
        # If speed > 0, it is moving towards the player
        self.is_moving = speed > 0.0
        
        # Stationary trains have a chance to feature a front climbing ramp
        self.has_ramp = (not self.is_moving) and (random.random() < 0.45)
        
        # Add windows
        self.window_count = 6
        self.windows_color = (255, 230, 150) # Warm glow

    def reset(self, lane: float, z: float, speed: float = 0.0):
        self.reset_train(lane, z, speed)

    def update(self, dt: float, game_speed: float):
        super().update(dt, game_speed)
        # Pulse headlight light rays slightly
        self.headlight_timer += dt * 5.0
