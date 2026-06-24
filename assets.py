import pygame
import math
import random
import os
from typing import Dict, List, Tuple, Optional
from settings import CHARACTERS, POWERUP_COLORS

class SpriteAnimation:
    """Stores a sequence of sprites representing a single animation state."""
    def __init__(self, frames: List[pygame.Surface], frame_duration: float = 0.1, loop: bool = True):
        self.frames = frames
        self.frame_duration = frame_duration
        self.loop = loop

class AnimationManager:
    """Manages active animation state, timer accumulation, and frame interpolation."""
    def __init__(self):
        self.animations: Dict[str, SpriteAnimation] = {}
        self.current_state: str = ""
        self.timer: float = 0.0

    def add_animation(self, name: str, anim: SpriteAnimation):
        self.animations[name] = anim

    def set_state(self, state: str):
        if self.current_state != state:
            self.current_state = state
            self.timer = 0.0

    def update(self, dt: float, play_speed_factor: float = 1.0):
        if not self.current_state or self.current_state not in self.animations:
            return
        
        anim = self.animations[self.current_state]
        self.timer += dt * play_speed_factor

    def get_current_frame(self) -> Optional[pygame.Surface]:
        if not self.current_state or self.current_state not in self.animations:
            return None
        
        anim = self.animations[self.current_state]
        total_duration = len(anim.frames) * anim.frame_duration
        
        if anim.loop:
            time_in_cycle = self.timer % total_duration
        else:
            time_in_cycle = min(self.timer, total_duration - 0.001)
            
        frame_idx = int(time_in_cycle / anim.frame_duration)
        frame_idx = max(0, min(len(anim.frames) - 1, frame_idx))
        return anim.frames[frame_idx]

class AssetCache:
    """Loads, caches, and slices sprite sheet frames from PNG files on disk."""
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.textures: Dict[str, pygame.Surface] = {}
        self.sliced_sheets: Dict[str, List[pygame.Surface]] = {}
        self.assets_dir = "assets"
        self.ensure_assets_exist()

    def ensure_assets_exist(self):
        """Creates the assets directory and procedurally generates default PNG assets if missing."""
        if not os.path.exists(self.assets_dir):
            os.makedirs(self.assets_dir)
            
        # Check asset version to force regeneration of upgraded assets
        ASSET_VERSION = "v4"
        ver_path = os.path.join(self.assets_dir, "version.txt")
        needs_regen = False
        if os.path.exists(ver_path):
            try:
                with open(ver_path, "r") as f:
                    curr_ver = f.read().strip()
                if curr_ver != ASSET_VERSION:
                    needs_regen = True
            except Exception:
                needs_regen = True
        else:
            needs_regen = True

        if needs_regen:
            # Delete old assets to force regeneration
            for f_name in os.listdir(self.assets_dir):
                if f_name.endswith(".png") or f_name == "version.txt":
                    try:
                        os.remove(os.path.join(self.assets_dir, f_name))
                    except Exception:
                        pass
            # Write new version file
            try:
                with open(ver_path, "w") as f:
                    f.write(ASSET_VERSION)
            except Exception:
                pass

            
        # Initialize pygame display if not already initialized (needed for some save functions, but we can do it headlessly)
        if not pygame.get_init():
            pygame.init()

        # Generate character sheets
        for char_name, config in CHARACTERS.items():
            path = os.path.join(self.assets_dir, f"char_{char_name.lower()}.png")
            if not os.path.exists(path):
                self.generate_character_sheet(char_name, config, path)
                
        # Generate coin sheet
        coin_path = os.path.join(self.assets_dir, "coin_sheet.png")
        if not os.path.exists(coin_path):
            self.generate_coin_sheet(coin_path)
            
        # Generate obstacles
        self.generate_obstacle_asset("barrier_low", (96, 48), os.path.join(self.assets_dir, "barrier_low.png"))
        self.generate_obstacle_asset("barrier_high", (96, 96), os.path.join(self.assets_dir, "barrier_high.png"))
        self.generate_obstacle_asset("train", (128, 128), os.path.join(self.assets_dir, "train.png"))
        self.generate_obstacle_asset("train_ramp", (128, 128), os.path.join(self.assets_dir, "train_ramp.png"))
        self.generate_obstacle_asset("gantry", (256, 256), os.path.join(self.assets_dir, "gantry.png"))
        self.generate_obstacle_asset("wall_panel", (96, 192), os.path.join(self.assets_dir, "wall_panel.png"))
        self.generate_obstacle_asset("tie", (128, 16), os.path.join(self.assets_dir, "tie.png"))

        # Generate powerups
        for pu_name in ["magnet", "shield", "double_coin", "hoverboard", "sneakers", "jetpack"]:
            path = os.path.join(self.assets_dir, f"powerup_{pu_name}.png")
            if not os.path.exists(path):
                self.generate_powerup_sprite(pu_name, path)
                
        # Generate backgrounds
        bg_sky = os.path.join(self.assets_dir, "bg_sky.png")
        if not os.path.exists(bg_sky):
            self.generate_sky_background(bg_sky)
        bg_city = os.path.join(self.assets_dir, "bg_city.png")
        if not os.path.exists(bg_city):
            self.generate_city_background(bg_city)

        # Generate attachments
        board_path = os.path.join(self.assets_dir, "hoverboard_board.png")
        if not os.path.exists(board_path):
            self.generate_hoverboard_attachment(board_path)
        jet_path = os.path.join(self.assets_dir, "jetpack_backpack.png")
        if not os.path.exists(jet_path):
            self.generate_jetpack_attachment(jet_path)

        # Generate chase silhouettes
        insp_path = os.path.join(self.assets_dir, "inspector.png")
        if not os.path.exists(insp_path):
            self.generate_inspector_silhouette(insp_path)
        dog_path = os.path.join(self.assets_dir, "dog.png")
        if not os.path.exists(dog_path):
            self.generate_dog_silhouette(dog_path)
        arr_path = os.path.join(self.assets_dir, "arrest.png")
        if not os.path.exists(arr_path):
            self.generate_arrest_silhouette(arr_path)

    def load_texture(self, filename: str) -> pygame.Surface:
        """Loads a texture from disk and caches it."""
        path = os.path.join(self.assets_dir, filename)
        if path not in self.textures:
            try:
                surf = pygame.image.load(path).convert_alpha()
                self.textures[path] = surf
            except Exception as e:
                print(f"Failed to load image {path}: {e}")
                # Create a fallback colored surface
                fallback = pygame.Surface((32, 32))
                fallback.fill((255, 0, 255))
                self.textures[path] = fallback
        return self.textures[path]

    def load_sliced_sheet(self, filename: str, frame_width: int, frame_height: int) -> List[pygame.Surface]:
        """Slices a sprite sheet horizontally into individual frame surfaces."""
        key = f"{filename}_{frame_width}_{frame_height}"
        if key not in self.sliced_sheets:
            sheet = self.load_texture(filename)
            sheet_width = sheet.get_width()
            num_frames = sheet_width // frame_width
            
            frames = []
            for i in range(num_frames):
                frame_rect = pygame.Rect(i * frame_width, 0, frame_width, frame_height)
                frame_surf = pygame.Surface((frame_width, frame_height), pygame.SRCALPHA)
                frame_surf.blit(sheet, (0, 0), frame_rect)
                frames.append(frame_surf)
            self.sliced_sheets[key] = frames
        return self.sliced_sheets[key]

    def get_character_animation_manager(self, char_name: str) -> AnimationManager:
        """Returns an AnimationManager preconfigured with animations sliced from the character sheet."""
        frames = self.load_sliced_sheet(f"char_{char_name.lower()}.png", 96, 96)
        
        anim_mgr = AnimationManager()
        anim_mgr.add_animation("run", SpriteAnimation(frames[0:6], frame_duration=0.08, loop=True))
        # Jump is frame 6
        anim_mgr.add_animation("jump", SpriteAnimation([frames[6]], frame_duration=0.1, loop=False))
        # Slide is frame 7
        anim_mgr.add_animation("slide", SpriteAnimation([frames[7]], frame_duration=0.1, loop=False))
        # Jetpack is frame 8
        anim_mgr.add_animation("jetpack", SpriteAnimation([frames[8]], frame_duration=0.1, loop=True))
        # Hoverboard/surf is frame 9
        anim_mgr.add_animation("surf", SpriteAnimation([frames[9]], frame_duration=0.1, loop=True))
        
        anim_mgr.set_state("run")
        return anim_mgr

    # --- PROCEDURAL ASSET DRAWING AND EXPORT MATH ---

    def generate_character_sheet(self, char_name: str, config: dict, path: str):
        """Draws and compiles a 10-frame sprite sheet (96x96 per frame) for running/action states."""
        sheet_w = 96 * 10
        sheet_h = 96
        sheet_surf = pygame.Surface((sheet_w, sheet_h), pygame.SRCALPHA)

        primary = config["primary_color"]
        accent = config["accent_color"]
        pants = config["pants_color"]
        hair = config["hair_color"]

        # Frames: 0..5 (Run), 6 (Jump), 7 (Slide), 8 (Jetpack), 9 (Hoverboard)
        for frame in range(10):
            frame_surf = pygame.Surface((96, 96), pygame.SRCALPHA)
            cx, cy = 48, 80
            
            # Setup angles based on frame type
            if frame < 6: # Run cycle oscillations
                theta = (frame / 6.0) * 2.0 * math.pi
                l_leg = math.sin(theta) * 35.0
                r_leg = -math.sin(theta) * 35.0
                l_arm = -math.sin(theta) * 30.0
                r_arm = math.sin(theta) * 30.0
                bob = abs(math.sin(theta * 2.0)) * 3.5 - 2.0
                crouch = 1.0
                tilt = 0.0
            elif frame == 6: # Jump
                l_leg, r_leg = 30.0, -20.0
                l_arm, r_arm = -110.0, -110.0
                bob = -3.0
                crouch = 1.0
                tilt = 0.0
            elif frame == 7: # Slide
                l_leg, r_leg = 75.0, 75.0
                l_arm, r_arm = 80.0, 80.0
                bob = 6.0
                crouch = 0.55
                tilt = 0.0
            elif frame == 8: # Jetpack
                l_leg = 12.0 * math.sin(1.5)
                r_leg = -12.0 * math.sin(1.5)
                l_arm, r_arm = -90.0, -90.0
                bob = 2.0
                crouch = 1.0
                tilt = 4.0
            else: # Hoverboard
                l_leg, r_leg = 35.0, 15.0
                l_arm, r_arm = 50.0, -45.0
                bob = 3.0
                crouch = 1.0
                tilt = -16.0

            # Render humanoid geometry onto frame surface
            t_rad = math.radians(tilt)
            s_y = cy - int(54 * crouch)
            h_y = cy - int(18 * crouch)
            head_y = cy - int(66 * crouch) + int(bob * crouch)
            head_x = cx + int(math.sin(t_rad) * 6)

            # Torso
            torso_w = int(24 * crouch)
            torso_h = int(36 * crouch)
            torso_surf = pygame.Surface((torso_w, torso_h), pygame.SRCALPHA)
            pygame.draw.rect(torso_surf, primary, (0, 0, torso_w, torso_h), border_radius=int(6*crouch))
            pygame.draw.rect(torso_surf, accent, (int(torso_w*0.3), 0, int(torso_w*0.4), torso_h), border_radius=int(3*crouch))
            if tilt != 0.0:
                torso_surf = pygame.transform.rotate(torso_surf, tilt)
                frame_surf.blit(torso_surf, (cx - torso_surf.get_width()//2, cy - int(56*crouch) - (torso_surf.get_height() - torso_h)//2))
            else:
                frame_surf.blit(torso_surf, (cx - torso_w//2, cy - int(54*crouch)))

            # Legs
            leg_len = int(18 * crouch)
            # Left Leg
            la = math.radians(l_leg)
            lf_x = cx - 6 + math.sin(la + t_rad) * leg_len
            lf_y = h_y + math.cos(la + t_rad) * leg_len
            pygame.draw.line(frame_surf, pants, (cx - 6, h_y), (lf_x, lf_y), 6)
            pygame.draw.circle(frame_surf, accent, (int(lf_x), int(lf_y)), 4)
            # Right Leg
            ra = math.radians(r_leg)
            rf_x = cx + 6 + math.sin(ra + t_rad) * leg_len
            rf_y = h_y + math.cos(ra + t_rad) * leg_len
            pygame.draw.line(frame_surf, pants, (cx + 6, h_y), (rf_x, rf_y), 6)
            pygame.draw.circle(frame_surf, accent, (int(rf_x), int(rf_y)), 4)

            # Arms
            arm_len = int(16 * crouch)
            # Left Arm
            laa = math.radians(l_arm)
            lh_x = cx - 11 + math.sin(laa + t_rad) * arm_len
            lh_y = s_y + math.cos(laa + t_rad) * arm_len
            pygame.draw.line(frame_surf, primary, (cx - 10, s_y), (lh_x, lh_y), 4)
            pygame.draw.circle(frame_surf, (255, 218, 185), (int(lh_x), int(lh_y)), 3)
            # Right Arm (holding spray can!)
            raa = math.radians(r_arm)
            rh_x = cx + 11 + math.sin(raa + t_rad) * arm_len
            rh_y = s_y + math.cos(raa + t_rad) * arm_len
            pygame.draw.line(frame_surf, primary, (cx + 10, s_y), (rh_x, rh_y), 4)
            pygame.draw.circle(frame_surf, (255, 218, 185), (int(rh_x), int(rh_y)), 3)
            
            # Spray can
            if char_name == "Jake":
                pygame.draw.rect(frame_surf, (220, 20, 20), (rh_x - 2, rh_y - 4, 4, 8), border_radius=1)
                pygame.draw.circle(frame_surf, (220, 220, 220), (int(rh_x), int(rh_y - 5)), 1)

            # Head
            head_rad = int(10 * crouch)
            pygame.draw.circle(frame_surf, (255, 218, 185), (head_x, head_y), head_rad)
            pygame.draw.circle(frame_surf, hair, (head_x, head_y - int(head_rad*0.7)), int(head_rad * 0.95))
            
            if char_name == "Spike": # Mohawk
                for offset in [-4, 0, 4]:
                    pygame.draw.polygon(frame_surf, hair, [(head_x + offset, head_y - head_rad), (head_x + offset - 2, head_y - head_rad - 8), (head_x + offset + 2, head_y - head_rad)])
            elif char_name == "Tricky": # Bandana
                pygame.draw.rect(frame_surf, accent, (head_x - head_rad, head_y - head_rad - 1, head_rad*2, head_rad//2), border_radius=1)

            # Blit frame onto sheet
            sheet_surf.blit(frame_surf, (frame * 96, 0))

        pygame.image.save(sheet_surf, path)

    def generate_coin_sheet(self, path: str):
        """Draws an 8-frame spinning coin sheet (64x64 per frame)."""
        sheet_w = 64 * 8
        sheet_surf = pygame.Surface((sheet_w, 64), pygame.SRCALPHA)
        
        for frame in range(8):
            frame_surf = pygame.Surface((64, 64), pygame.SRCALPHA)
            angle = (frame / 8.0) * math.pi
            spin_w = int(22 * abs(math.cos(angle)))
            spin_w = max(1, spin_w)
            
            # Draw spinning ellipse
            pygame.draw.ellipse(frame_surf, (218, 165, 32), (32 - spin_w, 32 - 22, spin_w * 2, 44))
            pygame.draw.ellipse(frame_surf, (255, 215, 0), (32 - int(spin_w*0.8), 32 - 18, int(spin_w*1.6), 36))
            # Center detail
            sym_w = max(1, int(spin_w * 0.35))
            pygame.draw.ellipse(frame_surf, (255, 255, 160), (32 - sym_w, 32 - 8, sym_w * 2, 16))
            
            sheet_surf.blit(frame_surf, (frame * 64, 0))
            
        pygame.image.save(sheet_surf, path)

    def generate_obstacle_asset(self, otype: str, size: Tuple[int, int], path: str):
        """Draws barriers, trains, or gantries cartoon sprites."""
        if os.path.exists(path):
            return
            
        surf = pygame.Surface(size, pygame.SRCALPHA)
        w, h = size
        
        if otype == "barrier_low":
            # Sturdy metal support posts in dark grey
            pygame.draw.rect(surf, (50, 50, 55), (w//4 - 3, h//2, 6, h//2))
            pygame.draw.rect(surf, (50, 50, 55), (3*w//4 - 3, h//2, 6, h//2))
            # Support base feet
            pygame.draw.rect(surf, (30, 30, 35), (w//4 - 12, h - 6, 24, 6), border_radius=2)
            pygame.draw.rect(surf, (30, 30, 35), (3*w//4 - 12, h - 6, 24, 6), border_radius=2)
            
            # Bright yellow background for caution bar
            pygame.draw.rect(surf, (255, 225, 0), (2, h//4, w - 4, h//3), border_radius=3)
            # Outer warning red border
            pygame.draw.rect(surf, (220, 20, 20), (2, h//4, w - 4, h//3), 2, border_radius=3)
            
            # High-visibility black warning stripes
            for x in range(12, w - 12, 16):
                pygame.draw.polygon(surf, (15, 15, 15), [
                    (x, h//4 + 2), (x + 8, h//4 + 2), 
                    (x + 4, h//4 + h//3 - 2), (x - 4, h//4 + h//3 - 2)
                ])
        elif otype == "barrier_high":
            # Taller metal posts
            pygame.draw.rect(surf, (70, 70, 75), (w//6 - 4, h//4, 8, 3*h//4))
            pygame.draw.rect(surf, (70, 70, 75), (5*w//6 - 4, h//4, 8, 3*h//4))
            # Post bases
            pygame.draw.rect(surf, (40, 40, 45), (w//6 - 12, h - 8, 24, 8), border_radius=2)
            pygame.draw.rect(surf, (40, 40, 45), (5*w//6 - 12, h - 8, 24, 8), border_radius=2)
            
            # Thick overhead warning bar (Red and white stripes)
            pygame.draw.rect(surf, (255, 255, 255), (4, h//4, w - 8, 24), border_radius=4)
            # Red warning stripes
            for x in range(8, w - 16, 24):
                pygame.draw.polygon(surf, (220, 20, 20), [
                    (x, h//4), (x + 12, h//4),
                    (x + 6, h//4 + 24), (x - 6, h//4 + 24)
                ])
            # Outer black frame around the bar
            pygame.draw.rect(surf, (20, 20, 20), (4, h//4, w - 8, 24), 2, border_radius=4)
        elif otype == "train":
            # Front of metallic locomotive engine
            pygame.draw.rect(surf, (40, 80, 140), (4, 4, w - 8, h - 8), border_radius=16) # blue body
            pygame.draw.rect(surf, (20, 20, 25), (12, 12, w - 24, h//3), border_radius=6) # windshield
            # Windshield glare
            pygame.draw.line(surf, (150, 180, 200), (22, 16), (w - 30, h//3 + 4), 3)
            # Grill
            pygame.draw.rect(surf, (20, 20, 25), (16, 2*h//3, w - 32, h//4), border_radius=4)
            # Headlights
            pygame.draw.circle(surf, (255, 255, 200), (w//4, 2*h//3 - 8), 10)
            pygame.draw.circle(surf, (255, 255, 255), (w//4, 2*h//3 - 8), 6)
            pygame.draw.circle(surf, (255, 255, 200), (3*w//4, 2*h//3 - 8), 10)
            pygame.draw.circle(surf, (255, 255, 255), (3*w//4, 2*h//3 - 8), 6)
        elif otype == "train_ramp":
            # Locomotive with warning-striped ramp face
            pygame.draw.rect(surf, (140, 60, 40), (4, 4, w - 8, h - 8), border_radius=16) # rust red body
            # Warning ramp lines (Yellow and black stripes for construction theme)
            for r_y in range(12, h - 20, 16):
                pygame.draw.polygon(surf, (255, 215, 0), [
                    (w//6, r_y), (5*w//6, r_y + 12), (5*w//6, r_y + 24), (w//6, r_y + 12)
                ])
                pygame.draw.polygon(surf, (20, 20, 20), [
                    (w//6, r_y + 6), (5*w//6, r_y + 18), (5*w//6, r_y + 24), (w//6, r_y + 12)
                ])
            pygame.draw.rect(surf, (20, 20, 25), (16, 2*h//3 + 8, w - 32, h//5), border_radius=3)
        elif otype == "gantry":
            # Overhead steel arch gantry
            pygame.draw.line(surf, (80, 80, 85), (20, h), (20, h//6), 12)
            pygame.draw.line(surf, (80, 80, 85), (w - 20, h), (w - 20, h//6), 12)
            pygame.draw.line(surf, (80, 80, 85), (20, h//6), (w - 20, h//6), 16)
            # Black-and-yellow warning stripes
            for x in range(40, w - 40, 24):
                pygame.draw.polygon(surf, (255, 215, 0), [
                    (x, h//6 - 8), (x + 10, h//6 - 8), (x + 6, h//6 + 8), (x - 4, h//6 + 8)
                ])
        elif otype == "wall_panel":
            # Concrete panel repeated side wall
            pygame.draw.rect(surf, (100, 100, 105), (0, 0, w, h))
            pygame.draw.rect(surf, (120, 120, 125), (4, 4, w - 8, h - 8), border_radius=4)
            # Join marks
            pygame.draw.line(surf, (50, 50, 55), (0, h//2), (w, h//2), 3)
            # Bolt circles
            for bx in [12, w - 12]:
                for by in [12, h//2 - 12, h//2 + 12, h - 12]:
                    pygame.draw.circle(surf, (40, 40, 45), (bx, by), 4)
        elif otype == "tie":
            # Wooden railway tie sleeper
            pygame.draw.rect(surf, (58, 38, 25), (0, 0, w, h), border_radius=2)
            # Grain lines
            pygame.draw.line(surf, (30, 20, 10), (12, h//2), (w - 12, h//2), 2)
            # Metal spikes
            pygame.draw.rect(surf, (180, 180, 185), (w//4 - 5, 2, 10, h - 4))
            pygame.draw.rect(surf, (180, 180, 185), (3*w//4 - 5, 2, 10, h - 4))
            
        pygame.image.save(surf, path)

    def generate_powerup_sprite(self, name: str, path: str):
        """Draws icon for magnet, sneakers, jetpack, shield, multiplier, or board."""
        surf = pygame.Surface((64, 64), pygame.SRCALPHA)
        color = POWERUP_COLORS.get(name, (255, 255, 255))
        
        # Soft outer glow
        pygame.draw.circle(surf, (color[0], color[1], color[2], 50), (32, 32), 30)
        
        if name == "magnet":
            # Red/silver horseshoe magnet
            pygame.draw.circle(surf, (220, 20, 20), (32, 32), 18, width=7)
            pygame.draw.rect(surf, (0, 0, 0, 0), (10, 8, 44, 20)) # clip top
            pygame.draw.rect(surf, (200, 200, 200), (10, 24, 7, 6))
            pygame.draw.rect(surf, (200, 200, 200), (47, 24, 7, 6))
        elif name == "shield":
            # Blue protection crest
            pts = [(32, 12), (48, 18), (44, 38), (32, 50), (20, 38), (16, 18)]
            pygame.draw.polygon(surf, (30, 144, 255), pts)
            pts_i = [(32, 18), (42, 22), (39, 35), (32, 44), (25, 35), (22, 22)]
            pygame.draw.polygon(surf, (255, 215, 0), pts_i)
        elif name == "double_coin":
            # 2x Multiplier star
            pygame.draw.circle(surf, (255, 215, 0), (32, 32), 18)
            font = pygame.font.SysFont("Impact", 18)
            lbl = font.render("2x", True, (40, 20, 0))
            surf.blit(lbl, (32 - lbl.get_width()//2, 32 - lbl.get_height()//2 - 1))
        elif name == "hoverboard":
            # Pink board logo
            pygame.draw.ellipse(surf, (255, 20, 147), (12, 24, 40, 16))
            pygame.draw.ellipse(surf, (255, 255, 255), (18, 27, 28, 10), 1)
        elif name == "sneakers":
            # Yellow winged boot
            pygame.draw.ellipse(surf, (255, 255, 0), (20, 24, 28, 16))
            pygame.draw.rect(surf, (255, 255, 0), (28, 14, 12, 18))
            # Wing
            pygame.draw.polygon(surf, (255, 255, 255), [(20, 24), (8, 16), (14, 32)])
        elif name == "jetpack":
            # Silver thruster pack
            pygame.draw.rect(surf, (150, 150, 160), (20, 16, 24, 32), border_radius=4)
            pygame.draw.circle(surf, (220, 20, 20), (32, 24), 6)
            pygame.draw.rect(surf, (220, 20, 20), (22, 44, 6, 6))
            pygame.draw.rect(surf, (220, 20, 20), (36, 44, 6, 6))
            
        pygame.image.save(surf, path)

    def generate_sky_background(self, path: str):
        """Draws sky gradient canvas (1280x250)."""
        surf = pygame.Surface((1280, 250))
        for y in range(250):
            # Gradient blue to light blue
            t = y / 250.0
            r = int(110 + (25 - 110) * t)
            g = int(180 + (130 - 180) * t)
            b = int(240 + (220 - 240) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (1280, y))
            
        # Draw nice soft cartoon clouds
        for _ in range(5):
            cx = random.randint(50, 1200)
            cy = random.randint(20, 150)
            r = random.randint(25, 45)
            c_surf = pygame.Surface((r*4, r*2), pygame.SRCALPHA)
            pygame.draw.ellipse(c_surf, (255, 255, 255, 120), (0, r//2, r*4, r*1.5))
            pygame.draw.circle(c_surf, (255, 255, 255, 120), (r*2, r), r)
            surf.blit(c_surf, (cx, cy))
            
        pygame.image.save(surf, path)

    def generate_city_background(self, path: str):
        """Draws skyline silhouette layer (1280x150)."""
        surf = pygame.Surface((1280, 150), pygame.SRCALPHA)
        # Draw dark building polygons
        x = 0
        while x < 1300:
            bw = random.randint(60, 140)
            bh = random.randint(40, 130)
            # Muted blue-grey city color
            pygame.draw.rect(surf, (45, 55, 75), (x, 150 - bh, bw, bh))
            # Little yellow window dots
            if bh > 60:
                for wx in range(x + 10, x + bw - 10, 20):
                    for wy in range(150 - bh + 15, 140, 30):
                        if random.random() < 0.35:
                            pygame.draw.rect(surf, (255, 240, 150), (wx, wy, 4, 6))
            x += bw - random.randint(10, 25)
            
        pygame.image.save(surf, path)

    def generate_hoverboard_attachment(self, path: str):
        """Draws top-down pink hoverboard sprite (96x24) for active surfing overlay."""
        surf = pygame.Surface((96, 24), pygame.SRCALPHA)
        pink = POWERUP_COLORS["hoverboard"]
        pygame.draw.ellipse(surf, pink, (0, 0, 96, 24))
        pygame.draw.ellipse(surf, (255, 255, 255), (12, 4, 72, 16), 2)
        pygame.draw.circle(surf, (0, 255, 255), (16, 12), 4) # blue engine cap
        pygame.draw.circle(surf, (0, 255, 255), (80, 12), 4)
        pygame.image.save(surf, path)

    def generate_jetpack_attachment(self, path: str):
        """Draws active jetpack backpack sprite (32x48)."""
        surf = pygame.Surface((32, 48), pygame.SRCALPHA)
        # Canisters
        pygame.draw.rect(surf, (160, 160, 170), (2, 4, 12, 40), border_radius=3)
        pygame.draw.rect(surf, (160, 160, 170), (18, 4, 12, 40), border_radius=3)
        # Connector straps
        pygame.draw.line(surf, (40, 40, 40), (2, 14), (30, 14), 4)
        pygame.draw.line(surf, (40, 40, 40), (2, 34), (30, 34), 4)
        # Red caps
        pygame.draw.rect(surf, (220, 20, 20), (3, 0, 10, 4), border_radius=1)
        pygame.draw.rect(surf, (220, 20, 20), (19, 0, 10, 4), border_radius=1)
        pygame.image.save(surf, path)

    def generate_inspector_silhouette(self, path: str):
        """Draws a solid dark silhouette profile of the Inspector running."""
        surf = pygame.Surface((128, 128), pygame.SRCALPHA)
        col = (25, 25, 30) # Dark silhouette color
        # Cap
        pygame.draw.circle(surf, col, (64, 30), 20)
        pygame.draw.rect(surf, col, (40, 26, 44, 8), border_radius=2) # visor
        # Torso (big bulk)
        pygame.draw.ellipse(surf, col, (34, 45, 60, 75))
        # Extended arm
        pygame.draw.polygon(surf, col, [(75, 60), (115, 66), (110, 76), (75, 74)])
        pygame.draw.circle(surf, col, (115, 71), 7)
        # Back arm swing
        pygame.draw.line(surf, col, (38, 60), (15, 80), 10)
        # Feet sways
        pygame.draw.line(surf, col, (48, 115), (38, 128), 12)
        pygame.draw.line(surf, col, (72, 115), (82, 128), 12)
        pygame.image.save(surf, path)

    def generate_dog_silhouette(self, path: str):
        """Draws solid dark silhouette profile of the chasing Bulldog."""
        surf = pygame.Surface((64, 64), pygame.SRCALPHA)
        col = (30, 30, 35)
        # Body
        pygame.draw.ellipse(surf, col, (14, 20, 36, 26))
        # Head
        pygame.draw.circle(surf, col, (18, 22), 12)
        # Ears
        pygame.draw.polygon(surf, col, [(10, 12), (18, 12), (14, 2)])
        # Legs
        pygame.draw.line(surf, col, (20, 42), (15, 60), 6)
        pygame.draw.line(surf, col, (40, 42), (45, 60), 6)
        pygame.image.save(surf, path)

    def generate_arrest_silhouette(self, path: str):
        """Draws solid large catch silhouette profile (640x360)."""
        surf = pygame.Surface((640, 360), pygame.SRCALPHA)
        col = (20, 20, 25)
        # Left Inspector shape
        pygame.draw.circle(surf, col, (220, 120), 45) # head
        pygame.draw.polygon(surf, col, [(170, 115), (270, 115), (260, 128), (180, 128)]) # cap peak
        pygame.draw.ellipse(surf, col, (140, 150, 160, 220)) # torso
        # Grabbing arm
        pygame.draw.polygon(surf, col, [(250, 180), (370, 180), (370, 210), (250, 210)])
        
        # Right Jake shape
        pygame.draw.circle(surf, col, (410, 210), 38) # head slumped
        pygame.draw.ellipse(surf, col, (360, 240, 100, 130)) # torso
        # Grab hand overlap
        pygame.draw.circle(surf, col, (370, 195), 18)
        pygame.image.save(surf, path)
