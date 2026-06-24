import pygame
import random
import os
import json
import math
from settings import (
    GameState, DEFAULT_WIDTH, DEFAULT_HEIGHT, LANES, BASE_SPEED, SPEED_INCREMENT,
    MAX_SPEED, COIN_SCORE_VALUE, CHARACTERS, POWERUP_DURATION, Z_MAX, POWERUP_COLORS, WeatherType
)
from player import Player
from obstacle import LowBarrier, HighBarrier, Train, Obstacle
from coin import Coin
from powerup import PowerUp, PowerUpManager
from audio import AudioManager
from renderer import Renderer
from track import TrackManager
from particle import ParticleManager

class GameManager:
    """Manages the main loop logic, collision checks, object pools, scoring, and save files."""
    
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        
        # Ensure all PNG assets are procedurally generated before rendering starts
        from assets import AssetCache
        AssetCache.get_instance().ensure_assets_exist()
        
        self.renderer = Renderer(screen)
        self.audio = AudioManager.get_instance()
        self.player = Player()
        self.powerup_manager = PowerUpManager()
        
        # State machine
        self.state = GameState.MENU
        self.menu_selected_idx = 0
        self.char_selected_idx = 0
        self.settings_selected_idx = 0
        
        # Stats
        self.score = 0
        self.coins = 0
        self.distance = 0.0
        self.game_speed = BASE_SPEED
        self.multiplier = 1
        self.high_score = 0
        
        # Power-ups and difficulty
        self.spawn_timer = 0.0
        self.powerup_spawn_timer = 0.0
        self.last_spawn_lane = 0.0
        self.theme_progress = 0.0  # Runs from 0 to 4 (day, sunset, night, dawn)
        
        # Managers
        self.track_manager = TrackManager()
        self.particle_manager = ParticleManager()
        
        # Weather
        self.current_weather = WeatherType.SUNNY
        self.weather_timer = 35.0
        self.lightning_flash_timer = 0.0
        self.weather_announcement_timer = 0.0
        self.weather_announcement_text = ""
        
        # Transitions & Trails
        self.transition_timer = 0.0
        self.transition_alpha = 0
        self.target_state = None
        self.player_trail = []
        
        # Persistent progress
        self.coins_total = 0
        self.unlocked_characters = ["Jake"]
        self.active_missions = [
            {"id": "coins_run", "description": "Collect 80 coins in a run", "target": 80, "current": 0, "reward": 150, "reward_type": "coins", "completed": False},
            {"id": "distance_run", "description": "Run 1000 meters in a run", "target": 1000, "current": 0, "reward": 200, "reward_type": "coins", "completed": False},
            {"id": "hoverboard_use", "description": "Use 2 hoverboards in a run", "target": 2, "current": 0, "reward": 3, "reward_type": "hoverboards", "completed": False}
        ]
        
        # Persistent Score Save
        self.save_dir = "save"
        self.save_file = os.path.join(self.save_dir, "highscores.json")
        self.load_high_score()
        
        # Start BGM
        self.audio.play_music()

    def load_high_score(self):
        """Reads the highscore file. Safely initializes default if missing/corrupted."""
        if not os.path.exists(self.save_dir):
            try:
                os.makedirs(self.save_dir)
            except Exception as e:
                print(f"Could not create save folder: {e}")
                
        # Default initialization values (before loading)
        self.high_score = 0
        self.coins_total = 0
        self.unlocked_characters = ["Jake"]
        self.player.hoverboards_count = 3
        self.active_missions = [
            {"id": "coins_run", "description": "Collect 80 coins in a run", "target": 80, "current": 0, "reward": 150, "reward_type": "coins", "completed": False},
            {"id": "distance_run", "description": "Run 1000 meters in a run", "target": 1000, "current": 0, "reward": 200, "reward_type": "coins", "completed": False},
            {"id": "hoverboard_use", "description": "Use 2 hoverboards in a run", "target": 2, "current": 0, "reward": 3, "reward_type": "hoverboards", "completed": False}
        ]

        if os.path.exists(self.save_file):
            try:
                with open(self.save_file, 'r') as f:
                    data = json.load(f)
                    self.high_score = data.get("highscore", 0)
                    self.coins_total = data.get("coins_total", 0)
                    self.unlocked_characters = data.get("unlocked_characters", ["Jake"])
                    self.player.hoverboards_count = data.get("hoverboards_count", 3)
                    self.active_missions = data.get("missions", self.active_missions)
            except Exception as e:
                print(f"Corrupt save file, resetting progress: {e}")
                self.save_high_score()
        else:
            self.save_high_score()

    def save_high_score(self):
        """Serializes current highscore and systems to JSON."""
        try:
            data = {
                "highscore": self.high_score,
                "coins_total": self.coins_total,
                "unlocked_characters": self.unlocked_characters,
                "hoverboards_count": self.player.hoverboards_count,
                "missions": self.active_missions
            }
            with open(self.save_file, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Could not write highscore save file: {e}")

    def reset_game(self):
        """Resets gameplay variables for a new round."""
        self.refresh_completed_missions()
        for m in self.active_missions:
            if not m["completed"]:
                m["current"] = 0
                
        # Cache persistent hoverboards count
        boards_cached = self.player.hoverboards_count
        
        self.player.reset()
        
        self.player.hoverboards_count = boards_cached
        self.powerup_manager.reset()
        self.track_manager.reset()
        self.particle_manager.reset_pool()
        
        # Sync character
        char_names = list(CHARACTERS.keys())
        self.player.set_character(char_names[self.char_selected_idx])
        
        # Stats
        self.score = 0
        self.coins = 0
        self.distance = 0.0
        self.game_speed = BASE_SPEED
        self.multiplier = 1
        
        # Cooldowns, theme, weather and trails
        self.powerup_spawn_timer = 15.0
        self.theme_progress = 0.0
        self.current_weather = WeatherType.SUNNY
        self.weather_timer = 35.0
        self.lightning_flash_timer = 0.0
        self.weather_announcement_timer = 0.0
        self.weather_announcement_text = ""
        self.player_trail = []
        
        # Trigger play music
        self.audio.play_music()

    def check_collisions(self):
        """Checks for bounding-box overlaps in 3D world coordinates, handling hoverboards and stumbles."""
        if self.player.is_dead or self.player.invulnerability_timer > 0.0 or self.player.jetpack_active:
            return
            
        p_box = self.player.get_collision_box()
        
        active_obstacles = self.track_manager.get_all_active_obstacles()
        active_coins = self.track_manager.get_all_active_coins()
        active_powerups = self.track_manager.get_all_active_powerups()

        # 1. Obstacle collision (Crashes)
        for obs in active_obstacles:
            if not obs.is_active:
                continue
                
            o_box = obs.get_collision_box()
            
            # 3D AABB overlap check
            collided_lane = (p_box["lane_min"] < o_box["lane_max"]) and (p_box["lane_max"] > o_box["lane_min"])
            collided_y = (p_box["y_min"] < o_box["y_max"]) and (p_box["y_max"] > o_box["y_min"])
            collided_z = (p_box["z_min"] < o_box["z_max"]) and (p_box["z_max"] > o_box["z_min"])
            
            if collided_lane and collided_y and collided_z:
                # If player is currently running on top of this train, ignore crash
                if obs.type == "TRAIN" and (self.player.y_offset >= obs.height - 0.22 or self.player.ground_level >= obs.height):
                    continue
                    
                # Collision detected!
                # Check for Side Swipe (Stumble) vs Head-on crash on trains
                if obs.type == "TRAIN":
                    z_front = obs.z - obs.depth / 2.0
                    # Hitting the side of a train that has already passed the camera front:
                    if z_front < -0.15:
                        # Cancel lane switch, push back
                        self.player.target_lane = self.player.lane
                        
                        # If Inspector is already chasing, stumbling again is fatal!
                        if self.player.stumble_timer > 0.0:
                            # Caught!
                            self.player.is_dead = True
                            self.player.death_cause = "inspector"
                            self.state = GameState.GAME_OVER
                            self.menu_selected_idx = 0
                            self.coins_total += self.coins
                            self.audio.stop_music()
                            self.audio.play_sound("collision")
                            self.renderer.trigger_screen_shake(26.0, 0.85)
                            self.particle_manager.spawn_particle_burst(self.player.lane, 0.5, self.player.y_offset + 0.5, 30, "spark", (255, 69, 0), size=5.5)
                            if self.score > self.high_score:
                                self.high_score = self.score
                            self.save_high_score()
                            return
                        
                        # Activate stumble countdown
                        from settings import STUMBLE_INSPECTOR_DURATION
                        self.player.stumble_timer = STUMBLE_INSPECTOR_DURATION
                        self.audio.play_sound("collision")
                        self.renderer.trigger_screen_shake(9.0, 0.35)
                        self.particle_manager.spawn_particle_burst(self.player.lane, 0.3, self.player.y_offset, 6, "dust", (220, 220, 220))
                        continue
                
                # Head-on collision occurs: Check Hoverboard / Shield saves
                if self.player.hoverboard_active:
                    # Hoverboard shield break
                    self.player.hoverboard_active = False
                    self.player.active_powerups["hoverboard"] = 0.0
                    self.player.invulnerability_timer = 1.6 # Give temporary immunity
                    obs.is_active = False # Deactivate hurdle
                    self.audio.play_sound("collision")
                    self.renderer.trigger_screen_shake(15.0, 0.45)
                    
                    # Board destruction / shattered animation (visual polish)
                    self.particle_manager.spawn_particle_burst(
                        obs.lane, obs.z, obs.y_offset + 0.4,
                        22, "shattered", (255, 20, 147), size=5.0
                    )
                elif self.powerup_manager.is_active("shield"):
                    # Shield absorbs crash
                    self.powerup_manager.activate("shield", 0.0) # Consume shield
                    obs.is_active = False # Deactivate obstacle
                    self.audio.play_sound("collision")
                    self.renderer.trigger_screen_shake(12.0, 0.4)
                    
                    # Green shield pop particles
                    self.particle_manager.spawn_particle_burst(
                        obs.lane, obs.z, obs.y_offset + 0.5,
                        15, "spark", (0, 255, 127)
                    )
                else:
                    # GameOver Head-on Crash
                    self.player.is_dead = True
                    self.player.death_cause = "obstacle"
                    self.state = GameState.GAME_OVER
                    self.menu_selected_idx = 0
                    self.coins_total += self.coins
                    self.audio.stop_music()
                    self.audio.play_sound("collision")
                    self.renderer.trigger_screen_shake(26.0, 0.8)
                    
                    self.particle_manager.spawn_particle_burst(
                        self.player.lane, 0.5, self.player.y_offset + 0.6,
                        35, "spark", (255, 69, 0), size=6.0
                    )
                    
                    # Update High score
                    if self.score > self.high_score:
                        self.high_score = self.score
                    self.save_high_score()
                    return

        # 2. Coin collision
        for coin in active_coins:
            if not coin.is_active:
                continue
                
            c_box = coin.get_collision_box()
            
            collided_lane = (p_box["lane_min"] < c_box["lane_max"]) and (p_box["lane_max"] > c_box["lane_min"])
            collided_y = (p_box["y_min"] < c_box["y_max"]) and (p_box["y_max"] > c_box["y_min"])
            collided_z = (p_box["z_min"] < c_box["z_max"]) and (p_box["z_max"] > c_box["z_min"])
            
            if (collided_lane and collided_y and collided_z) or (coin.is_pulled and coin.z < 0.8):
                coin.is_active = False
                
                coin_value = 2 if self.powerup_manager.is_active("double_coin") else 1
                self.coins += coin_value
                self.update_missions("coin")
                self.audio.play_sound("coin")
                
                p_color = (255, 215, 0) if coin_value == 1 else (255, 100, 0)
                self.particle_manager.spawn_particle_burst(
                    coin.lane, coin.z, coin.y_offset,
                    6, "coin", p_color, size=3.0
                )

        # 3. Powerup collection
        for pitem in active_powerups:
            if not pitem.is_active:
                continue
                
            pu_box = pitem.get_collision_box()
            
            collided_lane = (p_box["lane_min"] < pu_box["lane_max"]) and (p_box["lane_max"] > pu_box["lane_min"])
            collided_y = (p_box["y_min"] < pu_box["y_max"]) and (p_box["y_max"] > pu_box["y_min"])
            collided_z = (p_box["z_min"] < pu_box["z_max"]) and (p_box["z_max"] > pu_box["z_min"])
            
            if collided_lane and collided_y and collided_z:
                pitem.is_active = False
                self.audio.play_sound("powerup")
                
                # Hitting hoverboard adds it to player inventory rather than directly starting it
                if pitem.type == "hoverboard":
                      self.player.hoverboards_count += 1
                      self.save_high_score()
                      color = POWERUP_COLORS["hoverboard"]
                else:
                      self.powerup_manager.activate(pitem.type, POWERUP_DURATION)
                      color = POWERUP_COLORS.get(pitem.type, (255, 255, 255))
                      
                self.particle_manager.spawn_particle_burst(
                    pitem.lane, pitem.z, pitem.y_offset,
                    20, "spark", color, size=5.5
                )

    def handle_input(self, event):
        """Processes keystroke inputs mapped to active state layouts."""
        if event.type == pygame.KEYDOWN:
            
            # --- MENU STATE INPUT ---
            if self.state == GameState.MENU:
                if event.key in [pygame.K_UP, pygame.K_w]:
                    self.menu_selected_idx = (self.menu_selected_idx - 1) % 5
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.menu_selected_idx = (self.menu_selected_idx + 1) % 5
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    # Execute option
                    self.audio.play_sound("powerup")
                    if self.menu_selected_idx == 0: # PLAY
                        self.reset_game()
                        self.state = GameState.PLAYING
                    elif self.menu_selected_idx == 1: # CHARACTERS
                        self.state = GameState.CHARACTER_SELECT
                        self.char_selected_idx = 0
                    elif self.menu_selected_idx == 2: # SHOP
                        self.state = GameState.SHOP
                        self.menu_selected_idx = 0
                    elif self.menu_selected_idx == 3: # SETTINGS
                        self.state = GameState.SETTINGS
                    elif self.menu_selected_idx == 4: # QUIT
                        pygame.event.post(pygame.event.Event(pygame.QUIT))

            # --- CHARACTER SELECT STATE INPUT ---
            elif self.state == GameState.CHARACTER_SELECT:
                char_names = list(CHARACTERS.keys())
                active_char_name = char_names[self.char_selected_idx]
                active_char = CHARACTERS[active_char_name]
                
                if event.key in [pygame.K_LEFT, pygame.K_a]:
                    self.char_selected_idx = (self.char_selected_idx - 1) % len(char_names)
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RIGHT, pygame.K_d]:
                    self.char_selected_idx = (self.char_selected_idx + 1) % len(char_names)
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    if active_char_name in self.unlocked_characters:
                        # Select and start
                        self.audio.play_sound("powerup")
                        self.reset_game()
                        self.state = GameState.PLAYING
                    else:
                        # Purchase character in-place
                        if self.coins_total >= active_char["cost"]:
                            self.coins_total -= active_char["cost"]
                            self.unlocked_characters.append(active_char_name)
                            self.audio.play_sound("powerup")
                            self.save_high_score()
                        else:
                            self.audio.play_sound("collision") # buzzer
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.MENU
                    self.menu_selected_idx = 0
                    self.audio.play_sound("coin")

            # --- SHOP STATE INPUT ---
            elif self.state == GameState.SHOP:
                if event.key in [pygame.K_UP, pygame.K_w]:
                    self.menu_selected_idx = (self.menu_selected_idx - 1) % 4
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.menu_selected_idx = (self.menu_selected_idx + 1) % 4
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    if self.menu_selected_idx == 0: # Buy Hoverboard (80 Coins)
                        if self.coins_total >= 80:
                            self.coins_total -= 80
                            self.player.hoverboards_count += 1
                            self.audio.play_sound("powerup")
                            self.save_high_score()
                        else:
                            self.audio.play_sound("collision")
                    elif self.menu_selected_idx == 1: # Unlock Tricky (300 Coins)
                        if "Tricky" not in self.unlocked_characters:
                            if self.coins_total >= 300:
                                self.coins_total -= 300
                                self.unlocked_characters.append("Tricky")
                                self.audio.play_sound("powerup")
                                self.save_high_score()
                            else:
                                self.audio.play_sound("collision")
                        else:
                            self.audio.play_sound("coin")
                    elif self.menu_selected_idx == 2: # Unlock Spike (800 Coins)
                        if "Spike" not in self.unlocked_characters:
                            if self.coins_total >= 800:
                                self.coins_total -= 800
                                self.unlocked_characters.append("Spike")
                                self.audio.play_sound("powerup")
                                self.save_high_score()
                            else:
                                self.audio.play_sound("collision")
                        else:
                            self.audio.play_sound("coin")
                    elif self.menu_selected_idx == 3: # BACK
                        self.state = GameState.MENU
                        self.menu_selected_idx = 0
                        self.audio.play_sound("powerup")
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.MENU
                    self.menu_selected_idx = 0
                    self.audio.play_sound("coin")

            # --- PLAYING STATE INPUT ---
            elif self.state == GameState.PLAYING:
                if event.key in [pygame.K_LEFT, pygame.K_a]:
                    self.player.move_left()
                elif event.key in [pygame.K_RIGHT, pygame.K_d]:
                    self.player.move_right()
                elif event.key in [pygame.K_UP, pygame.K_w, pygame.K_SPACE]:
                    self.player.jump()
                    if not self.player.jetpack_active:
                        self.audio.play_sound("jump")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.player.slide()
                    # Slide particles on ground
                    self.particle_manager.spawn_particle_burst(self.player.lane, 0.4, self.player.y_offset, 4, "dust", (200, 200, 200), size=3.0)
                elif event.key in [pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_f]:
                    # Deploy Hoverboard from inventory count
                    if self.player.deploy_hoverboard():
                        self.update_missions("hoverboard", 1)
                        self.audio.play_sound("powerup")
                        self.particle_manager.spawn_particle_burst(
                            self.player.lane, 0.4, self.player.y_offset,
                            16, "hoverboard", POWERUP_COLORS["hoverboard"], size=4.0
                        )
                elif event.key in [pygame.K_ESCAPE, pygame.K_p]:
                    self.state = GameState.PAUSED
                    self.menu_selected_idx = 0
                    self.audio.stop_music()
                    self.audio.play_sound("coin")

            # --- PAUSED STATE INPUT ---
            elif self.state == GameState.PAUSED:
                if event.key in [pygame.K_UP, pygame.K_w]:
                    self.menu_selected_idx = (self.menu_selected_idx - 1) % 3
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.menu_selected_idx = (self.menu_selected_idx + 1) % 3
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    self.audio.play_sound("powerup")
                    if self.menu_selected_idx == 0: # RESUME
                        self.state = GameState.PLAYING
                        self.audio.play_music()
                    elif self.menu_selected_idx == 1: # RESTART
                        self.reset_game()
                        self.state = GameState.PLAYING
                    elif self.menu_selected_idx == 2: # MAIN MENU
                        self.state = GameState.MENU
                        self.audio.play_music()
                elif event.key in [pygame.K_ESCAPE, pygame.K_p]:
                    self.state = GameState.PLAYING
                    self.audio.play_music()

            # --- GAME OVER STATE INPUT ---
            elif self.state == GameState.GAME_OVER:
                if event.key in [pygame.K_UP, pygame.K_w]:
                    self.menu_selected_idx = (self.menu_selected_idx - 1) % 2
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.menu_selected_idx = (self.menu_selected_idx + 1) % 2
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    self.audio.play_sound("powerup")
                    if self.menu_selected_idx == 0: # RESTART
                        self.reset_game()
                        self.state = GameState.PLAYING
                    elif self.menu_selected_idx == 1: # MAIN MENU
                        self.state = GameState.MENU
                        self.audio.play_music()

            # --- SETTINGS STATE INPUT ---
            elif self.state == GameState.SETTINGS:
                if event.key in [pygame.K_UP, pygame.K_w]:
                    self.settings_selected_idx = (self.settings_selected_idx - 1) % 2
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_DOWN, pygame.K_s]:
                    self.settings_selected_idx = (self.settings_selected_idx + 1) % 2
                    self.audio.play_sound("coin")
                elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                    if self.settings_selected_idx == 0: # Toggle Sound
                        self.audio.toggle_sound()
                        self.audio.play_sound("powerup")
                    elif self.settings_selected_idx == 1: # Back
                        self.state = GameState.MENU
                        self.audio.play_sound("powerup")
                elif event.key == pygame.K_ESCAPE:
                    self.state = GameState.MENU
                    self.audio.play_sound("coin")

    def update(self, dt: float):
        """Main game logic ticks."""
        
        # Update Screen Transitions fade-in timer
        if self.transition_timer > 0.0:
            self.transition_timer = max(0.0, self.transition_timer - dt)
            self.transition_alpha = int(255 * (self.transition_timer / 0.35))
        else:
            self.transition_alpha = 0

        # Scenery background animation ticks in all states except Paused
        if self.state != GameState.PAUSED:
            scenery_speed = self.game_speed if self.state == GameState.PLAYING else 4.0
            p_y = self.player.y_offset if self.state == GameState.PLAYING else 0.0
            self.renderer.update_environment(dt, scenery_speed, p_y)

        # PLAYING Updates
        if self.state == GameState.PLAYING:
            # 1. Difficulty Scaling (increase game speed over time)
            self.game_speed = min(MAX_SPEED, self.game_speed + SPEED_INCREMENT * dt)
            
            # 2. Score and distance accrual
            self.distance += self.game_speed * dt
            self.update_missions("distance")
            # Multiplier increases by 1 for every 350 meters
            self.multiplier = 1 + int(self.distance // 350)
            self.score = int(self.distance) + self.coins * COIN_SCORE_VALUE * self.multiplier
            
            # Day/Night theme cycle tick
            self.theme_progress += dt * 0.05
            
            # Weather system timer tick
            self.weather_timer -= dt
            if self.weather_timer <= 0.0:
                self.weather_timer = 35.0
                old_w = self.current_weather
                choices = [w for w in WeatherType if w != old_w]
                self.current_weather = random.choice(choices)
                self.weather_announcement_timer = 3.5
                self.weather_announcement_text = f"{self.current_weather.name} WARNING!" if self.current_weather != WeatherType.SUNNY else "CLEAR SKIES!"
                
                if self.current_weather == WeatherType.STORM:
                    self.audio.play_sound("thunder")
                else:
                    self.audio.play_sound("powerup")

            # Weather announcement timer tick
            if self.weather_announcement_timer > 0.0:
                self.weather_announcement_timer = max(0.0, self.weather_announcement_timer - dt)

            # Storm lightning ticking
            if self.current_weather == WeatherType.STORM:
                if random.random() < 0.007:
                    self.lightning_flash_timer = 0.16
                    self.audio.play_sound("thunder")
                    self.renderer.trigger_screen_shake(12.0, 0.4)
            
            if self.lightning_flash_timer > 0.0:
                self.lightning_flash_timer = max(0.0, self.lightning_flash_timer - dt)

            # Spawn rain particles if weather is rain or storm
            if self.current_weather in [WeatherType.RAIN, WeatherType.STORM]:
                spawn_amt = 3 if self.current_weather == WeatherType.STORM else 1
                self.particle_manager.spawn_rain_drops(spawn_amt)

            # Power-up spawn blocker ticking
            if self.powerup_spawn_timer > 0.0:
                self.powerup_spawn_timer -= dt

            # A. Train Roof Standing Calculations
            target_ground_level = 0.0
            active_obstacles = self.track_manager.get_all_active_obstacles()
            for obs in active_obstacles:
                if obs.is_active and obs.type == "TRAIN":
                    if abs(self.player.lane - obs.lane) < 0.42:
                        z_front = obs.z - obs.depth / 2.0
                        z_back = obs.z + obs.depth / 2.0
                        if z_front <= 0.25 and z_back >= -0.25:
                            if obs.has_ramp and z_front >= -1.2:
                                target_ground_level = obs.height
                            else:
                                if self.player.y_offset >= obs.height - 0.22:
                                    target_ground_level = obs.height
                                    
            self.player.ground_level = target_ground_level

            # 3. Update Player
            self.player.update(dt, self.game_speed)
            
            # Sync active powerups to player for visual effects
            self.powerup_manager.update(dt)
            self.player.active_powerups = self.powerup_manager.active_powerups.copy()

            # Spawn jetpack rainbow exhaust if active
            if self.player.jetpack_active:
                self.particle_manager.spawn_rainbow_exhaust(self.player.lane, 0.1, self.player.y_offset - 0.4)

            # Keep track of player trail for motion blur ghosting
            self.player_trail.append((self.player.lane, self.player.y_offset, self.player.crouch_factor, self.player.body_tilt))
            if len(self.player_trail) > 5:
                self.player_trail.pop(0)

            # 4. Spawning, scrolling, and particle updates (controlled by managers)
            self.track_manager.update(dt, self.game_speed, self.player.jetpack_active)
            self.particle_manager.update(dt, self.game_speed)

            # 5. Entity updates (Custom coin updates for magnet pull)
            active_coins = self.track_manager.get_all_active_coins()
            for coin in active_coins:
                coin.update(
                    dt, self.game_speed,
                    self.player.lane, self.player.y_offset,
                    self.powerup_manager.is_active("magnet")
                )

            # 6. Check collisions
            self.check_collisions()

    def draw(self):
        """Draws the graphical frame corresponding to the active state."""
        # 1. Base Game Scene Draw
        active_obstacles = self.track_manager.get_all_active_obstacles()
        active_coins = self.track_manager.get_all_active_coins()
        active_powerups = self.track_manager.get_all_active_powerups()
        
        self.renderer.draw_scene(
            self.theme_progress, self.player, active_obstacles,
            active_coins, active_powerups, self.particle_manager, self.game_speed,
            self.current_weather, self.lightning_flash_timer > 0.0, self.transition_alpha, self.player_trail
        )
        
        # 2. Draw HUD if playing
        if self.state == GameState.PLAYING:
            self.renderer.draw_hud(
                self.score, self.coins, self.multiplier, self.distance,
                self.powerup_manager.get_active_powerups_dict(), self.high_score,
                self.player.hoverboards_count
            )
            
            # Draw active weather indicator announcements
            if self.weather_announcement_timer > 0.0:
                font_warn = pygame.font.SysFont("Impact", 44)
                alpha = int(255 * min(1.0, self.weather_announcement_timer / 1.0))
                warn_col = (255, 69, 0) if "STORM" in self.weather_announcement_text else (0, 191, 255)
                lbl_warn = font_warn.render(self.weather_announcement_text, True, warn_col)
                warn_surf = pygame.Surface((lbl_warn.get_width(), lbl_warn.get_height()), pygame.SRCALPHA)
                warn_surf.blit(lbl_warn, (0, 0))
                alpha_surf = pygame.Surface(warn_surf.get_size(), pygame.SRCALPHA)
                alpha_surf.fill((255, 255, 255, alpha))
                warn_surf.blit(alpha_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                self.screen.blit(warn_surf, (self.screen.get_width()//2 - warn_surf.get_width()//2, 110))
            
        # 3. Draw State Overlay Menus
        elif self.state == GameState.MENU:
            self.draw_menu_overlay()
        elif self.state == GameState.CHARACTER_SELECT:
            self.draw_char_select_overlay()
        elif self.state == GameState.SHOP:
            self.draw_shop_overlay()
        elif self.state == GameState.PAUSED:
            self.draw_paused_overlay()
        elif self.state == GameState.GAME_OVER:
            self.draw_game_over_overlay()
        elif self.state == GameState.SETTINGS:
            self.draw_settings_overlay()

    # --- SCREEN OVERLAYS ---

    def draw_menu_overlay(self):
        """Renders the main starting menu glassmorphic UI."""
        # Background dark tint
        dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        dim_surf.fill((10, 10, 20, 140))
        self.screen.blit(dim_surf, (0, 0))
        
        # Glassmorphic Box container
        box_w, box_h = 440, 480
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        # Outer container with borders
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 18), (0, 0, box_w, box_h), border_radius=16)
        pygame.draw.rect(box_surf, (255, 255, 255, 55), (0, 0, box_w, box_h), width=2, border_radius=16)
        self.screen.blit(box_surf, (box_x, box_y))
        
        # Game Title
        font_title = pygame.font.SysFont("Impact", 52)
        title_sh = font_title.render("SUBWAY SURFERS", True, (20, 10, 0))
        title_lbl = font_title.render("SUBWAY SURFERS", True, (255, 215, 0))
        self.screen.blit(title_sh, (self.screen.get_width()//2 - title_lbl.get_width()//2 + 2, box_y + 32))
        self.screen.blit(title_lbl, (self.screen.get_width()//2 - title_lbl.get_width()//2, box_y + 30))
        
        font_sub = pygame.font.SysFont("Arial", 18, bold=True)
        sub_lbl = font_sub.render("PSEUDO-3D RETRO EDITION", True, (0, 191, 255))
        self.screen.blit(sub_lbl, (self.screen.get_width()//2 - sub_lbl.get_width()//2, box_y + 88))
        
        # Draw Menu options
        options = ["START RUN", "CHARACTER SELECT", "COIN SHOP", "SETTINGS", "EXIT GAME"]
        font_opt = pygame.font.SysFont("Impact", 24)
        
        opt_y = box_y + 130
        for i, opt in enumerate(options):
            is_sel = i == self.menu_selected_idx
            bg_color = (255, 215, 0, 180) if is_sel else (255, 255, 255, 30)
            text_color = (40, 20, 0) if is_sel else (240, 240, 240)
            
            # Option button box
            btn_w, btn_h = 320, 46
            btn_x = (self.screen.get_width() - btn_w) // 2
            btn_surf = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
            pygame.draw.rect(btn_surf, bg_color, (0, 0, btn_w, btn_h), border_radius=8)
            if not is_sel:
                pygame.draw.rect(btn_surf, (255, 255, 255, 70), (0, 0, btn_w, btn_h), width=1, border_radius=8)
                
            self.screen.blit(btn_surf, (btn_x, opt_y))
            
            # Option label
            lbl = font_opt.render(opt, True, text_color)
            self.screen.blit(lbl, (self.screen.get_width()//2 - lbl.get_width()//2, opt_y + 8))
            
            # Select arrow micro-animation indicator
            if is_sel:
                arr_offset = int(4 * math.sin(pygame.time.get_ticks() * 0.01))
                arr_font = pygame.font.SysFont("Arial", 20, bold=True)
                arr_lbl = arr_font.render(">", True, (40, 20, 0))
                self.screen.blit(arr_lbl, (btn_x + 18 + arr_offset, opt_y + 11))
                
            opt_y += 62

        # Draw Left Panel: Your Stats
        stats_x = box_x - 345
        stats_y = box_y + 60
        stats_w, stats_h = 310, 270
        stats_surf = pygame.Surface((stats_w, stats_h), pygame.SRCALPHA)
        pygame.draw.rect(stats_surf, (255, 255, 255, 18), (0, 0, stats_w, stats_h), border_radius=12)
        pygame.draw.rect(stats_surf, (255, 255, 255, 55), (0, 0, stats_w, stats_h), width=2, border_radius=12)
        self.screen.blit(stats_surf, (stats_x, stats_y))
        
        font_p_title = pygame.font.SysFont("Impact", 24)
        lbl_p_title = font_p_title.render("YOUR STATS", True, (255, 215, 0))
        self.screen.blit(lbl_p_title, (stats_x + stats_w//2 - lbl_p_title.get_width()//2, stats_y + 15))
        
        font_stat = pygame.font.SysFont("Arial", 16, bold=True)
        self.screen.blit(font_stat.render("ALL-TIME HIGH SCORE:", True, (240, 240, 240)), (stats_x + 30, stats_y + 65))
        font_score_val = pygame.font.SysFont("Impact", 26)
        self.screen.blit(font_score_val.render(f"{self.high_score}", True, (255, 215, 0)), (stats_x + 30, stats_y + 88))
        
        self.screen.blit(font_stat.render("TOTAL COIN BANK:", True, (240, 240, 240)), (stats_x + 30, stats_y + 130))
        self.screen.blit(font_score_val.render(f"{self.coins_total}", True, (255, 165, 0)), (stats_x + 30, stats_y + 153))
        
        self.screen.blit(font_stat.render("UNLOCKED CHARACTERS:", True, (240, 240, 240)), (stats_x + 30, stats_y + 195))
        font_chars = pygame.font.SysFont("Arial", 14, italic=True)
        self.screen.blit(font_chars.render(", ".join(self.unlocked_characters), True, (0, 191, 255)), (stats_x + 30, stats_y + 220))

        # Draw Right Panel: Daily Missions
        self.draw_missions_panel(box_x + box_w + 35, box_y + 60, 310, 270)

    def draw_char_select_overlay(self):
        """Character selection screen with stats and descriptions."""
        dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        dim_surf.fill((10, 10, 25, 170))
        self.screen.blit(dim_surf, (0, 0))
        
        box_w, box_h = 600, 480
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        # Draw transparent frame
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 20), (0, 0, box_w, box_h), border_radius=16)
        pygame.draw.rect(box_surf, (255, 255, 255, 60), (0, 0, box_w, box_h), width=2, border_radius=16)
        self.screen.blit(box_surf, (box_x, box_y))
        
        # Title
        font_t = pygame.font.SysFont("Impact", 36)
        title = font_t.render("SELECT CHARACTER", True, (255, 255, 255))
        self.screen.blit(title, (self.screen.get_width()//2 - title.get_width()//2, box_y + 25))
        
        # Selectable characters
        char_names = list(CHARACTERS.keys())
        active_char_name = char_names[self.char_selected_idx]
        active_char = CHARACTERS[active_char_name]
        
        # Horizontal scroll view indicator
        font_c = pygame.font.SysFont("Impact", 44)
        c_lbl = font_c.render(active_char_name, True, active_char["primary_color"])
        self.screen.blit(c_lbl, (self.screen.get_width()//2 - c_lbl.get_width()//2, box_y + 90))
        
        # Draw selection arrows
        arrow_font = pygame.font.SysFont("Impact", 36)
        left_arr = arrow_font.render("<", True, (200, 200, 200) if self.char_selected_idx > 0 else (60, 60, 60))
        right_arr = arrow_font.render(">", True, (200, 200, 200) if self.char_selected_idx < len(char_names)-1 else (60, 60, 60))
        self.screen.blit(left_arr, (box_x + 50, box_y + 96))
        self.screen.blit(right_arr, (box_x + box_w - 70, box_y + 96))
        
        # Draw custom visual vector render of selected character in center box
        char_preview_y = box_y + 260
        # Draw mockup player object preview
        preview_player = Player()
        preview_player.set_character(active_char_name)
        preview_player.update(0.016, 10.0) # animate limbs
        
        # Blit vector preview in box
        self.renderer.draw_player(preview_player)
        
        # Draw description text or lock details
        is_locked = active_char_name not in self.unlocked_characters
        if is_locked:
            # Semi-transparent lock overlay over the description area
            lock_overlay = pygame.Surface((box_w - 40, 160), pygame.SRCALPHA)
            lock_overlay.fill((10, 10, 20, 190))
            self.screen.blit(lock_overlay, (box_x + 20, box_y + 270))
            
            lock_cx = self.screen.get_width() // 2
            lock_cy = box_y + 290
            
            # Draw Lock Icon
            pygame.draw.rect(self.screen, (220, 220, 220), (lock_cx - 15, lock_cy, 30, 22), border_radius=3)
            pygame.draw.circle(self.screen, (180, 180, 180), (lock_cx, lock_cy), 11, width=3)
            pygame.draw.rect(self.screen, (10, 10, 20), (lock_cx - 11, lock_cy, 22, 6)) # cover shackle bottom
            
            # Display price in gold
            font_p = pygame.font.SysFont("Impact", 24)
            price_str = f"LOCKED: {active_char['cost']} COINS"
            price_lbl = font_p.render(price_str, True, (255, 215, 0))
            self.screen.blit(price_lbl, (self.screen.get_width()//2 - price_lbl.get_width()//2, lock_cy + 30))
            
            # Action suggestion
            font_act = pygame.font.SysFont("Arial", 14, bold=True)
            if self.coins_total >= active_char["cost"]:
                act_str = "Press ENTER or SPACE to Purchase & Unlock!"
                act_col = (57, 255, 20)
            else:
                act_str = f"Need {active_char['cost'] - self.coins_total} more Coins to Unlock!"
                act_col = (255, 69, 0)
            act_lbl = font_act.render(act_str, True, act_col)
            self.screen.blit(act_lbl, (self.screen.get_width()//2 - act_lbl.get_width()//2, lock_cy + 65))
            
            inst_str = "Press LEFT/RIGHT to scroll, ENTER to purchase, ESC to return"
        else:
            font_d = pygame.font.SysFont("Arial", 16, italic=True)
            desc_lbl = font_d.render(active_char["description"], True, (220, 220, 220))
            self.screen.blit(desc_lbl, (self.screen.get_width()//2 - desc_lbl.get_width()//2, box_y + 360))
            
            inst_str = "Press LEFT/RIGHT to select, ENTER to play, ESC to return"
            
        # Instructions
        font_i = pygame.font.SysFont("Arial", 14)
        inst_lbl = font_i.render(inst_str, True, (160, 160, 160))
        self.screen.blit(inst_lbl, (self.screen.get_width()//2 - inst_lbl.get_width()//2, box_y + 440))

    def draw_paused_overlay(self):
        """Paused popup modal screen."""
        dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        dim_surf.fill((10, 10, 10, 180))
        self.screen.blit(dim_surf, (0, 0))
        
        box_w, box_h = 360, 360
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 22), (0, 0, box_w, box_h), border_radius=12)
        pygame.draw.rect(box_surf, (255, 255, 255, 60), (0, 0, box_w, box_h), width=2, border_radius=12)
        self.screen.blit(box_surf, (box_x, box_y))
        
        font_p = pygame.font.SysFont("Impact", 46)
        p_lbl = font_p.render("GAME PAUSED", True, (255, 255, 255))
        self.screen.blit(p_lbl, (self.screen.get_width()//2 - p_lbl.get_width()//2, box_y + 30))
        
        # Pause options
        options = ["RESUME", "RESTART", "MAIN MENU"]
        font_opt = pygame.font.SysFont("Impact", 24)
        
        opt_y = box_y + 120
        for i, opt in enumerate(options):
            is_sel = i == self.menu_selected_idx
            bg = (255, 215, 0, 180) if is_sel else (255, 255, 255, 30)
            tx = (40, 20, 0) if is_sel else (240, 240, 240)
            
            btn_w, btn_h = 240, 48
            btn_x = (self.screen.get_width() - btn_w) // 2
            btn_surf = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
            pygame.draw.rect(btn_surf, bg, (0, 0, btn_w, btn_h), border_radius=6)
            self.screen.blit(btn_surf, (btn_x, opt_y))
            
            lbl = font_opt.render(opt, True, tx)
            self.screen.blit(lbl, (self.screen.get_width()//2 - lbl.get_width()//2, opt_y + 10))
            opt_y += 66

        # Draw Side Panel: Daily Missions
        self.draw_missions_panel(box_x + box_w + 35, box_y + 40, 310, 270)

    def draw_game_over_overlay(self):
        """Game over popup displaying final scores and saving records."""
        if getattr(self.player, "death_cause", "") == "inspector":
            self.renderer.draw_catch_silhouette()
        else:
            dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
            dim_surf.fill((40, 10, 10, 195))
            self.screen.blit(dim_surf, (0, 0))
        
        box_w, box_h = 420, 420
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 18), (0, 0, box_w, box_h), border_radius=16)
        pygame.draw.rect(box_surf, (255, 255, 255, 50), (0, 0, box_w, box_h), width=2, border_radius=16)
        self.screen.blit(box_surf, (box_x, box_y))
        
        font_go = pygame.font.SysFont("Impact", 48)
        go_lbl = font_go.render("GAME OVER", True, (255, 69, 0))
        self.screen.blit(go_lbl, (self.screen.get_width()//2 - go_lbl.get_width()//2, box_y + 24))
        
        # Stats
        font_s = pygame.font.SysFont("Arial", 18, bold=True)
        score_lbl = font_s.render(f"FINAL SCORE: {self.score}", True, (255, 255, 255))
        coins_lbl = font_s.render(f"COINS COLLECTED: {self.coins}", True, (255, 215, 0))
        dist_lbl = font_s.render(f"DISTANCE TRAVELED: {int(self.distance)} m", True, (0, 191, 255))
        
        self.screen.blit(score_lbl, (self.screen.get_width()//2 - score_lbl.get_width()//2, box_y + 95))
        self.screen.blit(coins_lbl, (self.screen.get_width()//2 - coins_lbl.get_width()//2, box_y + 125))
        self.screen.blit(dist_lbl, (self.screen.get_width()//2 - dist_lbl.get_width()//2, box_y + 155))
        
        # High Score banner
        if self.score >= self.high_score and self.score > 0:
            font_record = pygame.font.SysFont("Impact", 20)
            rec_lbl = font_record.render("NEW HIGH SCORE RECORD!", True, (255, 215, 0))
            pygame.draw.rect(self.screen, (100, 30, 0), (box_x + 60, box_y + 190, box_w - 120, 32), border_radius=4)
            self.screen.blit(rec_lbl, (self.screen.get_width()//2 - rec_lbl.get_width()//2, box_y + 194))
        else:
            hs_lbl = font_s.render(f"HIGH SCORE: {self.high_score}", True, (200, 200, 200))
            self.screen.blit(hs_lbl, (self.screen.get_width()//2 - hs_lbl.get_width()//2, box_y + 196))
            
        # Options
        options = ["RUN AGAIN", "MAIN MENU"]
        font_opt = pygame.font.SysFont("Impact", 24)
        
        opt_y = box_y + 250
        for i, opt in enumerate(options):
            is_sel = i == self.menu_selected_idx
            bg = (255, 215, 0, 180) if is_sel else (255, 255, 255, 30)
            tx = (40, 20, 0) if is_sel else (240, 240, 240)
            
            btn_w, btn_h = 240, 48
            btn_x = (self.screen.get_width() - btn_w) // 2
            btn_surf = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
            pygame.draw.rect(btn_surf, bg, (0, 0, btn_w, btn_h), border_radius=6)
            self.screen.blit(btn_surf, (btn_x, opt_y))
            
            lbl = font_opt.render(opt, True, tx)
            self.screen.blit(lbl, (self.screen.get_width()//2 - lbl.get_width()//2, opt_y + 10))
            opt_y += 66

        # Draw Side Panel: Daily Missions
        self.draw_missions_panel(box_x + box_w + 35, box_y + 70, 310, 270)

    def draw_settings_overlay(self):
        """Settings window for sound toggles and guidelines."""
        dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        dim_surf.fill((15, 15, 30, 160))
        self.screen.blit(dim_surf, (0, 0))
        
        box_w, box_h = 440, 400
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 22), (0, 0, box_w, box_h), border_radius=16)
        pygame.draw.rect(box_surf, (255, 255, 255, 60), (0, 0, box_w, box_h), width=2, border_radius=16)
        self.screen.blit(box_surf, (box_x, box_y))
        
        font_title = pygame.font.SysFont("Impact", 36)
        t_lbl = font_title.render("GAME SETTINGS", True, (255, 255, 255))
        self.screen.blit(t_lbl, (self.screen.get_width()//2 - t_lbl.get_width()//2, box_y + 30))
        
        # Audio setting option
        sound_status = "ENABLED" if self.audio.enabled else "DISABLED"
        sound_color = (0, 255, 127) if self.audio.enabled else (220, 20, 60)
        
        font_opt = pygame.font.SysFont("Impact", 24)
        
        # Options: Toggle Sound, Back
        options_labels = [f"SOUND: {sound_status}", "BACK TO MENU"]
        
        opt_y = box_y + 120
        for i, lbl_str in enumerate(options_labels):
            is_sel = i == self.settings_selected_idx
            bg = (255, 215, 0, 180) if is_sel else (255, 255, 255, 30)
            tx = (40, 20, 0) if is_sel else (240, 240, 240)
            
            btn_w, btn_h = 280, 50
            btn_x = (self.screen.get_width() - btn_w) // 2
            btn_surf = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
            pygame.draw.rect(btn_surf, bg, (0, 0, btn_w, btn_h), border_radius=8)
            self.screen.blit(btn_surf, (btn_x, opt_y))
            
            # Print setting option label
            if i == 0:
                # Color code status label
                lbl_left = font_opt.render("SOUND: ", True, (40, 20, 0) if is_sel else (240, 240, 240))
                lbl_status = font_opt.render(sound_status, True, (0, 100, 50) if is_sel else sound_color)
                total_w = lbl_left.get_width() + lbl_status.get_width()
                start_x = self.screen.get_width() // 2 - total_w // 2
                self.screen.blit(lbl_left, (start_x, opt_y + 10))
                self.screen.blit(lbl_status, (start_x + lbl_left.get_width(), opt_y + 10))
            else:
                lbl = font_opt.render(lbl_str, True, tx)
                self.screen.blit(lbl, (self.screen.get_width()//2 - lbl.get_width()//2, opt_y + 10))
                
            opt_y += 72
            
        # Draw controls guide at bottom
        font_guide = pygame.font.SysFont("Arial", 15, bold=True)
        font_detail = pygame.font.SysFont("Arial", 14)
        
        gx = box_x + 40
        gy = box_y + 270
        self.screen.blit(font_guide.render("CONTROLS:", True, (255, 215, 0)), (gx, gy))
        self.screen.blit(font_detail.render("- Move left/right: Left/Right Arrow Keys or A/D", True, (220, 220, 220)), (gx, gy + 22))
        self.screen.blit(font_detail.render("- Jump: Up Arrow, W, or Spacebar", True, (220, 220, 220)), (gx, gy + 42))
        self.screen.blit(font_detail.render("- Slide: Down Arrow or S", True, (220, 220, 220)), (gx, gy + 62))

    def draw_shop_overlay(self):
        """Renders the Shop menu overlay with items to purchase using accumulated coins."""
        dim_surf = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        dim_surf.fill((10, 15, 30, 180))
        self.screen.blit(dim_surf, (0, 0))
        
        box_w, box_h = 500, 460
        box_x = (self.screen.get_width() - box_w) // 2
        box_y = (self.screen.get_height() - box_h) // 2
        
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 20), (0, 0, box_w, box_h), border_radius=16)
        pygame.draw.rect(box_surf, (255, 255, 255, 60), (0, 0, box_w, box_h), width=2, border_radius=16)
        self.screen.blit(box_surf, (box_x, box_y))
        
        # Title
        font_t = pygame.font.SysFont("Impact", 38)
        title = font_t.render("COIN SHOP", True, (255, 215, 0))
        self.screen.blit(title, (self.screen.get_width()//2 - title.get_width()//2, box_y + 20))
        
        # Display player's balances
        font_bal = pygame.font.SysFont("Arial", 16, bold=True)
        bal_str = f"Your Coins: {self.coins_total}     Hoverboards: {self.player.hoverboards_count}"
        bal_lbl = font_bal.render(bal_str, True, (240, 240, 240))
        self.screen.blit(bal_lbl, (self.screen.get_width()//2 - bal_lbl.get_width()//2, box_y + 70))
        
        # Shop Options
        shop_items = [
            {"name": "Hoverboard (x1)", "cost": 80, "type": "board"},
            {"name": "Unlock Tricky", "cost": 300, "type": "char", "char_name": "Tricky"},
            {"name": "Unlock Spike", "cost": 800, "type": "char", "char_name": "Spike"},
            {"name": "BACK TO MENU", "cost": 0, "type": "back"}
        ]
        
        font_item = pygame.font.SysFont("Impact", 22)
        font_cost = pygame.font.SysFont("Impact", 18)
        
        opt_y = box_y + 115
        for i, item in enumerate(shop_items):
            is_sel = i == self.menu_selected_idx
            bg = (255, 215, 0, 180) if is_sel else (255, 255, 255, 30)
            tx = (40, 20, 0) if is_sel else (240, 240, 240)
            
            btn_w, btn_h = 380, 56
            btn_x = (self.screen.get_width() - btn_w) // 2
            btn_surf = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
            pygame.draw.rect(btn_surf, bg, (0, 0, btn_w, btn_h), border_radius=8)
            self.screen.blit(btn_surf, (btn_x, opt_y))
            
            if item["type"] == "back":
                lbl = font_item.render(item["name"], True, tx)
                self.screen.blit(lbl, (self.screen.get_width()//2 - lbl.get_width()//2, opt_y + 16))
            else:
                status_str = ""
                
                if item["type"] == "char":
                    unlocked = item["char_name"] in self.unlocked_characters
                    if unlocked:
                        status_str = "OWNED"
                    else:
                        status_str = f"{item['cost']} COINS"
                else: # board
                    status_str = f"{item['cost']} COINS"
                
                lbl_name = font_item.render(item["name"], True, tx)
                self.screen.blit(lbl_name, (btn_x + 20, opt_y + 16))
                
                status_color = (0, 120, 0) if (is_sel and status_str == "OWNED") else ((100, 255, 100) if status_str == "OWNED" else (tx))
                lbl_status = font_cost.render(status_str, True, status_color)
                self.screen.blit(lbl_status, (btn_x + btn_w - lbl_status.get_width() - 20, opt_y + 18))
                
            opt_y += 72
            
        # Draw navigation guide
        font_guide = pygame.font.SysFont("Arial", 14)
        guide_lbl = font_guide.render("Press UP/DOWN to navigate, ENTER to purchase / select, ESC to exit", True, (160, 160, 160))
        self.screen.blit(guide_lbl, (self.screen.get_width()//2 - guide_lbl.get_width()//2, box_y + 420))

    def update_missions(self, event_type: str, amount: int = 1):
        """Ticks mission progression and awards rewards instantly on completion."""
        for m in self.active_missions:
            if m["completed"]:
                continue
                
            if event_type == "coin" and m["id"] == "coins_run":
                m["current"] = self.coins
            elif event_type == "distance" and m["id"] == "distance_run":
                m["current"] = max(m["current"], int(self.distance))
            elif event_type == "hoverboard" and m["id"] == "hoverboard_use":
                m["current"] += amount
                
            # Check completion
            if m["current"] >= m["target"]:
                m["completed"] = True
                if m["reward_type"] == "coins":
                    self.coins_total += m["reward"]
                elif m["reward_type"] == "hoverboards":
                    self.player.hoverboards_count += m["reward"]
                self.save_high_score()
                self.audio.play_sound("powerup")

    def refresh_completed_missions(self):
        """Replaces completed missions with new ones from the template pool."""
        templates = [
            {"id": "coins_run", "description": "Collect 80 coins in a run", "target": 80, "reward": 150, "reward_type": "coins"},
            {"id": "coins_run", "description": "Collect 150 coins in a run", "target": 150, "reward": 300, "reward_type": "coins"},
            {"id": "distance_run", "description": "Run 1000 meters in a run", "target": 1000, "reward": 200, "reward_type": "coins"},
            {"id": "distance_run", "description": "Run 2000 meters in a run", "target": 2000, "reward": 400, "reward_type": "coins"},
            {"id": "hoverboard_use", "description": "Use 2 hoverboards in a run", "target": 2, "reward": 3, "reward_type": "hoverboards"},
            {"id": "hoverboard_use", "description": "Use 3 hoverboards in a run", "target": 3, "reward": 5, "reward_type": "hoverboards"}
        ]
        
        has_changed = False
        for idx, m in enumerate(self.active_missions):
            if m["completed"]:
                active_keys = [act["id"] + str(act["target"]) for act in self.active_missions]
                valid_templates = [t for t in templates if (t["id"] + str(t["target"])) not in active_keys]
                
                if valid_templates:
                    new_t = random.choice(valid_templates)
                    self.active_missions[idx] = {
                        "id": new_t["id"],
                        "description": new_t["description"],
                        "target": new_t["target"],
                        "current": 0,
                        "reward": new_t["reward"],
                        "reward_type": new_t["reward_type"],
                        "completed": False
                    }
                    has_changed = True
                    
        if has_changed:
            self.save_high_score()

    def draw_missions_panel(self, x: int, y: int, w: int, h: int):
        """Draws the Daily Missions progress panel on menu screens."""
        box_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(box_surf, (255, 255, 255, 18), (0, 0, w, h), border_radius=12)
        pygame.draw.rect(box_surf, (255, 255, 255, 55), (0, 0, w, h), width=2, border_radius=12)
        self.screen.blit(box_surf, (x, y))
        
        font_title = pygame.font.SysFont("Impact", 24)
        lbl_title = font_title.render("DAILY MISSIONS", True, (0, 191, 255))
        self.screen.blit(lbl_title, (x + w//2 - lbl_title.get_width()//2, y + 15))
        
        font_desc = pygame.font.SysFont("Arial", 14, bold=True)
        font_progress = pygame.font.SysFont("Arial", 12)
        
        my = y + 55
        for m in self.active_missions:
            bullet_color = (57, 255, 20) if m["completed"] else (200, 200, 200)
            pygame.draw.circle(self.screen, bullet_color, (x + 25, my + 10), 6)
            if m["completed"]:
                pygame.draw.line(self.screen, (10, 10, 10), (x + 22, my + 10), (x + 25, my + 13), 2)
                pygame.draw.line(self.screen, (10, 10, 10), (x + 25, my + 13), (x + 29, my + 7), 2)
                
            desc_text = m["description"]
            desc_lbl = font_desc.render(desc_text, True, (255, 255, 255) if not m["completed"] else (160, 160, 160))
            self.screen.blit(desc_lbl, (x + 40, my))
            
            progress_w = w - 80
            pygame.draw.rect(self.screen, (30, 30, 30), (x + 40, my + 20, progress_w, 8), border_radius=2)
            pct = min(1.0, max(0.0, m["current"] / m["target"]))
            fill_color = (0, 255, 127) if m["completed"] else (255, 165, 0)
            pygame.draw.rect(self.screen, fill_color, (x + 40, my + 20, int(progress_w * pct), 8), border_radius=2)
            
            reward_str = f"+{m['reward']} Coins" if m["reward_type"] == "coins" else f"+{m['reward']} Boards"
            stat_str = f"{m['current']}/{m['target']}  ({reward_str})" if not m["completed"] else f"COMPLETED! ({reward_str})"
            stat_color = (0, 255, 127) if m["completed"] else (200, 200, 200)
            stat_lbl = font_progress.render(stat_str, True, stat_color)
            self.screen.blit(stat_lbl, (x + 40, my + 32))
            
            my += 60
