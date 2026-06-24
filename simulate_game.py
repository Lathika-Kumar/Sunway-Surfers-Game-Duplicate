import os
import pygame
import sys

# Force headless dummy video driver before pygame init
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

print("SIMULATOR: Starting script...")
sys.stdout.flush()

from settings import GameState, DEFAULT_WIDTH, DEFAULT_HEIGHT
from game import GameManager
from assets import AssetCache

def main():
    print("SIMULATOR: Initializing pygame...")
    sys.stdout.flush()
    pygame.init()
    try:
        pygame.mixer.init()
        print("SIMULATOR: Pygame mixer initialized.")
    except Exception as e:
        print(f"SIMULATOR: Pygame mixer init failed: {e}")
    sys.stdout.flush()
        
    print("SIMULATOR: Setting display mode...")
    sys.stdout.flush()
    screen = pygame.display.set_mode((DEFAULT_WIDTH, DEFAULT_HEIGHT))
    
    print("SIMULATOR: Ensuring assets exist...")
    sys.stdout.flush()
    AssetCache.get_instance().ensure_assets_exist()
    print("SIMULATOR: Assets checked.")
    sys.stdout.flush()
    
    print("SIMULATOR: Overriding AudioManager...")
    sys.stdout.flush()
    # Force disable audio for headless simulation to prevent mixer hangs
    from audio import AudioManager
    AudioManager.get_instance().enabled = False
    
    print("SIMULATOR: Instantiating GameManager...")
    sys.stdout.flush()
    game_manager = GameManager(screen)
    print("SIMULATOR: GameManager instantiated.")
    sys.stdout.flush()
    
    # Define screenshot folder path
    artifacts_dir = r"C:\Users\hp5cd\.gemini\antigravity-ide\brain\d3f91de9-79ca-4f90-bb40-2f5d0da4206c"
    if not os.path.exists(artifacts_dir):
        os.makedirs(artifacts_dir)
        
    def save_screen(filename):
        path = os.path.join(artifacts_dir, filename)
        pygame.image.save(screen, path)
        print(f"SIMULATOR: Saved screenshot: {path}")
        sys.stdout.flush()

    # 1. Capture Menu State
    print("SIMULATOR: Drawing MENU...")
    sys.stdout.flush()
    game_manager.state = GameState.MENU
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("menu_state.png")

    # 2. Capture Character Selection State
    print("SIMULATOR: Drawing CHARACTER_SELECT...")
    sys.stdout.flush()
    game_manager.state = GameState.CHARACTER_SELECT
    game_manager.char_selected_idx = 1 # Tricky
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("char_select_state.png")

    # 3. Capture Shop State
    print("SIMULATOR: Drawing SHOP...")
    sys.stdout.flush()
    game_manager.state = GameState.SHOP
    game_manager.menu_selected_idx = 0
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("shop_state.png")

    # 4. Capture Settings State
    print("SIMULATOR: Drawing SETTINGS...")
    sys.stdout.flush()
    game_manager.state = GameState.SETTINGS
    game_manager.settings_selected_idx = 0
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("settings_state.png")

    # 5. Capture Playing State after running a few frames
    print("SIMULATOR: Resetting game for PLAYING...")
    sys.stdout.flush()
    try:
        game_manager.reset_game()
    except Exception as e:
        print("SIMULATOR: CRASH during reset_game:")
        import traceback
        traceback.print_exc(file=sys.stdout)
        sys.stdout.flush()
        sys.exit(1)
        
    game_manager.state = GameState.PLAYING
    print("SIMULATOR: Game reset. Entering playing loop...")
    sys.stdout.flush()
    
    dt = 1.0 / 60.0
    for frame in range(120):
        print(f"SIMULATOR: --- Frame {frame} ---")
        sys.stdout.flush()
        
        print("SIMULATOR: Calling game_manager.update...")
        sys.stdout.flush()
        try:
            game_manager.update(dt)
        except Exception as e:
            print(f"SIMULATOR: CRASH in game_manager.update: {e}")
            import traceback
            traceback.print_exc(file=sys.stdout)
            sys.stdout.flush()
            sys.exit(1)
            
        print("SIMULATOR: Calling game_manager.draw...")
        sys.stdout.flush()
        try:
            game_manager.draw()
        except Exception as e:
            print(f"SIMULATOR: CRASH in game_manager.draw: {e}")
            import traceback
            traceback.print_exc(file=sys.stdout)
            sys.stdout.flush()
            sys.exit(1)
            
        print("SIMULATOR: Calling pygame.display.flip...")
        sys.stdout.flush()
        pygame.display.flip()
        
    print("SIMULATOR: Finished playing loop. Saving playing screen...")
    sys.stdout.flush()
    save_screen("playing_state.png")

    # 6. Capture Paused State
    print("SIMULATOR: Drawing PAUSED...")
    sys.stdout.flush()
    game_manager.state = GameState.PAUSED
    game_manager.menu_selected_idx = 0
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("paused_state.png")

    # 7. Capture Game Over State
    print("SIMULATOR: Drawing GAME_OVER...")
    sys.stdout.flush()
    game_manager.state = GameState.GAME_OVER
    game_manager.player.is_dead = True
    game_manager.player.death_cause = "train"
    game_manager.menu_selected_idx = 0
    game_manager.update(0.01)
    game_manager.draw()
    pygame.display.flip()
    save_screen("game_over_state.png")

    print("SIMULATOR: Headless simulation complete successfully!")
    sys.stdout.flush()
    pygame.quit()

if __name__ == "__main__":
    main()
