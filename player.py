import pygame
import math
from settings import (
    LANES, LANE_SWITCH_SPEED, GRAVITY, JUMP_FORCE, SLIDE_DURATION,
    CHARACTERS, POWERUP_COLORS, STARTING_HOVERBOARDS, SNEAKERS_JUMP_FORCE,
    STUMBLE_INSPECTOR_DURATION
)

class Player:
    """Represents the player character with physics, states, and animation timers."""
    
    def __init__(self):
        self.selected_character = "Jake"
        self.reset()

    def reset(self):
        # Position states
        self.lane = 0.0          # Current lane offset (-1.0 to 1.0)
        self.target_lane = 0.0   # Goal lane offset
        
        # Vertical physics
        self.y_offset = 0.0      # Current elevation off track
        self.y_vel = 0.0         # Vertical velocity
        self.ground_level = 0.0  # Base level (0.0 on tracks, train.height e.g. 2.8 on roofs)
        
        # Action states
        self.is_jumping = False
        self.is_sliding = False
        self.slide_timer = 0.0
        
        # Power-up states
        self.hoverboard_active = False
        self.sneakers_active = False
        self.jetpack_active = False
        self.hoverboards_count = STARTING_HOVERBOARDS
        
        # Timer ticks
        self.stumble_timer = 0.0
        self.invulnerability_timer = 0.0
        
        # Game status
        self.is_dead = False
        
        # Active Powerup Timers (seconds remaining)
        self.active_powerups = {
            "magnet": 0.0,
            "shield": 0.0,
            "double_coin": 0.0,
            "hoverboard": 0.0,
            "sneakers": 0.0,
            "jetpack": 0.0
        }
        
        # Procedural animation parameters
        self.run_timer = 0.0
        self.left_leg_angle = 0.0
        self.right_leg_angle = 0.0
        self.left_arm_angle = 0.0
        self.right_arm_angle = 0.0
        self.head_bob_y = 0.0
        self.body_tilt = 0.0
        self.crouch_factor = 1.0  # Shrinks height during slide
        
        try:
            from assets import AssetCache
            self.anim_mgr = AssetCache.get_instance().get_character_animation_manager(self.selected_character)
        except Exception:
            self.anim_mgr = None

    def set_character(self, name: str):
        if name in CHARACTERS:
            self.selected_character = name
            try:
                from assets import AssetCache
                self.anim_mgr = AssetCache.get_instance().get_character_animation_manager(name)
            except Exception:
                self.anim_mgr = None

    def move_left(self):
        """Move left one lane if possible."""
        if self.is_dead:
            return
        
        # Find current lane index and move to left
        current_idx = LANES.index(self.target_lane)
        if current_idx > 0:
            self.target_lane = LANES[current_idx - 1]

    def move_right(self):
        """Move right one lane if possible."""
        if self.is_dead:
            return
        
        # Find current lane index and move to right
        current_idx = LANES.index(self.target_lane)
        if current_idx < len(LANES) - 1:
            self.target_lane = LANES[current_idx + 1]

    def jump(self):
        """Triggers a jump if player is grounded (on ground or on top of a train)."""
        if self.is_dead or self.is_jumping or self.jetpack_active:
            return
            
        # Cancel sliding if jumping
        self.is_sliding = False
        self.slide_timer = 0.0
        self.crouch_factor = 1.0
        
        self.is_jumping = True
        
        # Dynamic jump force based on Sneakers power-up
        j_force = SNEAKERS_JUMP_FORCE if self.has_powerup("sneakers") else JUMP_FORCE
        self.y_vel = j_force

    def slide(self):
        """Triggers a slide. Pulls the player down fast if jumping."""
        if self.is_dead or self.jetpack_active:
            return
            
        # If in the air, slam down to slide immediately onto train roof or ground
        if self.is_jumping:
            self.is_jumping = False
            self.y_offset = self.ground_level
            self.y_vel = 0.0
            
        self.is_sliding = True
        self.slide_timer = SLIDE_DURATION
        self.crouch_factor = 0.55

    def deploy_hoverboard(self) -> bool:
        """Attempts to activate a hoverboard from inventory. Returns True if successful."""
        if self.is_dead or self.jetpack_active or self.hoverboard_active:
            return False
            
        if self.hoverboards_count > 0:
            self.hoverboards_count -= 1
            self.hoverboard_active = True
            self.active_powerups["hoverboard"] = 15.0 # Board lasts 15s
            return True
        return False

    def update(self, dt: float, run_speed: float):
        """Updates physics, power-up timers, and procedural limb animations."""
        if self.is_dead:
            return

        # 1. Update Lane Switch Physics
        lane_diff = self.target_lane - self.lane
        if abs(lane_diff) > 0.005:
            # Smoothly transition to target lane
            self.lane += lane_diff * LANE_SWITCH_SPEED * dt
            # Body tilt during lane change
            self.body_tilt = -lane_diff * 12.0
        else:
            self.lane = self.target_lane
            self.body_tilt = 0.0

        # 2. Update vertical height physics
        if self.jetpack_active:
            # Jetpack floats player high in the sky (target y = 5.2)
            self.y_offset += (5.2 - self.y_offset) * 6.0 * dt
            self.y_vel = 0.0
            self.is_jumping = False
        else:
            # Apply gravity if above current ground level or jumping
            if self.y_offset > self.ground_level or self.is_jumping:
                self.y_offset += self.y_vel * dt
                self.y_vel -= GRAVITY * dt
                
                # Check landing
                if self.y_offset <= self.ground_level:
                    self.y_offset = self.ground_level
                    self.is_jumping = False
                    self.y_vel = 0.0
            else:
                # Snap smoothly to ground level (e.g. running up train ramps)
                self.y_offset = self.ground_level

        # 3. Update Slide Physics
        if self.is_sliding:
            self.slide_timer -= dt
            if self.slide_timer <= 0.0:
                self.is_sliding = False
                self.crouch_factor = 1.0

        # 4. Update Powerup Timers
        for ptype in self.active_powerups:
            if self.active_powerups[ptype] > 0.0:
                self.active_powerups[ptype] = max(0.0, self.active_powerups[ptype] - dt)

        # Update boolean flags based on timers
        self.hoverboard_active = self.active_powerups["hoverboard"] > 0.0
        self.sneakers_active = self.active_powerups["sneakers"] > 0.0
        self.jetpack_active = self.active_powerups["jetpack"] > 0.0

        # Update cooldown timers
        self.invulnerability_timer = max(0.0, self.invulnerability_timer - dt)
        self.stumble_timer = max(0.0, self.stumble_timer - dt)

        # 5. Update Procedural Animation Limb Angles
        self.update_animations(dt, run_speed)

        # 6. Update Sprite Animation Manager
        if self.anim_mgr:
            if self.jetpack_active:
                self.anim_mgr.set_state("jetpack")
            elif self.hoverboard_active:
                self.anim_mgr.set_state("surf")
            elif self.is_jumping:
                self.anim_mgr.set_state("jump")
            elif self.is_sliding:
                self.anim_mgr.set_state("slide")
            else:
                self.anim_mgr.set_state("run")
                
            speed_factor = 1.0
            if self.anim_mgr.current_state == "run":
                speed_factor = run_speed / 22.0
                
            self.anim_mgr.update(dt, speed_factor)


    def update_animations(self, dt: float, run_speed: float):
        """Generates walking/running cycles using trigonometric oscillations."""
        
        # Increase timer proportional to running speed
        animation_rate = run_speed * 0.65
        self.run_timer += dt * animation_rate
        
        if self.jetpack_active:
            # Jetpack pose: hanging legs swaying, hands holding backpack straps
            self.left_leg_angle = 12.0 * math.sin(self.run_timer * 1.5)
            self.right_leg_angle = -12.0 * math.sin(self.run_timer * 1.5)
            self.left_arm_angle = -90.0
            self.right_arm_angle = -90.0
            self.head_bob_y = 2.0
            self.body_tilt = 4.0
            
        elif self.hoverboard_active:
            # Board pose: crouching surfer balance pose, body rotated
            self.left_leg_angle = 35.0
            self.right_leg_angle = 15.0
            self.left_arm_angle = 50.0
            self.right_arm_angle = -45.0
            self.head_bob_y = 3.0
            # Surf tilt
            self.body_tilt = -16.0 + 4.0 * math.sin(self.run_timer)
            
        elif self.is_jumping:
            # Jump pose: arms up, legs pulled up slightly
            self.left_leg_angle = 30.0
            self.right_leg_angle = -20.0
            self.left_arm_angle = -110.0
            self.right_arm_angle = -110.0
            self.head_bob_y = -3.0
            
        elif self.is_sliding:
            # Slide pose: compact body, arms pulled backwards
            self.left_leg_angle = 75.0
            self.right_leg_angle = 75.0
            self.left_arm_angle = 80.0
            self.right_arm_angle = 80.0
            self.head_bob_y = 6.0
            
        else:
            # Standard Running animation (Sine wave oscillations)
            swing_freq = self.run_timer
            # Legs move in opposite phases
            self.left_leg_angle = math.sin(swing_freq) * 42.0
            self.right_leg_angle = -math.sin(swing_freq) * 42.0
            
            # Arms swing opposite to corresponding legs
            self.left_arm_angle = -math.sin(swing_freq) * 35.0
            self.right_arm_angle = math.sin(swing_freq) * 35.0
            
            # Head bobs up and down twice as fast as step cycle
            self.head_bob_y = abs(math.sin(swing_freq * 2.0)) * 4.0 - 2.0

    def has_powerup(self, powerup_type: str) -> bool:
        """Returns True if the specified powerup is active."""
        return self.active_powerups.get(powerup_type, 0.0) > 0.0

    def get_collision_box(self):
        """Returns current 3D world space bounding box of player for collision calculations."""
        width = 0.50 # Horizontal width in lane space
        height = 1.70 * self.crouch_factor # Vertical height
        
        # 3D bounding box ranges
        lane_min = self.lane - width / 2.0
        lane_max = self.lane + width / 2.0
        
        y_min = self.y_offset
        y_max = self.y_offset + height
        
        # Z-depth: Player thickness
        z_min = -0.5
        z_max = 0.9
        
        return {
            "lane_min": lane_min,
            "lane_max": lane_max,
            "y_min": y_min,
            "y_max": y_max,
            "z_min": z_min,
            "z_max": z_max
        }
