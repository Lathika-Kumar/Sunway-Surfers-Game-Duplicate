import random
from typing import List, Optional
from settings import SEGMENT_LENGTH, MAX_ACTIVE_SEGMENTS, Z_MAX
from obstacle import Obstacle, LowBarrier, HighBarrier, Train
from coin import Coin
from powerup import PowerUp

class TrackSegment:
    """Represents a discrete longitudinal block of the runner track containing gameplay items."""
    
    def __init__(self, z_start: float) -> None:
        self.z_start: float = z_start
        self.length: float = SEGMENT_LENGTH
        self.obstacles: List[Obstacle] = []
        self.coins: List[Coin] = []
        self.powerups: List[PowerUp] = []
        self.is_active: bool = True

    def clear(self) -> None:
        """Deactivates all items in this segment and clears lists, returning them to pools."""
        for obs in self.obstacles:
            obs.is_active = False
        for coin in self.coins:
            coin.is_active = False
        for pu in self.powerups:
            pu.is_active = False
            
        self.obstacles.clear()
        self.coins.clear()
        self.powerups.clear()

    def update(self, dt: float, game_speed: float) -> None:
        """Scrolls the segment and its contents backwards relative to the player."""
        self.z_start -= game_speed * dt
        
        # Update obstacles (trains can have their own speed)
        for obs in self.obstacles:
            if obs.is_active:
                obs.update(dt, game_speed)
                
        # Update coins (rotation, magnet attractions)
        # Note: Coin magnet physics is triggered in game.py and calculated within the coin update itself
        for coin in self.coins:
            if coin.is_active:
                # We update coins in game.py to provide player coordinates, 
                # but we'll do a basic update here just in case.
                pass

        # Update powerups
        for pu in self.powerups:
            if pu.is_active:
                pu.update(dt, game_speed)

    def generate_content(self, z_start: float, difficulty_speed: float, 
                         player_jetpack_active: bool, track_manager: 'TrackManager') -> None:
        """Procedurally populates the segment with obstacles, coins, and powerups."""
        self.clear()
        self.z_start = z_start
        self.is_active = True
        
        # 1. Sky mode during jetpack flight
        if player_jetpack_active:
            lane = random.choice([-1.0, 0.0, 1.0])
            for i in range(5):
                coin = track_manager.get_inactive_coin()
                if coin:
                    coin.reset(lane, self.z_start + i * 3.5, 5.2)
                    self.coins.append(coin)
            return

        # Empty segment at start or with small random chance
        if self.z_start < 25.0 or random.random() < 0.1:
            return

        # 2. Select procedural configuration
        layout = random.choices(
            ["one_obstacle", "two_obstacles", "train_ramp", "only_coins"],
            weights=[35, 40, 15, 10]
        )[0]
        
        lanes = [-1.0, 0.0, 1.0]
        random.shuffle(lanes)
        
        if layout == "one_obstacle":
            block_lane = lanes[0]
            obs_type = random.choices(["LOW_BARRIER", "HIGH_BARRIER", "TRAIN"], weights=[40, 40, 20])[0]
            obs = track_manager.get_inactive_obstacle(obs_type)
            if obs:
                # Spawn obstacle halfway in the segment
                obs.reset(block_lane, self.z_start + 10.0, 0.0)
                # Moving train check
                if obs_type == "TRAIN" and difficulty_speed > 28.0 and random.random() < 0.35:
                    obs.speed = random.uniform(6.0, 12.0)
                    obs.is_moving = True
                    obs.has_ramp = False
                self.obstacles.append(obs)
                
            # Spawn coin stream in second lane
            self.spawn_coin_chain(lanes[1], self.z_start, track_manager)
            
            # Spawn power-up in third lane
            if random.random() < 0.15:
                pu = track_manager.get_inactive_powerup()
                if pu:
                    pu.reset(lanes[2], self.z_start + 5.0, 0.6, 
                             random.choice(["magnet", "shield", "double_coin", "hoverboard", "sneakers", "jetpack"]))
                    self.powerups.append(pu)
                    
        elif layout == "two_obstacles":
            block_lane1 = lanes[0]
            block_lane2 = lanes[1]
            open_lane = lanes[2]
            
            type1 = random.choices(["LOW_BARRIER", "HIGH_BARRIER", "TRAIN"], weights=[45, 45, 10])[0]
            obs1 = track_manager.get_inactive_obstacle(type1)
            if obs1:
                obs1.reset(block_lane1, self.z_start + 7.0, 0.0)
                self.obstacles.append(obs1)
                
            type2 = random.choices(["LOW_BARRIER", "HIGH_BARRIER"], weights=[50, 50])[0]
            obs2 = track_manager.get_inactive_obstacle(type2)
            if obs2:
                obs2.reset(block_lane2, self.z_start + 13.0, 0.0)
                self.obstacles.append(obs2)
                
            self.spawn_coin_chain(open_lane, self.z_start, track_manager)
            
            # 10% chance to put a powerup on top of a low barrier or open lane
            if random.random() < 0.10:
                pu = track_manager.get_inactive_powerup()
                if pu:
                    pu.reset(open_lane, self.z_start + 5.0, 0.6, 
                             random.choice(["magnet", "shield", "double_coin", "hoverboard", "sneakers", "jetpack"]))
                    self.powerups.append(pu)
                    
        elif layout == "train_ramp":
            train_lane = lanes[0]
            other_lane = lanes[1]
            open_lane = lanes[2]
            
            train_ramp = track_manager.get_inactive_obstacle("TRAIN")
            if train_ramp:
                # Force ramp on
                train_ramp.reset_train(train_lane, self.z_start + 4.0, 0.0)
                train_ramp.has_ramp = True
                self.obstacles.append(train_ramp)
                
                # Coins on the roof
                for i in range(4):
                    coin = track_manager.get_inactive_coin()
                    if coin:
                        # Roof height is 2.8
                        coin.reset(train_lane, self.z_start + 4.0 + 3.0 + i * 3.0, 2.8 + 0.4)
                        self.coins.append(coin)
                        
            # Block second lane with low/high barrier
            obs_other = track_manager.get_inactive_obstacle(random.choice(["LOW_BARRIER", "HIGH_BARRIER"]))
            if obs_other:
                obs_other.reset(other_lane, self.z_start + 10.0, 0.0)
                self.obstacles.append(obs_other)
                
        elif layout == "only_coins":
            self.spawn_coin_chain(lanes[0], self.z_start, track_manager)
            if random.random() < 0.5:
                self.spawn_coin_chain(lanes[1], self.z_start + 5.0, track_manager)

    def spawn_coin_chain(self, lane: float, z_base: float, track_manager: 'TrackManager') -> None:
        """Helper to append a chain of coins to this segment."""
        chain_len = random.randint(4, 7)
        is_arch = random.random() < 0.35
        for i in range(chain_len):
            coin = track_manager.get_inactive_coin()
            if coin:
                z_pos = z_base + i * 3.0
                if is_arch:
                    peak = chain_len / 2.0
                    t = i - peak
                    y_pos = 0.5 + max(0.0, 1.8 * (1.0 - (t / peak)**2))
                else:
                    y_pos = 0.5
                coin.reset(lane, z_pos, y_pos)
                self.coins.append(coin)


class TrackManager:
    """Manages the endless scroll, pooling, and state ticks of track segments."""
    
    def __init__(self) -> None:
        # Pre-allocate resources to avoid allocations at runtime
        self.obstacle_pool: dict = {
            "LOW_BARRIER": [LowBarrier() for _ in range(16)],
            "HIGH_BARRIER": [HighBarrier() for _ in range(16)],
            "TRAIN": [Train() for _ in range(12)]
        }
        self.coin_pool: List[Coin] = [Coin() for _ in range(120)]
        self.powerup_pool: List[PowerUp] = [PowerUp() for _ in range(15)]
        
        # Pre-allocate segment objects
        self.active_segments: List[TrackSegment] = []
        self.segment_pool: List[TrackSegment] = [TrackSegment(z_start=0.0) for _ in range(MAX_ACTIVE_SEGMENTS + 2)]
        
        self.reset()

    def reset(self) -> None:
        """Re-initializes track segments at startup or restart."""
        # Deactivate all pool contents
        for list_obs in self.obstacle_pool.values():
            for obs in list_obs:
                obs.is_active = False
        for coin in self.coin_pool:
            coin.is_active = False
        for pu in self.powerup_pool:
            pu.is_active = False

        self.active_segments.clear()
        
        # Place initial segments sequentially starting at Z = 0
        for i in range(MAX_ACTIVE_SEGMENTS):
            seg = self.segment_pool[i]
            z_start = i * SEGMENT_LENGTH
            # Populate segment contents (first segment is empty)
            seg.generate_content(z_start, 22.0, False, self)
            self.active_segments.append(seg)

    def update(self, dt: float, game_speed: float, player_jetpack_active: bool) -> None:
        """Updates and scrolls active segments, recycling them when they pass behind the camera."""
        # 1. Update and scroll all active segments
        for seg in self.active_segments:
            seg.update(dt, game_speed)
            
        # 2. Recycle segments that have moved past the player camera (Z < -15.0)
        # We process the front segment of our list
        while len(self.active_segments) > 0 and (self.active_segments[0].z_start + SEGMENT_LENGTH < -15.0):
            old_seg = self.active_segments.pop(0)
            old_seg.clear() # return elements to pool
            
            # Append to the end of the chain
            new_z = self.active_segments[-1].z_start + SEGMENT_LENGTH
            old_seg.generate_content(new_z, game_speed, player_jetpack_active, self)
            self.active_segments.append(old_seg)

    def get_inactive_obstacle(self, otype: str) -> Optional[Obstacle]:
        """Finds and returns an inactive obstacle from the pool."""
        pool = self.obstacle_pool.get(otype)
        if pool:
            for obs in pool:
                if not obs.is_active:
                    return obs
        return None

    def get_inactive_coin(self) -> Optional[Coin]:
        """Finds and returns an inactive coin from the pool."""
        for coin in self.coin_pool:
            if not coin.is_active:
                return coin
        return None

    def get_inactive_powerup(self) -> Optional[PowerUp]:
        """Finds and returns an inactive power-up from the pool."""
        for pu in self.powerup_pool:
            if not pu.is_active:
                return pu
        return None

    def get_all_active_obstacles(self) -> List[Obstacle]:
        """Gathers active obstacles across all loaded segments."""
        out = []
        for seg in self.active_segments:
            for obs in seg.obstacles:
                if obs.is_active:
                    out.append(obs)
        return out

    def get_all_active_coins(self) -> List[Coin]:
        """Gathers active coins across all loaded segments."""
        out = []
        for seg in self.active_segments:
            for coin in seg.coins:
                if coin.is_active:
                    out.append(coin)
        return out

    def get_all_active_powerups(self) -> List[PowerUp]:
        """Gathers active powerups across all loaded segments."""
        out = []
        for seg in self.active_segments:
            for pu in seg.powerups:
                if pu.is_active:
                    out.append(pu)
        return out
