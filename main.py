import pygame
import sys
from settings import DEFAULT_WIDTH, DEFAULT_HEIGHT, FPS
from game import GameManager

def main():
    # Initialize Pygame subsystems
    pygame.init()
    
    # Configure main screen with Resizable window flag support
    screen = pygame.display.set_mode((DEFAULT_WIDTH, DEFAULT_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("Subway Surfers 3D - Retro Edition")
    
    # Set app window icon (Procedurally generated visual)
    try:
        icon_surf = pygame.Surface((32, 32))
        icon_surf.fill((255, 215, 0)) # Gold base
        pygame.draw.circle(icon_surf, (218, 165, 32), (16, 16), 12, 2)
        pygame.display.set_icon(icon_surf)
    except Exception:
        pass # Fallback if set_icon fails
        
    clock = pygame.time.Clock()
    
    # Initialize game coordinator manager
    game_manager = GameManager(screen)
    
    running = True
    while running:
        # Calculate Delta-Time in seconds
        # Tick at maximum 60 FPS
        dt = clock.tick(FPS) / 1000.0
        
        # Clamp delta-time to avoid physics glitches during lag spikes or window focus loss
        dt = min(dt, 0.1)
        
        # 1. Event Polling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                
            elif event.type == pygame.VIDEORESIZE:
                # Handle window resizing
                new_width, new_height = event.w, event.h
                screen = pygame.display.set_mode((new_width, new_height), pygame.RESIZABLE)
                game_manager.renderer.handle_resize(new_width, new_height)
                
            else:
                # Redirect input keystrokes
                game_manager.handle_input(event)

        # 2. Logic Updates
        game_manager.update(dt)
        
        # 3. Graphics Buffer Render
        game_manager.draw()
        
        # 4. Swap Screen Buffers
        pygame.display.flip()
        
    # Stop sound and terminate safely
    game_manager.audio.stop_music()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
