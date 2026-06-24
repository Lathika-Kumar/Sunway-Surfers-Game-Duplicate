import pygame
import sys
import math
import random
from settings import (
    DEFAULT_WIDTH, DEFAULT_HEIGHT, FOV, Z_MAX, HORIZON_Y_FRAC, BOTTOM_Y_FRAC,
    MAX_LANE_OFFSET_FRAC, FOG_START_Z, CHARACTERS, POWERUP_COLORS,
    SKY_DAY, SKY_SUNSET, SKY_NIGHT, SKY_DAWN,
    GROUND_DAY, GROUND_SUNSET, GROUND_NIGHT, GROUND_DAWN,
    TRACK_DAY, TRACK_SUNSET, TRACK_NIGHT, TRACK_DAWN,
    FOG_COLOR_DAY, FOG_COLOR_SUNSET, FOG_COLOR_NIGHT, FOG_COLOR_DAWN,
    PARTICLE_POOL_SIZE, STUMBLE_INSPECTOR_DURATION, WeatherType
)
from assets import AssetCache





class SceneryProp:
    """Scenery elements placed on sides of lanes (trees, light poles, buildings)."""
    def __init__(self, side: float, z: float, prop_type: str):
        self.side = side # negative (left side of track), positive (right side)
        self.z = z
        self.type = prop_type # "tree", "pole", "building"
        self.height = random.uniform(4.0, 8.0) if prop_type == "tree" else (20.0 if prop_type == "building" else 5.0)
        self.width = random.uniform(2.0, 4.0) if prop_type == "tree" else (8.0 if prop_type == "building" else 0.4)
        self.color = (34, 100, 34) if prop_type == "tree" else (100, 100, 110)
        self.is_active = True

    def update(self, dt: float, game_speed: float):
        self.z -= game_speed * dt
        if self.z < -5.0:
            self.z = Z_MAX # Recycle far away
            self.height = random.uniform(4.0, 8.0) if self.type == "tree" else (20.0 if self.type == "building" else 5.0)


class Renderer:
    """Handles 3D coordinate projection, day/night transitions, environmental sprites, particles, and HUD."""
    
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.screen_width = screen.get_width()
        self.screen_height = screen.get_height()
        
        # Camera screen shake and dynamic height follow
        self.shake_timer = 0.0
        self.shake_amplitude = 0.0
        self.camera_y = 0.0  # Moves up/down to follow player jump/jetpack height
        
        # Environment cycles
        self.clouds = [{"x": random.randint(0, 1280), "y": random.randint(20, 150), "speed": random.uniform(5.0, 15.0), "size": random.randint(30, 70)} for _ in range(8)]
        self.stars = [{"x": random.randint(0, 1920), "y": random.randint(0, 240), "brightness": random.uniform(0.3, 1.0)} for _ in range(60)]
        self.scenery_props = []
        self._init_scenery()
        
        # Sleepers/Ties along the rails
        self.track_ties_z = [float(i * 3) for i in range(int(Z_MAX / 3) + 1)]
        
        # Overhead steel hazard arches
        self.gantry_arches_z = [25.0, 50.0, 75.0, 100.0]
        
        # Scrolling Graffiti tags data structure
        self.graffiti_list = []
        self._init_graffiti()
        


    def _init_scenery(self):
        """Creates initial scenery props along the left and right fields (outside the side walls)."""
        for z in range(10, int(Z_MAX), 10):
            # Left side
            self.scenery_props.append(SceneryProp(side=-3.5 - random.uniform(0.2, 1.5), z=float(z), prop_type=random.choice(["tree", "pole", "building"])))
            # Right side
            self.scenery_props.append(SceneryProp(side=3.5 + random.uniform(0.2, 1.5), z=float(z + 5), prop_type=random.choice(["tree", "pole", "building"])))

    def _init_graffiti(self):
        """Generates static graffiti blocks that scroll along the side walls."""
        for i in range(8):
            self.graffiti_list.append({
                "side": random.choice(["left", "right"]),
                "z_start": float(i * 12 + 10),
                "width": random.uniform(3.5, 6.0),
                "height_min": random.uniform(0.5, 1.0),
                "height_max": random.uniform(1.7, 2.5),
                "color": random.choice([
                    (255, 20, 147),   # Bright pink
                    (0, 191, 255),   # Neon sky blue
                    (255, 140, 0),    # Bright orange
                    (57, 255, 20),    # Lime green
                    (224, 86, 253)    # Bright purple
                ])
            })

    def handle_resize(self, width: int, height: int):
        self.screen_width = width
        self.screen_height = height

    def trigger_screen_shake(self, amplitude: float, duration: float):
        self.shake_amplitude = amplitude
        self.shake_timer = duration

    def create_alpha_surface(self, width, height):
        if width > 0 and height > 0:
            try:
                return pygame.Surface((int(width), int(height)), pygame.SRCALPHA)
            except Exception:
                return None
        return None

    def blit_with_outline(self, surface, pos, outline_color=(0, 0, 0), width=2):
        """Blits a transparent surface onto the screen with a high-contrast outline."""
        if not surface:
            return
        try:
            mask = pygame.mask.from_surface(surface)
            silhouette = mask.to_surface(setcolor=outline_color, unsetcolor=(0, 0, 0, 0))
            for dx, dy in [(-width, 0), (width, 0), (0, -width), (0, width),
                           (-width, -width), (width, -width), (-width, width), (width, width)]:
                self.screen.blit(silhouette, (pos[0] + dx, pos[1] + dy))
        except Exception:
            pass
        self.screen.blit(surface, pos)


    def update_environment(self, dt: float, game_speed: float, player_y_offset: float = 0.0):
        """Animates clouds and scrolls scenery/scenery props."""
        # 1. Update camera Y target follow
        target_camera_y = player_y_offset * 0.46
        self.camera_y += (target_camera_y - self.camera_y) * 4.5 * dt
        
        # 2. Update clouds
        for cloud in self.clouds:
            cloud["x"] += cloud["speed"] * dt
            if cloud["x"] > self.screen_width + 100:
                cloud["x"] = -100
                cloud["y"] = random.randint(20, 150)
                
        # 3. Update scenery props
        for prop in self.scenery_props:
            prop.update(dt, game_speed)
            
        # 4. Update track sleepers
        for i in range(len(self.track_ties_z)):
            self.track_ties_z[i] -= game_speed * dt
            if self.track_ties_z[i] < 0.0:
                self.track_ties_z[i] = Z_MAX
                
        # 5. Update overhead steel gantry arches
        for i in range(len(self.gantry_arches_z)):
            self.gantry_arches_z[i] -= game_speed * dt
            if self.gantry_arches_z[i] < -5.0:
                self.gantry_arches_z[i] = Z_MAX

        # 6. Update graffiti tags
        for graf in self.graffiti_list:
            graf["z_start"] -= game_speed * dt
            if graf["z_start"] < -12.0:
                graf["z_start"] = Z_MAX + random.uniform(0.0, 15.0)
                graf["side"] = random.choice(["left", "right"])
                graf["width"] = random.uniform(3.5, 6.0)
                graf["height_min"] = random.uniform(0.5, 1.0)
                graf["height_max"] = random.uniform(1.7, 2.5)
                graf["color"] = random.choice([(255, 20, 147), (0, 191, 255), (255, 140, 0), (57, 255, 20), (224, 86, 253)])
                
        # 7. Tick down shake
        if self.shake_timer > 0.0:
            self.shake_timer -= dt



    def project(self, lane: float, z: float, y_offset: float = 0.0):
        """Transforms 3D world coordinates (lane, z, y_offset) to 2D screen space, offset by camera altitude."""
        z_safe = max(0.1, z)
        p = FOV / (z_safe + FOV)
        
        horizon_y = self.screen_height * HORIZON_Y_FRAC
        bottom_y = self.screen_height * BOTTOM_Y_FRAC
        max_lane_offset = self.screen_width * MAX_LANE_OFFSET_FRAC
        
        screen_x = self.screen_width / 2.0 + lane * p * max_lane_offset
        screen_y = horizon_y + (bottom_y - horizon_y) * p - ((y_offset - self.camera_y) * p * (self.screen_height * 0.48))
        
        # Apply camera shake
        if self.shake_timer > 0.0:
            screen_x += random.uniform(-self.shake_amplitude, self.shake_amplitude)
            screen_y += random.uniform(-self.shake_amplitude, self.shake_amplitude)
            
        return int(screen_x), int(screen_y), p

    def lerp_color(self, c1, c2, t):
        t = max(0.0, min(1.0, t))
        return (
            int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t)
        )

    def get_current_colors(self, theme_progress: float):
        p = theme_progress % 4.0
        if p < 1.0:
            t = p
            sky = self.lerp_color(SKY_DAY, SKY_SUNSET, t)
            ground = self.lerp_color(GROUND_DAY, GROUND_SUNSET, t)
            track = self.lerp_color(TRACK_DAY, TRACK_SUNSET, t)
            fog = self.lerp_color(FOG_COLOR_DAY, FOG_COLOR_SUNSET, t)
        elif p < 2.0:
            t = p - 1.0
            sky = self.lerp_color(SKY_SUNSET, SKY_NIGHT, t)
            ground = self.lerp_color(GROUND_SUNSET, GROUND_NIGHT, t)
            track = self.lerp_color(TRACK_SUNSET, TRACK_NIGHT, t)
            fog = self.lerp_color(FOG_COLOR_SUNSET, FOG_COLOR_NIGHT, t)
        elif p < 3.0:
            t = p - 2.0
            sky = self.lerp_color(SKY_NIGHT, SKY_DAWN, t)
            ground = self.lerp_color(GROUND_NIGHT, GROUND_DAWN, t)
            track = self.lerp_color(TRACK_NIGHT, TRACK_DAWN, t)
            fog = self.lerp_color(FOG_COLOR_NIGHT, FOG_COLOR_DAWN, t)
        else:
            t = p - 3.0
            sky = self.lerp_color(SKY_DAWN, SKY_DAY, t)
            ground = self.lerp_color(GROUND_DAWN, GROUND_DAY, t)
            track = self.lerp_color(TRACK_DAWN, TRACK_DAY, t)
            fog = self.lerp_color(FOG_COLOR_DAWN, FOG_COLOR_DAY, t)
            
        return sky, ground, track, fog

    def draw_scene(self, theme_progress: float, player, obstacles, coins, powerups, particle_manager, game_speed: float, 
                   active_weather = None, lightning_flash: bool = False, transition_alpha: int = 0, player_trail: list = None):
        """Draws the entire graphics buffer."""
        sky_color, ground_color, track_color, fog_color = self.get_current_colors(theme_progress)
        
        # Weather Override Colors
        if active_weather == WeatherType.NIGHT:
            sky_color = SKY_NIGHT
            ground_color = GROUND_NIGHT
            track_color = TRACK_NIGHT
            fog_color = FOG_COLOR_NIGHT
        elif active_weather == WeatherType.STORM:
            sky_color = (35, 35, 45)
            ground_color = self.lerp_color(ground_color, (12, 12, 18), 0.55)
            track_color = self.lerp_color(track_color, (18, 18, 22), 0.55)
            fog_color = (25, 25, 32)
        elif active_weather == WeatherType.RAIN:
            sky_color = self.lerp_color(sky_color, (70, 80, 95), 0.4)
            ground_color = self.lerp_color(ground_color, (20, 30, 20), 0.25)
            track_color = self.lerp_color(track_color, (50, 50, 55), 0.25)
            fog_color = self.lerp_color(fog_color, (90, 100, 115), 0.3)
        elif active_weather == WeatherType.FOG:
            sky_color = self.lerp_color(sky_color, (180, 190, 200), 0.6)
            ground_color = self.lerp_color(ground_color, (50, 60, 50), 0.3)
            track_color = self.lerp_color(track_color, (80, 80, 85), 0.3)
            fog_color = (195, 205, 215)

        horizon_y = int(self.screen_height * HORIZON_Y_FRAC)
        p_mod = theme_progress % 4.0

        # 1. Sky Background Sprite
        try:
            sky_img = AssetCache.get_instance().load_texture("bg_sky.png")
            scaled_sky = pygame.transform.smoothscale(sky_img, (self.screen_width, horizon_y))
            self.screen.blit(scaled_sky, (0, 0))
        except Exception:
            self.screen.fill(sky_color)
        
        # 2. Celestial bodies (Moon, Stars, Sun)
        if 1.0 <= p_mod < 3.0:
            # Moon
            moon_color = (240, 240, 255)
            glow_surf = pygame.Surface((100, 100), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (255, 255, 255, 25), (50, 50), 45)
            pygame.draw.circle(glow_surf, (255, 255, 255, 60), (50, 50), 30)
            self.screen.blit(glow_surf, (self.screen_width - 250, 40))
            pygame.draw.circle(self.screen, moon_color, (self.screen_width - 200, 90), 22)
            pygame.draw.circle(self.screen, sky_color, (self.screen_width - 190, 85), 18)
            
            # Stars
            for star in self.stars:
                brightness = int(star["brightness"] * 255 * (0.7 + 0.3 * math.sin(pygame.time.get_ticks() * 0.005 + star["x"])))
                color = (brightness, brightness, brightness)
                pygame.draw.circle(self.screen, color, (star["x"] % self.screen_width, star["y"]), 1)
        elif 0.0 <= p_mod < 1.5:
            # Sun
            sun_color = (255, 220, 100) if p_mod < 0.6 else (255, 120, 50)
            sun_y = int(horizon_y - 20 + (p_mod * 80))
            glow_radius = 80
            glow_surf = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (255, 200, 100, 15), (glow_radius, glow_radius), glow_radius)
            pygame.draw.circle(glow_surf, (255, 150, 100, 35), (glow_radius, glow_radius), 50)
            self.screen.blit(glow_surf, (180 - glow_radius, sun_y - glow_radius))
            pygame.draw.circle(self.screen, sun_color, (180, sun_y), 32)

        # 3. City Background Sprite (Parallax scrolling)
        try:
            city_img = AssetCache.get_instance().load_texture("bg_city.png")
            city_h = int(150 * (self.screen_height / 720.0))
            city_w = int(1280 * (self.screen_height / 720.0))
            # Scroll city background based on time/speed as distance tracker
            simulated_dist = pygame.time.get_ticks() * 0.001 * game_speed
            city_scroll = int(simulated_dist * 3.5) % city_w
            scaled_city = pygame.transform.smoothscale(city_img, (city_w, city_h))
            city_y = horizon_y - city_h
            self.screen.blit(scaled_city, (-city_scroll, city_y))
            if city_scroll > 0:
                self.screen.blit(scaled_city, (city_w - city_scroll, city_y))
        except Exception:
            pass # Fall back to empty skyline

        # 4. Sky dynamic color tint overlay
        tint_surf = pygame.Surface((self.screen_width, horizon_y), pygame.SRCALPHA)
        tint_surf.fill((sky_color[0], sky_color[1], sky_color[2], 130))
        self.screen.blit(tint_surf, (0, 0))

        # 5. Ground
        pygame.draw.rect(self.screen, ground_color, (0, horizon_y, self.screen_width, self.screen_height - horizon_y))
        
        # 6. Ballast Bed
        x_bl, y_bl, _ = self.project(-1.7, 0.1)
        x_br, y_br, _ = self.project(1.7, 0.1)
        x_tl, y_tl, _ = self.project(-1.7, Z_MAX)
        x_tr, y_tr, _ = self.project(1.7, Z_MAX)
        pygame.draw.polygon(self.screen, (55, 55, 58), [(x_bl, y_bl), (x_br, y_br), (x_tr, y_tr), (x_tl, y_tl)])

        # 7. Scenery Props (outside concrete walls)
        for prop in self.scenery_props:
            px, py, scale = self.project(prop.side, prop.z)
            if scale < 0.02:
                continue
            w = int(prop.width * scale * (self.screen_width * 0.1))
            h = int(prop.height * scale * (self.screen_height * 0.25))
            if px + w < 0 or px - w > self.screen_width:
                continue
            if prop.type == "tree":
                trunk_w = max(1, int(w * 0.2))
                pygame.draw.rect(self.screen, (101, 67, 33), (px - trunk_w // 2, py - h, trunk_w, h))
                leaf_color = self.lerp_color((34, 139, 34), (10, 40, 10), (prop.z / Z_MAX) * 0.7)
                pygame.draw.circle(self.screen, leaf_color, (px, py - h), int(w * 0.5))
                pygame.draw.circle(self.screen, leaf_color, (px - int(w*0.25), py - int(h*0.85)), int(w * 0.38))
                pygame.draw.circle(self.screen, leaf_color, (px + int(w*0.25), py - int(h*0.85)), int(w * 0.38))
            elif prop.type == "building":
                b_color = self.lerp_color(prop.color, (5, 5, 15), (prop.z / Z_MAX) * 0.6)
                pygame.draw.rect(self.screen, b_color, (px - w // 2, py - h, w, h))
                if 1.2 <= p_mod < 2.8:
                    win_w = max(1, w // 5)
                    win_h = max(1, h // 8)
                    for r in range(2, 7, 2):
                        for c in range(1, 4):
                            wx = px - w//2 + c * (w//4) - win_w//2
                            wy = py - h + r * (h//8) - win_h//2
                            pygame.draw.rect(self.screen, (255, 240, 150), (wx, wy, win_w, win_h))
            else: # Light Pole
                pygame.draw.line(self.screen, (80, 80, 80), (px, py), (px, py - h), max(1, int(4 * scale)))
                pygame.draw.circle(self.screen, (220, 220, 220), (px, py - h), max(2, int(6 * scale)))
                if 1.0 <= p_mod < 3.0: # Light glow at night
                    glow_color = (255, 255, 180, 30)
                    g_surf = self.create_alpha_surface(w * 10, h * 0.8)
                    if g_surf:
                        pygame.draw.polygon(g_surf, glow_color, [(int(w*5), 0), (0, int(h*0.8)), (int(w*10), int(h*0.8))])
                        self.screen.blit(g_surf, (px - int(w*5), py - h))

        # 8. Concrete Side Wall Panels (repeating billboards in perspective)
        try:
            wall_panel_img = AssetCache.get_instance().load_texture("wall_panel.png")
            panel_spacing = 6.0
            z_offset = (pygame.time.get_ticks() * 0.001 * game_speed) % panel_spacing
            
            for i in range(int(Z_MAX / panel_spacing) + 2):
                z = Z_MAX - i * panel_spacing + z_offset
                if z < 0.1 or z > Z_MAX:
                    continue
                
                # Left Wall
                px_l, py_l, scale_l = self.project(-1.7, z, 0.0)
                if scale_l > 0.01:
                    ph = int(3.2 * scale_l * (self.screen_height * 0.48))
                    pw = ph // 2
                    if pw > 0 and ph > 0:
                        scaled_panel = pygame.transform.smoothscale(wall_panel_img, (pw, ph))
                        self.screen.blit(scaled_panel, (px_l - pw, py_l - ph))
                
                # Right Wall
                px_r, py_r, scale_r = self.project(1.7, z, 0.0)
                if scale_r > 0.01:
                    ph = int(3.2 * scale_r * (self.screen_height * 0.48))
                    pw = ph // 2
                    if pw > 0 and ph > 0:
                        scaled_panel = pygame.transform.smoothscale(wall_panel_img, (pw, ph))
                        self.screen.blit(scaled_panel, (px_r, py_r - ph))
        except Exception:
            # Fallback concrete polygon drawing if wall panel texture loading fails
            seg_len = 10.0
            z_offset_poly = (pygame.time.get_ticks() * 0.001 * game_speed) % seg_len
            wall_color = self.lerp_color(track_color, (20, 20, 25), 0.25)
            for idx in range(int(Z_MAX / seg_len) + 2):
                z1 = max(0.1, Z_MAX - idx * seg_len + z_offset_poly)
                z2 = max(0.1, z1 - seg_len)
                x1_b, y1_b, _ = self.project(-1.7, z1, 0.0)
                x1_t, y1_t, _ = self.project(-1.7, z1, 3.2)
                x2_b, y2_b, _ = self.project(-1.7, z2, 0.0)
                x2_t, y2_t, _ = self.project(-1.7, z2, 3.2)
                panel_col = self.lerp_color(wall_color, fog_color, (z2 / Z_MAX) * 0.8)
                pygame.draw.polygon(self.screen, panel_col, [(x1_b, y1_b), (x1_t, y1_t), (x2_t, y2_t), (x2_b, y2_b)])
                x1_rb, y1_rb, _ = self.project(1.7, z1, 0.0)
                x1_rt, y1_rt, _ = self.project(1.7, z1, 3.2)
                x2_rb, y2_rb, _ = self.project(1.7, z2, 0.0)
                x2_rt, y2_rt, _ = self.project(1.7, z2, 3.2)
                pygame.draw.polygon(self.screen, panel_col, [(x1_rb, y1_rb), (x1_rt, y1_rt), (x2_rt, y2_rt), (x2_rb, y2_rb)])

        # 9. Graffiti bubble tags drawn over wall panels
        for graf in self.graffiti_list:
            if graf["z_start"] < 0.1 or graf["z_start"] > Z_MAX:
                continue
            lane = -1.7 if graf["side"] == "left" else 1.7
            z1 = graf["z_start"]
            z2 = z1 + graf["width"]
            x1_b, y1_b, _ = self.project(lane, z1, graf["height_min"])
            x1_t, y1_t, _ = self.project(lane, z1, graf["height_max"])
            x2_b, y2_b, _ = self.project(lane, z2, graf["height_min"])
            x2_t, y2_t, _ = self.project(lane, z2, graf["height_max"])
            g_col = self.lerp_color(graf["color"], fog_color, (z1 / Z_MAX) * 0.75)
            pygame.draw.polygon(self.screen, g_col, [(x1_b, y1_b), (x1_t, y1_t), (x2_t, y2_t), (x2_b, y2_b)])
            pygame.draw.polygon(self.screen, (10, 10, 10), [(x1_b, y1_b), (x1_t, y1_t), (x2_t, y2_t), (x2_b, y2_b)], max(1, int(2 * (FOV / (z1 + FOV)))))

        # 10. Steel Rails & Sleepers (Ties)
        # Track lane dividers (concrete separator curbs)
        for offset in [-1.5, -0.5, 0.5, 1.5]:
            p1_x, p1_y, _ = self.project(offset, Z_MAX)
            p2_x, p2_y, _ = self.project(offset, 0.1)
            pygame.draw.line(self.screen, (40, 40, 45), (p1_x, p1_y), (p2_x, p2_y), 5)
            pygame.draw.line(self.screen, track_color, (p1_x, p1_y), (p2_x, p2_y), 2)

        try:
            tie_img = AssetCache.get_instance().load_texture("tie.png")
            for tie_z in self.track_ties_z:
                if tie_z < 0.1 or tie_z > Z_MAX:
                    continue
                x_l, y_l, _ = self.project(-1.6, tie_z)
                x_r, y_r, _ = self.project(1.6, tie_z)
                px, py, scale = self.project(0.0, tie_z, 0.0)
                tie_w = x_r - x_l
                tie_h = max(1, int(16 * scale * (self.screen_height / 720.0)))
                if tie_w > 0 and tie_h > 0:
                    scaled_tie = pygame.transform.smoothscale(tie_img, (tie_w, tie_h))
                    self.screen.blit(scaled_tie, (x_l, py - tie_h // 2))
        except Exception:
            for tie_z in self.track_ties_z:
                if tie_z < 0.1 or tie_z > Z_MAX:
                    continue
                x_l, y_l, _ = self.project(-1.5, tie_z)
                x_r, y_r, _ = self.project(1.5, tie_z)
                thickness = max(1, int(8.0 * (FOV / (tie_z + FOV))))
                pygame.draw.line(self.screen, (50, 30, 20), (x_l, y_l), (x_r, y_r), thickness)

        # Draw 3D-extruded shiny steel rails
        for lane in [-1.0, 0.0, 1.0]:
            for edge in [-0.4, 0.4]:
                # Rail base (ground level)
                p1_x, p1_y, _ = self.project(lane + edge, Z_MAX, 0.0)
                p2_x, p2_y, _ = self.project(lane + edge, 0.1, 0.0)
                # Rail head (slightly elevated)
                h1_x, h1_y, _ = self.project(lane + edge, Z_MAX, 0.08)
                h2_x, h2_y, _ = self.project(lane + edge, 0.1, 0.08)
                
                # Draw rail base in dark metal
                pygame.draw.line(self.screen, (40, 40, 45), (p1_x, p1_y), (p2_x, p2_y), 6)
                
                # Draw rail head reflecting the sky/time of day
                if active_weather == WeatherType.NIGHT:
                    rail_col = (110, 115, 140)
                elif active_weather == WeatherType.STORM:
                    rail_col = (85, 90, 105)
                else:
                    rail_col = self.lerp_color((245, 245, 255), sky_color, 0.35)
                pygame.draw.line(self.screen, rail_col, (h1_x, h1_y), (h2_x, h2_y), 2)

        # 10b. Overhead Catenary Power Cables
        for lane in [-1.0, 0.0, 1.0]:
            # contact wire (lower, straight at Y = 3.3)
            w1_x, w1_y, _ = self.project(lane, Z_MAX, 3.3)
            w2_x, w2_y, _ = self.project(lane, 0.1, 3.3)
            # messenger wire (higher, curves from Y=3.3 at far end to Y=3.6 near camera)
            w3_x, w3_y, _ = self.project(lane, Z_MAX, 3.3)
            w4_x, w4_y, _ = self.project(lane, 0.1, 3.6)
            
            wire_color = (60, 60, 65) if active_weather == WeatherType.NIGHT else (95, 90, 85)
            pygame.draw.line(self.screen, wire_color, (w1_x, w1_y), (w2_x, w2_y), 1)
            pygame.draw.line(self.screen, wire_color, (w3_x, w3_y), (w4_x, w4_y), 1)
            
            # Dropper vertical lines between contact and messenger wires
            for dz in range(12, int(Z_MAX), 16):
                d1_x, d1_y, _ = self.project(lane, dz, 3.3)
                d2_y = self.project(lane, dz, 3.3 + 0.3 * (dz / Z_MAX))[1]
                pygame.draw.line(self.screen, wire_color, (d1_x, d1_y), (d1_x, d2_y), 1)


        # 11. Overhead steel hazard arches (Gantry frame)
        try:
            gantry_img = AssetCache.get_instance().load_texture("gantry.png")
            for arch_z in self.gantry_arches_z:
                if arch_z < 0.1 or arch_z > Z_MAX:
                    continue
                px, py, scale = self.project(0.0, arch_z, 0.0)
                x1_b, _, _ = self.project(-1.7, arch_z)
                x2_b, _, _ = self.project(1.7, arch_z)
                arch_w = x2_b - x1_b
                arch_h = int(256 * scale * (self.screen_height / 720.0))
                if arch_w > 0 and arch_h > 0:
                    scaled_gantry = pygame.transform.smoothscale(gantry_img, (arch_w, arch_h))
                    self.screen.blit(scaled_gantry, (x1_b, py - arch_h))
                    
                    # Blinking signals
                    sig_x, sig_y, _ = self.project(0.0, arch_z, 2.8)
                    a_scale = scale
                    sig_w = max(2, int(10 * a_scale))
                    sig_h = max(2, int(22 * a_scale))
                    pygame.draw.rect(self.screen, (15, 15, 15), (sig_x - sig_w//2, sig_y - sig_h//2, sig_w, sig_h), border_radius=2)
                    light_y_off = int(5 * a_scale)
                    if (pygame.time.get_ticks() // 400) % 2 == 0:
                        pygame.draw.circle(self.screen, (10, 60, 10), (sig_x, sig_y - light_y_off), max(1, int(3*a_scale)))
                        pygame.draw.circle(self.screen, (57, 255, 20), (sig_x, sig_y + light_y_off), max(1, int(3*a_scale)))
                    else:
                        pygame.draw.circle(self.screen, (255, 0, 0), (sig_x, sig_y - light_y_off), max(1, int(3*a_scale)))
                        pygame.draw.circle(self.screen, (60, 10, 10), (sig_x, sig_y + light_y_off), max(1, int(3*a_scale)))
        except Exception:
            for arch_z in self.gantry_arches_z:
                if arch_z < 0.1 or arch_z > Z_MAX:
                    continue
                x1_b, y1_b, _ = self.project(-1.7, arch_z, 0.0)
                x1_t, y1_t, _ = self.project(-1.7, arch_z, 3.2)
                x2_b, y2_b, _ = self.project(1.7, arch_z, 0.0)
                x2_t, y2_t, _ = self.project(1.7, arch_z, 3.2)
                a_scale = FOV / (arch_z + FOV)
                thickness = max(1, int(7.0 * a_scale))
                pygame.draw.line(self.screen, (70, 70, 75), (x1_b, y1_b), (x1_t, y1_t), thickness)
                pygame.draw.line(self.screen, (70, 70, 75), (x2_b, y2_b), (x2_t, y2_t), thickness)
                pygame.draw.line(self.screen, (70, 70, 75), (x1_t, y1_t), (x2_t, y2_t), thickness + 2)
                num_stripes = 12
                for step in range(num_stripes):
                    f_frac = step / num_stripes
                    cx = x1_t + (x2_t - x1_t) * f_frac
                    cy = y1_t + (y2_t - y1_t) * f_frac
                    pygame.draw.line(self.screen, (255, 215, 0), (int(cx - 5*a_scale), int(cy - 4*a_scale)), (int(cx + 5*a_scale), int(cy + 4*a_scale)), max(1, int(3*a_scale)))
                sig_x, sig_y, _ = self.project(0.0, arch_z, 2.8)
                sig_w = max(2, int(10 * a_scale))
                sig_h = max(2, int(22 * a_scale))
                pygame.draw.rect(self.screen, (15, 15, 15), (sig_x - sig_w//2, sig_y - sig_h//2, sig_w, sig_h), border_radius=2)
                light_y_off = int(5 * a_scale)
                if (pygame.time.get_ticks() // 400) % 2 == 0:
                    pygame.draw.circle(self.screen, (10, 60, 10), (sig_x, sig_y - light_y_off), max(1, int(3*a_scale)))
                    pygame.draw.circle(self.screen, (57, 255, 20), (sig_x, sig_y + light_y_off), max(1, int(3*a_scale)))
                else:
                    pygame.draw.circle(self.screen, (255, 0, 0), (sig_x, sig_y - light_y_off), max(1, int(3*a_scale)))
                    pygame.draw.circle(self.screen, (60, 10, 10), (sig_x, sig_y + light_y_off), max(1, int(3*a_scale)))



        # Sort and draw gameplay objects by depth
        game_objects = []
        for obs in obstacles:
            if obs.is_active:
                game_objects.append((obs.z, "obstacle", obs))
        for coin in coins:
            if coin.is_active:
                game_objects.append((coin.z, "coin", coin))
        for pitem in powerups:
            if pitem.is_active:
                game_objects.append((pitem.z, "powerup", pitem))
        for p in particle_manager.get_active_particles():
            if p.is_active:
                game_objects.append((p.z, "particle", p))

        # Include Inspector & Bulldog silhouettes if alert is active
        if player.stumble_timer > 0.0:
            inspector_z = -1.6 + 0.9 * (player.stumble_timer / STUMBLE_INSPECTOR_DURATION)
            game_objects.append((inspector_z, "inspector", player.lane))

        game_objects.sort(key=lambda item: item[0], reverse=True)
        
        for z, otype, obj in game_objects:
            if z < -5.0 or (z < 0.1 and otype != "inspector" and otype != "particle"):
                continue
                
            if otype == "obstacle":
                self.draw_obstacle(obj, p_mod)
            elif otype == "coin":
                self.draw_coin(obj)
            elif otype == "powerup":
                self.draw_powerup(obj)
            elif otype == "particle":
                self.draw_particle(obj)
            elif otype == "inspector":
                self.draw_inspector_chase(obj, z)

        # Fog Overlay drawn after gameplay objects to cover far-field models
        fog_height = int(self.screen_height * 0.38) if active_weather in [WeatherType.FOG, WeatherType.STORM] else int(self.screen_height * 0.18)
        fog_max_alpha = 240 if active_weather == WeatherType.FOG else (205 if active_weather == WeatherType.STORM else 180)
        fog_surf = pygame.Surface((self.screen_width, fog_height), pygame.SRCALPHA)
        for y in range(fog_surf.get_height()):
            alpha = int(fog_max_alpha * (1.0 - y / fog_surf.get_height()))
            pygame.draw.line(fog_surf, (fog_color[0], fog_color[1], fog_color[2], min(255, alpha)), (0, y), (self.screen_width, y))
        self.screen.blit(fog_surf, (0, horizon_y))

        # Draw player ghost trails for motion blur at high speeds or fast lane shifts
        if player_trail and (game_speed > 28.0 or abs(player.target_lane - player.lane) > 0.05) and not player.is_dead:
            for idx, pt in enumerate(player_trail):
                trail_alpha = int(35 * ((idx + 1) / len(player_trail)))
                if trail_alpha > 0:
                    self.draw_player_ghost(pt[0], pt[1], pt[2], pt[3], trail_alpha, player.selected_character)

        # Draw Player character (z = 0)
        self.draw_player(player, particle_manager)

        # Lightning Flash Overlay (flashes environment but leaves HUD intact)
        if lightning_flash:
            flash_surf = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
            flash_surf.fill((255, 255, 255, 205))
            self.screen.blit(flash_surf, (0, 0))

        # Speed lines overlay
        if game_speed > 30.0:
            self.draw_speed_lines(game_speed)

        # Transition Fade Overlay
        if transition_alpha > 0:
            fade_surf = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
            fade_surf.fill((0, 0, 0, min(255, transition_alpha)))
            self.screen.blit(fade_surf, (0, 0))

    def draw_inspector_chase(self, lane: float, z: float):
        """Renders sprite silhouettes of the chasing Inspector and his Bulldog behind the player."""
        px, py, scale = self.project(lane, z, 0.0)
        if scale < 0.05:
            return
            
        size_f = self.screen_height * 0.00165 * scale
        
        # 1. Inspector Guard
        guard_w = int(128 * size_f)
        guard_h = int(128 * size_f)
        try:
            insp_img = AssetCache.get_instance().load_texture("inspector.png")
            if guard_w > 0 and guard_h > 0:
                scaled_insp = pygame.transform.smoothscale(insp_img, (guard_w, guard_h))
                t_osc = pygame.time.get_ticks() * 0.012
                bob_y = int(math.sin(t_osc) * 3 * scale)
                self.screen.blit(scaled_insp, (px - int(36 * scale) - guard_w // 2, py - guard_h + bob_y))
        except Exception:
            pass
            
        # 2. Angry Bulldog
        dog_w = int(64 * size_f)
        dog_h = int(64 * size_f)
        try:
            dog_img = AssetCache.get_instance().load_texture("dog.png")
            if dog_w > 0 and dog_h > 0:
                scaled_dog = pygame.transform.smoothscale(dog_img, (dog_w, dog_h))
                t_osc = pygame.time.get_ticks() * 0.015
                bob_y = int(math.cos(t_osc) * 2 * scale)
                self.screen.blit(scaled_dog, (px + int(24 * scale) - dog_w // 2, py - dog_h + bob_y))
        except Exception:
            pass

    def draw_obstacle(self, obs, p_mod):
        """Renders barrier shapes and metallic train engines with wheels, windows, and chevrons."""
        px, py, scale = self.project(obs.lane, obs.z, obs.y_offset)
        if scale < 0.02:
            return
            
        w = int(obs.width * scale * (self.screen_width * 0.32))
        h = int(obs.height * scale * (self.screen_height * 0.48))
        if w <= 0 or h <= 0:
            return
        
        # Ground shadow (visual polish)
        shadow_y = self.project(obs.lane, obs.z)[1]
        shadow_w = int(w * obs.shadow_size * 1.2)
        shadow_surf = self.create_alpha_surface(shadow_w, 20)
        if shadow_surf:
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 80), (0, 0, shadow_w, 16))
            self.screen.blit(shadow_surf, (px - shadow_w // 2, shadow_y - 8))
        
        # Check active weather color context indirectly for light adjustments
        active_weather = None
        
        outline_w = int(2.5 * scale)
        
        if obs.type == "LOW_BARRIER":
            try:
                img = AssetCache.get_instance().load_texture("barrier_low.png")
                if w > 0 and h > 0:
                    scaled_img = pygame.transform.smoothscale(img, (w, h))
                    self.blit_with_outline(scaled_img, (px - w // 2, py - h), width=outline_w)
                else:
                    raise ValueError("invalid size")
            except Exception:
                border = max(1, int(3 * scale))
                pygame.draw.line(self.screen, (50, 50, 55), (px - w//2, py), (px - w//4, py - h), border + 2)
                pygame.draw.line(self.screen, (50, 50, 55), (px + w//2, py), (px + w//4, py - h), border + 2)
                pygame.draw.rect(self.screen, (240, 240, 240), (px - w//2 - 5, py - h - 2, w + 10, max(2, int(15 * scale))))
                stripe_w = max(2, int(8 * scale))
                for x_offset in range(-w//2, w//2, stripe_w * 2):
                    pts = [(px + x_offset, py - h - 2), (px + x_offset + stripe_w, py - h - 2), (px + x_offset + stripe_w - 4, py - h - 2 + max(2, int(15 * scale))), (px + x_offset - 4, py - h - 2 + max(2, int(15 * scale)))]
                    pygame.draw.polygon(self.screen, (240, 100, 0), pts)
                pygame.draw.line(self.screen, (80, 80, 80), (px - w//3, py - h//2), (px + w//3, py - h//2), border)
                
            # Dynamic blinking orange hazard lights on top corners of Low Barrier (properly scaled)
            if (pygame.time.get_ticks() // 250) % 2 == 0:
                light_rad_outer = max(4, int(10 * scale))
                light_rad_inner = max(2, int(4 * scale))
                in_x = int(w * 0.12)
                in_y = int(h * 0.08)
                # Left corner
                pygame.draw.circle(self.screen, (255, 140, 0), (px - w//2 + in_x, py - h + in_y), light_rad_outer, 2)
                pygame.draw.circle(self.screen, (255, 220, 0), (px - w//2 + in_x, py - h + in_y), light_rad_inner)
                # Right corner
                pygame.draw.circle(self.screen, (255, 140, 0), (px + w//2 - in_x, py - h + in_y), light_rad_outer, 2)
                pygame.draw.circle(self.screen, (255, 220, 0), (px + w//2 - in_x, py - h + in_y), light_rad_inner)
                
        elif obs.type == "HIGH_BARRIER":
            try:
                img = AssetCache.get_instance().load_texture("barrier_high.png")
                if w > 0 and h > 0:
                    scaled_img = pygame.transform.smoothscale(img, (w, h))
                    self.blit_with_outline(scaled_img, (px - w // 2, py - h), width=outline_w)
                else:
                    raise ValueError("invalid size")
            except Exception:
                border = max(1, int(4 * scale))
                pygame.draw.line(self.screen, (100, 100, 100), (px - w//2, py), (px - w//2, py - h), border)
                pygame.draw.line(self.screen, (100, 100, 100), (px + w//2, py), (px + w//2, py - h), border)
                bar_y = py - int(h * 0.90)
                bar_h = max(2, int(20 * scale))
                pygame.draw.rect(self.screen, (50, 50, 50), (px - w//2, bar_y, w, bar_h))
                panel_w = max(2, int(18 * scale))
                panel_h = max(2, int(26 * scale))
                for px_offset in [-w//3, 0, w//3]:
                    pygame.draw.rect(self.screen, (220, 20, 20), (px + px_offset - panel_w//2, bar_y + bar_h, panel_w, panel_h))
                    pygame.draw.rect(self.screen, (255, 255, 255), (px + px_offset - panel_w//2 + 2, bar_y + bar_h + 2, panel_w - 4, panel_h - 4))
                    pygame.draw.line(self.screen, (220, 20, 20), (px + px_offset - panel_w//2 + 2, bar_y + bar_h + 4), (px + px_offset + panel_w//2 - 2, bar_y + bar_h + panel_h - 4), border)
            
            # Dynamic slide down arrow and flashing caution light (properly scaled)
            bar_y = py - int(h * 0.90)
            bar_h = max(2, int(24 * scale))
            arrow_w = max(4, int(14 * scale))
            
            # Flashing lights in center of High Barrier
            if (pygame.time.get_ticks() // 200) % 2 == 0:
                # Flashing Red caution light Y pos at center of the bar
                pygame.draw.circle(self.screen, (255, 0, 0), (px, bar_y + bar_h // 2), max(4, int(8*scale)))
                pygame.draw.circle(self.screen, (255, 200, 200), (px, bar_y + bar_h // 2), max(1, int(3*scale)))
                
                # Flashing green arrow indicating to slide down under it
                arrow_h = max(3, int(16 * scale))
                arrow_pts = [
                    (px - arrow_w, bar_y + bar_h + int(2 * scale)),
                    (px + arrow_w, bar_y + bar_h + int(2 * scale)),
                    (px, bar_y + bar_h + int(2 * scale) + arrow_h)
                ]
                pygame.draw.polygon(self.screen, (57, 255, 20), arrow_pts)
                
        elif obs.type == "TRAIN":
            train_color = obs.color
            shadow_color = self.lerp_color(train_color, (0, 0, 0), 0.35)
            roof_color = self.lerp_color(train_color, (255, 255, 255), 0.15)
            z_back = obs.z + obs.depth
            p_back = FOV / (z_back + FOV)
            px_back = int(self.screen_width / 2.0 + obs.lane * p_back * (self.screen_width * MAX_LANE_OFFSET_FRAC))
            py_back = int(self.screen_height * HORIZON_Y_FRAC + (self.screen_height * BOTTOM_Y_FRAC - self.screen_height * HORIZON_Y_FRAC) * p_back)
            w_back = int(obs.width * p_back * (self.screen_width * 0.32))
            h_back = int(obs.height * p_back * (self.screen_height * 0.48))

            def draw_side_windows(x_start, z_start, x_end, z_end):
                num_wins = 6
                for i in range(num_wins):
                    w_frac1 = i / num_wins + 0.05
                    w_frac2 = (i + 1) / num_wins - 0.05
                    z_w1 = z_start + (z_end - z_start) * w_frac1
                    z_w2 = z_start + (z_end - z_start) * w_frac2
                    if z_w2 < 0.1 or z_w1 > Z_MAX:
                        continue
                    xw1_b, yw1_b, _ = self.project(x_start + (x_end - x_start) * w_frac1, z_w1, obs.height * 0.35)
                    xw1_t, yw1_t, _ = self.project(x_start + (x_end - x_start) * w_frac1, z_w1, obs.height * 0.65)
                    xw2_b, yw2_b, _ = self.project(x_start + (x_end - x_start) * w_frac2, z_w2, obs.height * 0.35)
                    xw2_t, yw2_t, _ = self.project(x_start + (x_end - x_start) * w_frac2, z_w2, obs.height * 0.65)
                    pygame.draw.polygon(self.screen, (20, 30, 45), [(xw1_b, yw1_b), (xw1_t, yw1_t), (xw2_t, yw2_t), (xw2_b, yw2_b)])
                    pygame.draw.polygon(self.screen, (220, 240, 255), [(xw1_b, yw1_b), (xw1_t, yw1_t), (xw2_t, yw2_t), (xw2_b, yw2_b)], 1)

            # Draw headlight light cones on the ground/track before the train cab body is drawn
            if not obs.has_ramp:
                z_front = max(0.1, obs.z - 16.0)
                _, py_front, scale_front = self.project(obs.lane, z_front)
                w_front = int(obs.width * scale_front * (self.screen_width * 0.32))
                
                # Dynamic headlight glow
                # Flashes slightly to feel alive
                flash_osc = 0.85 + 0.15 * math.sin(pygame.time.get_ticks() * 0.015)
                # Headlight glow color and transparency (highly visible yellow cones)
                glow_val = int(80 * flash_osc)
                glow_color = (255, 255, 170, glow_val)
                
                h_surf = self.create_alpha_surface(self.screen_width, self.screen_height)
                if h_surf:
                    # Draw left light cone polygon
                    pygame.draw.polygon(h_surf, glow_color, [
                        (px - w//4, py - int(h * 0.35)),
                        (px - w_front, py_front),
                        (px - w_front//3, py_front)
                    ])
                    # Draw right light cone polygon
                    pygame.draw.polygon(h_surf, glow_color, [
                        (px + w//4, py - int(h * 0.35)),
                        (px + w_front//3, py_front),
                        (px + w_front, py_front)
                    ])
                    self.screen.blit(h_surf, (0, 0))

            if obs.has_ramp:
                z_ramp_top = obs.z + 3.0
                px_r_top, py_r_top, scale_r_top = self.project(obs.lane, z_ramp_top, obs.height)
                w_r_top = int(obs.width * scale_r_top * (self.screen_width * 0.32))
                h_r_top = int(obs.height * scale_r_top * (self.screen_height * 0.48))
                
                try:
                    img = AssetCache.get_instance().load_texture("train_ramp.png")
                    ramp_h_screen = py - py_r_top
                    if w > 0 and ramp_h_screen > 0:
                        scaled_img = pygame.transform.smoothscale(img, (w, ramp_h_screen))
                        self.blit_with_outline(scaled_img, (px - w//2, py_r_top), width=2)
                    else:
                        raise ValueError("invalid size")
                except Exception:
                    ramp_pts = [(px - w//2, py), (px + w//2, py), (px_r_top + w_r_top//2, py_r_top), (px_r_top - w_r_top//2, py_r_top)]
                    pygame.draw.polygon(self.screen, roof_color, ramp_pts)
                    chevron_pts = [(px - w//3, py), (px_r_top - w_r_top//4, py_r_top), (px_r_top + w_r_top//4, py_r_top), (px + w//3, py)]
                    pygame.draw.polygon(self.screen, (255, 140, 0), chevron_pts, max(1, int(3 * scale)))
                
                if obs.lane >= 0.0:
                    side_pts = [(px_r_top - w_r_top//2, py_r_top + h_r_top), (px_r_top - w_r_top//2, py_r_top), (px_back - w_back//2, py_back - h_back), (px_back - w_back//2, py_back)]
                    pygame.draw.polygon(self.screen, shadow_color, side_pts)
                    draw_side_windows(obs.lane - obs.width/2, z_ramp_top, obs.lane - obs.width/2, z_back)
                if obs.lane <= 0.0:
                    side_pts = [(px_r_top + w_r_top//2, py_r_top + h_r_top), (px_r_top + w_r_top//2, py_r_top), (px_back + w_back//2, py_back - h_back), (px_back + w_back//2, py_back)]
                    pygame.draw.polygon(self.screen, shadow_color, side_pts)
                    draw_side_windows(obs.lane + obs.width/2, z_ramp_top, obs.lane + obs.width/2, z_back)
                roof_pts = [(px_r_top - w_r_top//2, py_r_top), (px_r_top + w_r_top//2, py_r_top), (px_back + w_back//2, py_back - h_back), (px_back - w_back//2, py_back - h_back)]
                pygame.draw.polygon(self.screen, train_color, roof_pts)
            else:
                if obs.lane >= 0.0:
                    side_pts = [(px - w//2, py), (px - w//2, py - h), (px_back - w_back//2, py_back - h_back), (px_back - w_back//2, py_back)]
                    pygame.draw.polygon(self.screen, shadow_color, side_pts)
                    draw_side_windows(obs.lane - obs.width/2, obs.z, obs.lane - obs.width/2, z_back)
                if obs.lane <= 0.0:
                    side_pts = [(px + w//2, py), (px + w//2, py - h), (px_back + w_back//2, py_back - h_back), (px_back + w_back//2, py_back)]
                    pygame.draw.polygon(self.screen, shadow_color, side_pts)
                    draw_side_windows(obs.lane + obs.width/2, obs.z, obs.lane + obs.width/2, z_back)
                roof_pts = [(px - w//2, py - h), (px + w//2, py - h), (px_back + w_back//2, py_back - h_back), (px_back - w_back//2, py_back - h_back)]
                pygame.draw.polygon(self.screen, roof_color, roof_pts)
                
                # Draw front cab face dynamically using dynamic train_color
                # Draw black base outline
                pygame.draw.rect(self.screen, (20, 20, 20), (px - w//2 - 2, py - h - 2, w + 4, h + 4), border_radius=max(2, int(8*scale)))
                # Draw colored metal train body
                pygame.draw.rect(self.screen, train_color, (px - w//2, py - h, w, h), border_radius=max(1, int(8*scale)))
                
                # Dark Windshield glass
                wind_w = int(w * 0.8)
                wind_h = int(h * 0.32)
                wind_y = py - h + int(h * 0.1)
                pygame.draw.rect(self.screen, (20, 20, 25), (px - wind_w//2, wind_y, wind_w, wind_h), border_radius=max(1, int(3*scale)))
                # Windshield border glow and gloss reflection glare
                pygame.draw.rect(self.screen, (45, 75, 100), (px - wind_w//2 + 2, wind_y + 2, wind_w - 4, wind_h - 4), border_radius=max(1, int(2*scale)))
                pygame.draw.line(self.screen, (165, 205, 225), (px - wind_w//3, wind_y + 4), (px + wind_w//4, wind_y + wind_h - 4), max(1, int(2*scale)))
                
                # Grill
                grill_h = int(h * 0.2)
                pygame.draw.rect(self.screen, (30, 30, 35), (px - w//3, py - grill_h - int(h*0.08), w//1.5, grill_h), border_radius=max(1, int(2*scale)))
                
                # Two glowing yellow headlights
                light_r = max(3, int(8 * scale))
                pygame.draw.circle(self.screen, (60, 60, 20), (px - w//4, py - int(grill_h * 1.8)), light_r + 2)
                pygame.draw.circle(self.screen, (255, 255, 200), (px - w//4, py - int(grill_h * 1.8)), light_r)
                pygame.draw.circle(self.screen, (255, 255, 255), (px - w//4, py - int(grill_h * 1.8)), max(1, int(light_r * 0.6)))
                
                pygame.draw.circle(self.screen, (60, 60, 20), (px + w//4, py - int(grill_h * 1.8)), light_r + 2)
                pygame.draw.circle(self.screen, (255, 255, 200), (px + w//4, py - int(grill_h * 1.8)), light_r)
                pygame.draw.circle(self.screen, (255, 255, 255), (px + w//4, py - int(grill_h * 1.8)), max(1, int(light_r * 0.6)))

            wheel_radius = max(2, int(8 * scale))
            xw_l, yw_l, _ = self.project(obs.lane - 0.35, obs.z + 1.2, 0.08)
            xw_r, yw_r, _ = self.project(obs.lane + 0.35, obs.z + 1.2, 0.08)
            pygame.draw.circle(self.screen, (15, 15, 15), (xw_l, yw_l), wheel_radius)
            pygame.draw.circle(self.screen, (15, 15, 15), (xw_r, yw_r), wheel_radius)
            xwb_l, ywb_l, _ = self.project(obs.lane - 0.35, z_back - 1.2, 0.08)
            xwb_r, ywb_r, _ = self.project(obs.lane + 0.35, z_back - 1.2, 0.08)
            pygame.draw.circle(self.screen, (15, 15, 15), (xwb_l, ywb_l), wheel_radius)
            pygame.draw.circle(self.screen, (15, 15, 15), (xwb_r, ywb_r), wheel_radius)


    def draw_coin(self, coin):
        """Renders spinning gold coin ellipse using procedurally generated sprite sheets."""
        px, py, scale = self.project(coin.lane, coin.z, coin.y_offset)
        if scale < 0.02:
            return
            
        r = int(coin.radius * scale * (self.screen_width * 0.32))
        if r < 1:
            return
            
        # Ground shadow
        ground_py = self.project(coin.lane, coin.z)[1]
        shadow_surf = self.create_alpha_surface(r * 2, 8)
        if shadow_surf:
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 70), (0, 0, r * 2, 6))
            self.screen.blit(shadow_surf, (px - r, ground_py - 4))
        
        # Load coin sheet frames and select current spin frame
        try:
            coin_frames = AssetCache.get_instance().load_sliced_sheet("coin_sheet.png", 64, 64)
            # Map rotation angle [0, 2*pi] to frame indices 0..7
            frame_idx = int((coin.rotation_angle / (2.0 * math.pi)) * 8.0) % 8
            frame_surf = coin_frames[frame_idx]
            
            dest_size = (r * 2, r * 2)
            if dest_size[0] > 0 and dest_size[1] > 0:
                scaled_coin = pygame.transform.smoothscale(frame_surf, dest_size)
                
                # Draw soft gold glow
                glow_size = int(r * 2.2)
                glow_surf = self.create_alpha_surface(glow_size * 2, glow_size * 2)
                if glow_surf:
                    pygame.draw.circle(glow_surf, (255, 223, 0, 20), (glow_size, glow_size), glow_size)
                    pygame.draw.circle(glow_surf, (255, 223, 0, 50), (glow_size, glow_size), int(r * 1.5))
                    self.screen.blit(glow_surf, (px - glow_size, py - glow_size))
                
                self.blit_with_outline(scaled_coin, (px - r, py - r), width=int(2.0 * scale))
        except Exception:
            spin_w = int(r * abs(math.cos(coin.rotation_angle)))
            spin_w = max(1, spin_w)
            pygame.draw.ellipse(self.screen, (218, 165, 32), (px - spin_w, py - r, spin_w * 2, r * 2))
            pygame.draw.ellipse(self.screen, (255, 215, 0), (px - int(spin_w*0.85), py - int(r*0.85), int(spin_w * 1.7), int(r * 1.7)))

    def draw_powerup(self, pitem):
        """Renders active powerups using procedural sprites."""
        px, py, scale = self.project(pitem.lane, pitem.z, pitem.y_offset)
        if scale < 0.02:
            return
            
        w = int(pitem.width * scale * (self.screen_width * 0.32))
        h = int(pitem.height * scale * (self.screen_height * 0.48))
        if w < 1 or h < 1:
            return
            
        ground_py = self.project(pitem.lane, pitem.z)[1]
        shadow_w = int(w * 1.8)
        shadow_surf = self.create_alpha_surface(shadow_w, 10)
        if shadow_surf:
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 85), (0, 0, shadow_w, 8))
            self.screen.blit(shadow_surf, (px - shadow_w // 2, ground_py - 4))
        
        # Soft outer glow
        glow_r = int(w * 1.5)
        glow_surf = self.create_alpha_surface(glow_r * 2, glow_r * 2)
        if glow_surf:
            g_color = POWERUP_COLORS.get(pitem.type, (255, 255, 255))
            pygame.draw.circle(glow_surf, (g_color[0], g_color[1], g_color[2], 30), (glow_r, glow_r), glow_r)
            self.screen.blit(glow_surf, (px - glow_r, py - glow_r))
        
        try:
            img = AssetCache.get_instance().load_texture(f"powerup_{pitem.type}.png")
            if w > 0 and h > 0:
                scaled_img = pygame.transform.smoothscale(img, (w, h))
                self.blit_with_outline(scaled_img, (px - w // 2, py - h // 2), width=int(2.2 * scale))
            else:
                raise ValueError("invalid size")
        except Exception:
            pygame.draw.circle(self.screen, g_color, (px, py), int(w * 0.4))


    def draw_particle(self, particle):
        """Draws a flying/fading particle from the pool."""
        px, py, scale = self.project(particle.lane, particle.z, particle.y)
        if scale < 0.02:
            return
            
        alpha = int(255 * (particle.life / particle.max_life))
        alpha = max(0, min(255, alpha))
        
        if particle.type == "rain":
            # Translucent slanted droplet streak falling in perspective
            length = int(24 * scale)
            x_offset = int(4 * scale)
            width = max(1, int(1.5 * scale))
            rain_surf = self.create_alpha_surface(abs(x_offset) + width + 2, length + width + 2)
            if rain_surf:
                pygame.draw.line(rain_surf, (150, 185, 220, alpha), (x_offset + 1, 1), (1, length + 1), width)
                self.screen.blit(rain_surf, (px - x_offset - 1, py - 1))
            return
            
        size = max(1, int(particle.size * scale * 2.0))
        p_surf = self.create_alpha_surface(size * 2, size * 2)
        if p_surf:
            p_color = (particle.color[0], particle.color[1], particle.color[2], alpha)
            
            if particle.type in ["coin", "spark", "hoverboard", "spray", "rainbow", "shattered"]:
                pygame.draw.circle(p_surf, p_color, (size, size), size)
            else:
                pygame.draw.circle(p_surf, p_color, (size, size), size)
                
            self.screen.blit(p_surf, (px - size, py - size))

    def draw_player(self, player, particle_manager=None):
        """Renders the player character as a billboard sprite frame matching the current state."""
        ground_y = self.project(player.lane, 0.0)[1]
        px, py, scale = self.project(player.lane, 0.0, player.y_offset)
        
        # Dynamic player shadow
        height_offset = player.y_offset - player.ground_level
        shadow_scale = max(0.2, min(1.0, 1.0 - height_offset * 0.22))
        shadow_alpha = int(max(0, min(95, 95 - height_offset * 20.0)))
        shadow_w = int(52 * player.crouch_factor * shadow_scale)
        shadow_h = max(2, int(14 * shadow_scale))
        if shadow_w > 0 and shadow_alpha > 0:
            shadow_surf = self.create_alpha_surface(shadow_w, shadow_h)
            if shadow_surf:
                pygame.draw.ellipse(shadow_surf, (0, 0, 0, shadow_alpha), (0, 0, shadow_w, shadow_h - 2))
                self.screen.blit(shadow_surf, (px - shadow_w // 2, ground_y - shadow_h // 2))

        size_factor = self.screen_height * 0.0016
        
        # 1. Retrieve the active sprite frame from player anim_mgr
        frame = None
        if player.anim_mgr:
            frame = player.anim_mgr.get_current_frame()
            
        if frame:
            char_w = int(96 * scale * size_factor)
            char_h = int(96 * scale * size_factor)
            
            if char_w > 0 and char_h > 0:
                scaled_char = pygame.transform.smoothscale(frame, (char_w, char_h))
                
                # Check for lane-changing tilt rotation
                if player.body_tilt != 0.0:
                    scaled_char = pygame.transform.rotate(scaled_char, player.body_tilt)
                    
                # In assets.py, cy=80 is the base/feet level. Top of sprite is py - (80/96 * char_h)
                feet_y_offset = int((80.0 / 96.0) * char_h)
                char_x = px - scaled_char.get_width() // 2
                char_y = py - feet_y_offset - (scaled_char.get_height() - char_h) // 2
                
                # Draw hoverboard attachment under feet if active
                if player.hoverboard_active:
                    try:
                        board_img = AssetCache.get_instance().load_texture("hoverboard_board.png")
                        board_w = int(96 * scale * size_factor)
                        board_h = int(24 * scale * size_factor)
                        if board_w > 0 and board_h > 0:
                            scaled_board = pygame.transform.smoothscale(board_img, (board_w, board_h))
                            if player.body_tilt != 0.0:
                                scaled_board = pygame.transform.rotate(scaled_board, player.body_tilt)
                            self.blit_with_outline(scaled_board, (board_x, board_y), width=max(1, int(2.0 * scale)))
                    except Exception:
                        pass
                    
                    if random.random() < 0.22 and particle_manager:
                        pink = POWERUP_COLORS["hoverboard"]
                        particle_manager.spawn_particle_burst(player.lane, 0.2, player.y_offset, 1, "hoverboard", pink, size=3.0)
                
                # Blit the character sprite
                self.blit_with_outline(scaled_char, (char_x, char_y), width=max(1, int(2.8 * scale)))
                
                # Draw jetpack attachment on back if active
                if player.jetpack_active:
                    try:
                        jet_img = AssetCache.get_instance().load_texture("jetpack_backpack.png")
                        jet_w = int(32 * scale * size_factor)
                        jet_h = int(48 * scale * size_factor)
                        if jet_w > 0 and jet_h > 0:
                            scaled_jet = pygame.transform.smoothscale(jet_img, (jet_w, jet_h))
                            if player.body_tilt != 0.0:
                                scaled_jet = pygame.transform.rotate(scaled_jet, player.body_tilt)
                            jet_x = px - scaled_jet.get_width() // 2
                            jet_y = py - int(60 * scale * size_factor) - (scaled_jet.get_height() - jet_h) // 2
                            self.blit_with_outline(scaled_jet, (jet_x, jet_y), width=max(1, int(2.0 * scale)))
                    except Exception:
                        pass
                        
                    if particle_manager:
                        for color in [(255, 69, 0), (255, 215, 0)]:
                            particle_manager.spawn_particle_burst(player.lane, 0.1, player.y_offset - 0.2, 1, "rainbow", color, size=4.0)
        else:
            # Fallback to a simplified box character if sprite loading fails
            fallback_w = int(24 * scale * size_factor)
            fallback_h = int(54 * scale * size_factor * player.crouch_factor)
            pygame.draw.rect(self.screen, (30, 144, 255), (px - fallback_w//2, py - fallback_h, fallback_w, fallback_h), border_radius=4)
            pygame.draw.circle(self.screen, (255, 218, 185), (px, py - fallback_h), int(10 * scale * size_factor))
            
        # Draw spray paint nozzle burst particles
        if particle_manager and not player.is_dead and random.random() < 0.18:
            particle_manager.spawn_particle_burst(player.lane, 0.1, player.y_offset + 0.65, 1, "spray", (255, 255, 255), size=2.0)

        # 2. Magnet sparks
        if player.has_powerup("magnet"):
            t_pulse = pygame.time.get_ticks() * 0.01
            arc_r = int(20 * scale * size_factor * (1.1 + 0.3 * math.sin(t_pulse)))
            pygame.draw.circle(self.screen, POWERUP_COLORS["magnet"], (px, py - int(40 * scale * size_factor)), arc_r, 2)
            
        if player.has_powerup("double_coin"):
            if random.random() < 0.15 and particle_manager:
                particle_manager.spawn_particle_burst(player.lane, 0.5, player.y_offset + 0.5, 1, "coin", POWERUP_COLORS["double_coin"], size=2.5)

        # 3. Shield bubble overlay
        if player.has_powerup("shield"):
            shield_r = int(45 * scale * size_factor)
            shield_surf = self.create_alpha_surface(shield_r * 2, shield_r * 2)
            if shield_surf:
                alpha = 75 + int(35 * math.sin(pygame.time.get_ticks() * 0.01))
                pygame.draw.circle(shield_surf, (0, 255, 127, alpha), (shield_r, shield_r), shield_r)
                pygame.draw.circle(shield_surf, (200, 255, 230, min(255, alpha * 2)), (shield_r, shield_r), shield_r, 3)
                self.screen.blit(shield_surf, (px - shield_r, py - int(36 * scale * size_factor) - shield_r))

    def draw_speed_lines(self, game_speed: float):
        streak_count = int((game_speed - 25.0) * 1.5)
        speed_line_surf = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        for _ in range(min(20, streak_count)):
            side = random.choice(["left", "right", "top"])
            if side == "left":
                x1 = 0
                y1 = random.randint(0, self.screen_height)
                x2 = random.randint(200, 400)
                y2 = self.screen_height * HORIZON_Y_FRAC + (y1 - self.screen_height * HORIZON_Y_FRAC) * 0.7
            elif side == "right":
                x1 = self.screen_width
                y1 = random.randint(0, self.screen_height)
                x2 = self.screen_width - random.randint(200, 400)
                y2 = self.screen_height * HORIZON_Y_FRAC + (y1 - self.screen_height * HORIZON_Y_FRAC) * 0.7
            else:
                x1 = random.randint(0, self.screen_width)
                y1 = 0
                x2 = self.screen_width / 2.0 + (x1 - self.screen_width / 2.0) * 0.7
                y2 = self.screen_height * HORIZON_Y_FRAC + 10

            pygame.draw.line(speed_line_surf, (245, 245, 250, 100), (x1, y1), (int(x2), int(y2)), random.randint(1, 2))
        self.screen.blit(speed_line_surf, (0, 0))

    def draw_hud(self, score: int, coins: int, multiplier: int, distance: float, active_powerups: dict, high_score: int, hoverboards_count: int = 0):
        """Renders score boards, active powerup bars, and HUD stats."""
        font_score = pygame.font.SysFont("Impact", 36)
        font_sub = pygame.font.SysFont("Arial", 16, bold=True)
        
        # 1. Top Right: Score Board & Multiplier
        score_str = f"{score:07d}"
        score_lbl = font_score.render(score_str, True, (255, 255, 255))
        score_sh = font_score.render(score_str, True, (20, 20, 20))
        self.screen.blit(score_sh, (self.screen_width - score_lbl.get_width() - 23, 23))
        self.screen.blit(score_lbl, (self.screen_width - score_lbl.get_width() - 25, 20))
        
        mult_str = f"x{multiplier}"
        mult_lbl = font_score.render(mult_str, True, (255, 140, 0))
        mult_sh = font_score.render(mult_str, True, (20, 20, 20))
        self.screen.blit(mult_sh, (self.screen_width - score_lbl.get_width() - mult_lbl.get_width() - 48, 23))
        self.screen.blit(mult_lbl, (self.screen_width - score_lbl.get_width() - mult_lbl.get_width() - 50, 20))

        # 2. Top Left: Coin collected counter & High score
        coin_icon_x = 35
        coin_icon_y = 35
        pygame.draw.circle(self.screen, (218, 165, 32), (coin_icon_x, coin_icon_y), 13)
        pygame.draw.circle(self.screen, (255, 215, 0), (coin_icon_x, coin_icon_y), 10)
        
        coin_font = pygame.font.SysFont("Impact", 30)
        coin_str = f"{coins}"
        coin_lbl = coin_font.render(coin_str, True, (255, 255, 255))
        coin_sh = coin_font.render(coin_str, True, (20, 20, 20))
        self.screen.blit(coin_sh, (58, 20))
        self.screen.blit(coin_lbl, (56, 18))
        
        dist_str = f"Distance: {int(distance)} m"
        dist_lbl = font_sub.render(dist_str, True, (240, 240, 240))
        self.screen.blit(dist_lbl, (25, 60))
        
        hs_str = f"High Score: {high_score:07d}"
        hs_lbl = font_sub.render(hs_str, True, (255, 215, 0))
        self.screen.blit(hs_lbl, (25, 82))

        # 3. Center Bottom: Active Power-up Progress bars
        bar_x = self.screen_width // 2 - 100
        bar_y = self.screen_height - 60
        
        for ptype, duration in active_powerups.items():
            if duration > 0.0:
                frac = duration / (15.0 if ptype == "hoverboard" else 8.0)
                frac = min(1.0, max(0.0, frac))
                
                lbl_str = f"{ptype.replace('_', ' ').title()}"
                lbl = font_sub.render(lbl_str, True, (255, 255, 255))
                self.screen.blit(lbl, (bar_x - 90, bar_y - 2))
                
                pygame.draw.rect(self.screen, (30, 30, 30), (bar_x, bar_y, 200, 14), border_radius=4)
                p_color = POWERUP_COLORS.get(ptype, (255, 255, 255))
                pygame.draw.rect(self.screen, p_color, (bar_x + 2, bar_y + 2, int(196 * frac), 10), border_radius=2)
                bar_y -= 22

        # 4. Bottom Left: Hoverboard inventory count
        board_y = self.screen_height - 40
        pygame.draw.ellipse(self.screen, POWERUP_COLORS["hoverboard"], (25, board_y - 2, 32, 10))
        pygame.draw.ellipse(self.screen, (255, 255, 255), (31, board_y - 1, 20, 6))
        
        board_font = pygame.font.SysFont("Impact", 20)
        board_str = f"x {hoverboards_count}"
        board_lbl = board_font.render(board_str, True, (255, 255, 255))
        self.screen.blit(board_lbl, (65, board_y - 9))

    def draw_player_ghost(self, lane: float, y_offset: float, crouch_factor: float, tilt_deg: float, alpha: int, selected_character: str):
        """Renders a transparent ghost of the player sprite for motion blur."""
        px, py, scale = self.project(lane, 0.0, y_offset)
        if scale < 0.05:
            return
            
        size_factor = self.screen_height * 0.0016
        char_w = int(96 * scale * size_factor)
        char_h = int(96 * scale * size_factor)
        
        try:
            frames = AssetCache.get_instance().load_sliced_sheet(f"char_{selected_character.lower()}.png", 96, 96)
            frame = frames[0]  # Standard run frame for ghosting
            if char_w > 0 and char_h > 0:
                scaled_char = pygame.transform.smoothscale(frame, (char_w, char_h))
                ghost_surf = scaled_char.copy()
                ghost_surf.set_alpha(alpha)
                
                if tilt_deg != 0.0:
                    ghost_surf = pygame.transform.rotate(ghost_surf, tilt_deg)
                    
                feet_y_offset = int((80.0 / 96.0) * char_h)
                char_x = px - ghost_surf.get_width() // 2
                char_y = py - feet_y_offset - (ghost_surf.get_height() - char_h) // 2
                self.screen.blit(ghost_surf, (char_x, char_y))
        except Exception:
            pass

    def draw_catch_silhouette(self):
        """Draws a premium arrest screen blitting the arrest PNG sprite."""
        overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        overlay.fill((40, 10, 10, 160))
        self.screen.blit(overlay, (0, 0))
        
        cx = self.screen_width // 2
        cy = self.screen_height // 2
        
        try:
            arrest_img = AssetCache.get_instance().load_texture("arrest.png")
            h = self.screen_height
            w = int(h * (16.0 / 9.0))
            if w > self.screen_width:
                w = self.screen_width
                h = int(w * (9.0 / 16.0))
                
            if w > 0 and h > 0:
                scaled_arrest = pygame.transform.smoothscale(arrest_img, (w, h))
                self.screen.blit(scaled_arrest, (cx - w // 2, cy - h // 2))
            else:
                raise ValueError("invalid size")
        except Exception:
            # Fallback vector catch graphic
            col = (20, 20, 25)
            pygame.draw.circle(self.screen, col, (cx - 120, cy - 40), 30)
            pygame.draw.ellipse(self.screen, col, (cx - 170, cy - 20, 100, 130))
            pygame.draw.polygon(self.screen, col, [(cx - 100, cy), (cx - 20, cy + 15), (cx - 20, cy + 35), (cx - 100, cy + 20)])
            pygame.draw.circle(self.screen, col, (cx + 80, cy - 10), 24)
            pygame.draw.ellipse(self.screen, col, (cx + 50, cy + 10, 60, 100))
            pygame.draw.circle(self.screen, col, (cx - 20, cy + 25), 14)
            
        font_arr = pygame.font.SysFont("Impact", 44)
        lbl_arr = font_arr.render("CAUGHT BY THE INSPECTOR!", True, (255, 69, 0))
        self.screen.blit(lbl_arr, (cx - lbl_arr.get_width()//2, cy - 200))
