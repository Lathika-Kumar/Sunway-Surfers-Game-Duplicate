# Subway Surfers Retro 3D Runner

A complete, high-fidelity endless runner game inspired by *Subway Surfers*, built entirely from scratch in Python using Pygame and NumPy.

Featuring a custom pseudo-3D perspective rendering engine, procedural track generation, object pooling, real-time weather cycles, persistent shops, daily missions, and procedural audio synthesis.

---

## 🚀 Technical Highlights

- **Pseudo-3D Projection Engine**: Simulates depth, camera altitude, and velocity-based perspective scaling using converging lane track projections, horizon clipping planes, and parallax scrolling side walls.
- **Procedural Track Generation**: Tracks are instantiated in sequential, scrolling 3D segments that populate barriers, coins, power-ups, and train engines. Pass-by segments are automatically recycled via object pools to achieve infinite running loops with **zero memory allocations** at runtime.
- **Procedural Sound Synthesis**: Generates sound waveforms (chimes, sweeps, hums, and low-frequency thunder rumbles) procedurally using NumPy arrays converted to PCM byte streams for Pygame mixer channels, completely eliminating static assets.
- **Dynamic Weather Engine**: Cycles weather states (Sunny, Rain, Fog, Storm, Night) in 35-second intervals. Storms feature animated raindrop particle streaks, lightning screen-flashes, screen-shakes, and thunder audio sweeps.
- **Persistent Progression**: Uses custom serialization schemas to persist total coin balances, unlock status of Tricky and Spike, hoverboard shield inventories, and active daily mission progress checklist details in a JSON save database.

---

## 📸 Screenshots

| Main Menu | Character Selection |
|:---:|:---:|
| ![Main Menu](screenshots/menu_state.png) | ![Character Selection](screenshots/char_select_state.png) |

| Shop | Game Settings |
|:---:|:---:|
| ![Shop](screenshots/shop_state.png) | ![Settings](screenshots/settings_state.png) |

| Playing Mode | Game Over |
|:---:|:---:|
| ![Playing](screenshots/playing_state.png) | ![Game Over](screenshots/game_over_state.png) |

---

## 🛠️ Tech Stack

- **Core Engine**: `Python 3.13.0+`
- **Graphics & Inputs**: `Pygame 2.6.1+` (handles window resizing, rendering loops, keyboard event loops, and double-buffer swaps)
- **Audio Synthesizer**: `NumPy 1.24.0+` (generates BGM tracks and dynamic SFX waveforms mathematically)
- **Data Persistence**: `Standard JSON` (stores progression details, unlocked items, and daily checklist states under `save/highscores.json`)

---

## 🏗️ Project Architecture

```mermaid
graph TD
    A[main.py: Entry Point] --> B[game.py: GameManager]
    B --> C[renderer.py: Renderer]
    B --> D[audio.py: AudioManager]
    B --> E[player.py: Player]
    B --> F[track.py: TrackManager]
    F --> G[coin.py: Coin Pool]
    F --> H[obstacle.py: Obstacle Pool]
    F --> I[powerup.py: PowerUp Pool]
    B --> J[save/highscores.json: Local JSON DB]
```

### Component Details
1. **GameManager (`game.py`)**: Coordinates the main game states (Menu, Shop, Settings, Paused, Playing, Game Over), monitors active daily mission ticks, and updates collision matrices.
2. **Renderer (`renderer.py`)**: Projects 3D world coords `(lane, z, y_offset)` into 2D screenspace. Draws extruded shiny rails, overhead catenary lines, weather particle sheets, and blits sprite sheets with dynamic outlines.
3. **AudioManager (`audio.py`)**: Uses math functions (sin/cos/square waveforms) on time arrays to generate sound streams dynamically, which are piped directly to Pygame sound channels.
4. **Player (`player.py`)**: Handles run-cycles, jumps, gravity, slide timer decays, stumbling and catches.
5. **TrackManager (`track.py`)**: Handles scrolling track segment vectors and spawns obstacle arrays using zero-allocation object pools.

---

## 🎮 Game Controls

- **Left / Right Arrow** (or **A / D**): Move smoothly between lanes.
- **Up Arrow / Space** (or **W**): Jump.
- **Down Arrow** (or **S**): Slide (crouches and slams down immediately from a jump).
- **Left Shift / Right Shift / F**: Deploy Hoverboard from inventory.
- **Escape / P**: Pause/Resume the game.
- **Enter / Space**: Select / Confirm / Purchase in menus.
- **ESC**: Back out of shop/character select menus.

---

## 📥 Installation & Setup

### Option 1 — Using Launcher Scripts (Easiest)
Double-click the quick launcher in the root directory:
- Windows: **`run.bat`**
- PowerShell: **`run.ps1`**

### Option 2 — Manual Setup (Command Line)
1. **Install python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Run the game**:
   ```bash
   python main.py
   ```

---

## 🔮 Future Enhancements

1. **Sprite Sheets & Animations**: Support for animated character skins and custom runner models.
2. **Online Leaderboard**: Integrate a REST API and database client to track global daily scores.
3. **Procedural Music Synthesizer**: Expand `audio.py` to synthesize a multi-track modular tracker sequence that adapts tempo dynamically based on running speed.
4. **Active Obstacles**: Add moving trains that dynamically change lanes to force immediate reactions.
