import random
from typing import List, Tuple
from settings import PARTICLE_POOL_SIZE

class Particle:
    """Represents a single particle recycled via object pooling in pseudo-3D space."""
    
    def __init__(self) -> None:
        self.is_active: bool = False
        self.lane: float = 0.0
        self.z: float = 0.0
        self.y: float = 0.0
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.vz: float = 0.0
        self.color: Tuple[int, int, int] = (255, 255, 255)
        self.size: float = 2.0
        self.life: float = 0.0
        self.max_life: float = 1.0
        self.type: str = "dust" # "dust", "coin", "spark", "hoverboard", "spray"

    def reset(self, lane: float, z: float, y: float, vx: float, vy: float, vz: float, 
              color: Tuple[int, int, int], size: float, max_life: float, ptype: str) -> None:
        """Resets the particle properties to reactivate it."""
        self.lane = lane
        self.z = z
        self.y = y
        self.vx = vx
        self.vy = vy
        self.vz = vz
        self.color = color
        self.size = size
        self.life = max_life
        self.max_life = max_life
        self.type = ptype
        self.is_active = True

    def update(self, dt: float, game_speed: float) -> None:
        """Updates particle coordinates in 3D space, applying gravity and lifespan decay."""
        self.life -= dt
        if self.life <= 0:
            self.is_active = False
            return
            
        # Move in 3D
        self.lane += self.vx * dt
        self.y += self.vy * dt
        self.z += (self.vz - game_speed) * dt # Drift backwards with the track speed
        
        # Apply gravity to heavier particles (sparks, coins, hoverboard shards)
        if self.type in ["spark", "coin", "hoverboard", "shattered"]:
            self.vy -= 9.8 * dt


class ParticleManager:
    """Manages a fixed pool of particles, ensuring zero runtime allocations."""
    
    def __init__(self) -> None:
        self.pool: List[Particle] = [Particle() for _ in range(PARTICLE_POOL_SIZE)]

    def update(self, dt: float, game_speed: float) -> None:
        """Ticks active particles."""
        for p in self.pool:
            if p.is_active:
                p.update(dt, game_speed)

    def spawn_particle_burst(self, lane: float, z: float, y: float, count: int, 
                             ptype: str, color: Tuple[int, int, int], size: float = 4.0) -> None:
        """Finds inactive particles in the pool and activates them in a random burst."""
        for _ in range(count):
            activated = False
            for p in self.pool:
                if not p.is_active:
                    # Randomize directions based on particle type
                    vx = random.uniform(-1.0, 1.0)
                    vy = random.uniform(1.2, 7.0) if ptype in ["coin", "spark", "hoverboard", "spray"] else random.uniform(0.2, 1.5)
                    vz = random.uniform(-6.0, 6.0)
                    life = random.uniform(0.3, 0.9)
                    
                    p.reset(
                        lane=lane, z=z, y=y,
                        vx=vx, vy=vy, vz=vz,
                        color=color, size=size, max_life=life, ptype=ptype
                    )
                    activated = True
                    break
            if not activated:
                # Pool is exhausted
                break

    def spawn_rain_drops(self, count: int) -> None:
        """Spawns rain drop particles falling from the sky in front of the camera."""
        for _ in range(count):
            for p in self.pool:
                if not p.is_active:
                    lane = random.uniform(-2.2, 2.2)
                    z = random.uniform(0.1, 40.0)
                    y = 8.0 # Sky height
                    # Slightly slanted downwards speed
                    vx = random.uniform(-0.1, 0.1)
                    vy = random.uniform(-16.0, -11.0)
                    vz = 0.0
                    p.reset(
                        lane=lane, z=z, y=y,
                        vx=vx, vy=vy, vz=vz,
                        color=(150, 185, 220), size=1.5, max_life=0.8, ptype="rain"
                    )
                    break

    def spawn_rainbow_exhaust(self, lane: float, z: float, y: float) -> None:
        """Spawns rainbow-colored exhaust smoke particles behind the player."""
        import colorsys
        import pygame
        ticks = pygame.time.get_ticks()
        h = (ticks * 0.002) % 1.0
        r_val, g_val, b_val = [int(x * 255) for x in colorsys.hsv_to_rgb(h, 1.0, 1.0)]
        
        # Left exhaust cylinder
        for p in self.pool:
            if not p.is_active:
                p.reset(
                    lane=lane - 0.10 + random.uniform(-0.04, 0.04), z=z, y=y,
                    vx=random.uniform(-0.3, 0.3), vy=random.uniform(-4.0, -1.5), vz=random.uniform(-2.0, 1.0),
                    color=(r_val, g_val, b_val), size=3.0, max_life=random.uniform(0.3, 0.6), ptype="rainbow"
                )
                break
                
        # Right exhaust cylinder
        for p in self.pool:
            if not p.is_active:
                p.reset(
                    lane=lane + 0.10 + random.uniform(-0.04, 0.04), z=z, y=y,
                    vx=random.uniform(-0.3, 0.3), vy=random.uniform(-4.0, -1.5), vz=random.uniform(-2.0, 1.0),
                    color=(r_val, g_val, b_val), size=3.0, max_life=random.uniform(0.3, 0.6), ptype="rainbow"
                )
                break

    def get_active_particles(self) -> List[Particle]:
        """Returns currently active particles in depth-sorting compatible format."""
        return [p for p in self.pool if p.is_active]

    def reset_pool(self) -> None:
        """Deactivates all particles."""
        for p in self.pool:
            p.is_active = False
