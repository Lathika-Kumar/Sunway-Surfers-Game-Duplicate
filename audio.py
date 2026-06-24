import pygame
import numpy as np
import math

class AudioManager:
    """Manages programmatic sound generation and playback using NumPy and Pygame mixer."""
    
    _instance = None
    
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.enabled = True
        self.sounds = {}
        self.sound_buffers = []
        self.music_channel = None
        
        # Initialize pygame mixer if not already done
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            except Exception as e:
                print(f"Failed to initialize pygame mixer: {e}")
                self.enabled = False
                return

        self.music_channel = pygame.mixer.Channel(0)
        self.generate_sounds()

    def generate_sine_wave(self, freq, duration, volume=0.5, sample_rate=44100):
        """Generates a simple sine wave sound."""
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        wave = np.sin(2 * np.pi * freq * t) * volume
        return self._create_sound_from_wave(wave, sample_rate)

    def _create_sound_from_wave(self, wave, sample_rate=44100, stereo=True):
        """Converts a numpy float wave array (-1.0 to 1.0) into a pygame Sound object."""
        # Clip wave to -1.0 to 1.0 to prevent distortion
        wave = np.clip(wave, -1.0, 1.0)
        
        # Convert to 16-bit signed PCM integers
        audio_data = (wave * 32767).astype(np.int16)
        
        if stereo:
            # Duplicate for stereo
            stereo_data = np.column_stack((audio_data, audio_data))
            raw_bytes = stereo_data.tobytes()
            self.sound_buffers.append(raw_bytes)
            return pygame.mixer.Sound(buffer=raw_bytes)
        else:
            raw_bytes = audio_data.tobytes()
            self.sound_buffers.append(raw_bytes)
            return pygame.mixer.Sound(buffer=raw_bytes)

    def generate_sounds(self):
        if not self.enabled:
            return
        
        sample_rate = 44100
        
        # 1. JUMP SOUND: Upward frequency sweep
        duration = 0.15
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        # Linear sweep from 250 Hz to 650 Hz
        f0, f1 = 250.0, 650.0
        phase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) / duration * t**2)
        wave = np.sin(phase) * 0.25
        # Apply exponential decay envelope
        envelope = np.exp(-t * 15.0)
        wave *= envelope
        # Soft fade out at the end
        fade_len = int(sample_rate * 0.02)
        if len(wave) > fade_len:
            wave[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)
        self.sounds["jump"] = self._create_sound_from_wave(wave, sample_rate)
        
        # 2. COIN SOUND: Rapid arpeggio chime (B5 -> E6)
        duration_b = 0.07
        duration_e = 0.16
        tb = np.linspace(0, duration_b, int(sample_rate * duration_b), endpoint=False)
        te = np.linspace(0, duration_e, int(sample_rate * duration_e), endpoint=False)
        
        # B5 (987.77 Hz) and E6 (1318.51 Hz)
        wave_b = np.sin(2 * np.pi * 987.77 * tb) * 0.20
        # Fade note B quickly
        wave_b *= np.linspace(1.0, 0.2, len(wave_b))
        
        wave_e = np.sin(2 * np.pi * 1318.51 * te) * 0.20
        # Exponential decay for note E
        wave_e *= np.exp(-te * 8.0)
        
        wave_coin = np.concatenate((wave_b, wave_e))
        self.sounds["coin"] = self._create_sound_from_wave(wave_coin, sample_rate)
        
        # 3. POWER-UP SOUND: Upward rising science fiction chord
        dur_note = 0.06
        notes = [523.25, 659.25, 783.99, 1046.50]  # C5, E5, G5, C6
        wave_powerup = np.array([], dtype=np.float32)
        for i, freq in enumerate(notes):
            # Last note is longer
            d = dur_note * 2.5 if i == len(notes)-1 else dur_note
            t_note = np.linspace(0, d, int(sample_rate * d), endpoint=False)
            w = np.sin(2 * np.pi * freq * t_note) * 0.18
            w *= np.exp(-t_note * (4.0 if i == len(notes)-1 else 8.0))
            wave_powerup = np.concatenate((wave_powerup, w))
        self.sounds["powerup"] = self._create_sound_from_wave(wave_powerup, sample_rate)
        
        # 4. COLLISION SOUND: Explosion noise + Low rumble
        duration = 0.5
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        # White noise
        noise = np.random.normal(0, 1.0, len(t))
        # Band-limited noise-like sweep
        f_sweep = 200.0 * (1.0 - t/duration) + 40.0
        phase = 2 * np.pi * (100.0 * t + 0.5 * (30.0 - 100.0) / duration * t**2)
        rumble = np.sin(phase) * 0.5
        
        # Mix rumble and filtered noise
        wave_collision = (noise * 0.25 + rumble * 0.75) * 0.6
        wave_collision *= np.exp(-t * 7.0) # Sharp decay
        self.sounds["collision"] = self._create_sound_from_wave(wave_collision, sample_rate)
        
        # 4b. THUNDER SOUND: Long low frequency rumbling sound
        duration_t = 2.0
        t_t = np.linspace(0, duration_t, int(sample_rate * duration_t), endpoint=False)
        noise_t = np.random.normal(0, 1.0, len(t_t))
        rumble_t = np.sin(2 * np.pi * 35.0 * t_t) * 0.6 + np.sin(2 * np.pi * 70.0 * t_t) * 0.4
        wave_thunder = (noise_t * 0.2 + rumble_t * 0.8) * 0.7
        env_t = np.exp(-t_t * 1.8) * (0.85 + 0.15 * np.sin(2 * np.pi * 7.0 * t_t))
        wave_thunder *= env_t
        self.sounds["thunder"] = self._create_sound_from_wave(wave_thunder, sample_rate)
        
        # 5. BACKGROUND MUSIC LOOP (Retro Electronic Arpeggiator Loop)
        # Generate 8 seconds loop (approx 125 BPM)
        bpm = 125
        beat_duration = 60.0 / bpm  # 0.48s
        bar_duration = beat_duration * 4  # 1.92s
        loop_bars = 4
        loop_duration = bar_duration * loop_bars  # 7.68s
        
        total_samples = int(sample_rate * loop_duration)
        bgm_wave = np.zeros(total_samples, dtype=np.float32)
        
        # Grid array for timing
        t_global = np.linspace(0, loop_duration, total_samples, endpoint=False)
        
        # Construct BGM using notes (arpeggios + bassline)
        # Bassline notes (Frequencies): A2 (110 Hz), C3 (130.81 Hz), G2 (98 Hz), F2 (87.31 Hz)
        bass_seq = [110.0, 130.81, 98.0, 87.31]
        
        # Melody arpeggio notes: A3 (220 Hz), C4 (261.63 Hz), E4 (329.63 Hz), G4 (392.00 Hz)
        melody_seq = [
            [220.0, 329.63, 440.0, 329.63], # Amin
            [261.63, 329.63, 523.25, 329.63], # Cmaj
            [196.0, 293.66, 392.0, 293.66], # Gmaj
            [174.61, 261.63, 349.23, 261.63]  # Fmaj
        ]
        
        # Generate Bass (Square wave + Triangle wave mix for retro sound)
        for bar in range(loop_bars):
            bar_start_sample = int(bar * bar_duration * sample_rate)
            bar_end_sample = int((bar + 1) * bar_duration * sample_rate)
            bar_t = t_global[bar_start_sample:bar_end_sample] - (bar * bar_duration)
            
            # Bass plays on each beat (quarter notes)
            freq_bass = bass_seq[bar]
            bass_wave = np.sign(np.sin(2 * np.pi * freq_bass * bar_t)) * 0.08
            # Add a bit of triangle low-end warmth
            triangle_bass = (np.abs(((2 * np.pi * freq_bass * bar_t) % (2 * np.pi)) - np.pi) / np.pi * 2 - 1) * 0.05
            
            # Apply gating/decay per beat to make it bounce
            beat_env = np.abs(np.sin(np.pi * bar_t / beat_duration)) ** 0.8
            
            bgm_wave[bar_start_sample:bar_end_sample] += (bass_wave + triangle_bass) * beat_env

        # Generate Melody (Sine wave arpeggiator)
        note_dur = beat_duration / 2.0  # Eighth notes (0.24 seconds)
        for bar in range(loop_bars):
            chord = melody_seq[bar]
            for step in range(8): # 8 eighth notes per bar
                note_start = (bar * bar_duration) + (step * note_dur)
                note_start_idx = int(note_start * sample_rate)
                note_end_idx = int((note_start + note_dur) * sample_rate)
                
                # Retrieve time array for note
                t_note = t_global[note_start_idx:note_end_idx] - note_start
                freq = chord[step % len(chord)]
                
                # Synthesize note
                note_wave = np.sin(2 * np.pi * freq * t_note) * 0.06
                
                # Apply envelope (fast attack, exponential decay)
                env = np.exp(-t_note * 12.0)
                bgm_wave[note_start_idx:note_end_idx] += note_wave * env
                
        # Master volume check & fade-out/fade-in boundary to loop smoothly
        bgm_wave = np.clip(bgm_wave, -1.0, 1.0)
        
        # Soft loop transition fade (0.1 seconds fade-in and fade-out)
        fade_len = int(sample_rate * 0.1)
        bgm_wave[:fade_len] *= np.linspace(0.0, 1.0, fade_len)
        bgm_wave[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)
        
        self.sounds["bgm"] = self._create_sound_from_wave(bgm_wave, sample_rate)

    def play_sound(self, name):
        """Plays a cached sound effect if enabled."""
        if not self.enabled or name not in self.sounds:
            return
        
        # Don't overlap BGM on effect channel
        if name == "bgm":
            return
            
        self.sounds[name].play()

    def play_music(self):
        """Plays the synthesized background music in a loop on channel 0."""
        if not self.enabled or "bgm" not in self.sounds:
            return
        
        try:
            # Play in loop: loops=-1
            self.music_channel.play(self.sounds["bgm"], loops=-1)
            self.music_channel.set_volume(0.8)
        except Exception as e:
            print(f"Error playing music loop: {e}")

    def stop_music(self):
        """Stops background music playback."""
        if self.enabled and self.music_channel:
            self.music_channel.stop()

    def toggle_sound(self):
        """Toggles sound on/off."""
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_music()
        else:
            self.play_music()
        return self.enabled
