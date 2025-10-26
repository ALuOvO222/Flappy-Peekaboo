"""
Flappy Peekaboo — playable Flappy Bird controlled by microphone loudness.

Controls:
- Make a short loud sound (clap/voice) to flap the bird.
- Spacebar also works as fallback.
- C to recalibrate ambient volume.
- ESC or window close to quit.

Dependencies (see requirements.txt): pygame, sounddevice, numpy
"""

import threading
import time
import math
import sys
import random
import colorsys

try:
    import pygame
except Exception as e:
    print("Missing pygame. Install with: pip install pygame")
    raise


def draw_centered_text(surface, text, font, y, color=(255,255,255), shadow=True):
    """Render and blit centered text with optional shadow."""
    txt_surf = font.render(text, True, color)
    x = surface.get_width() // 2 - txt_surf.get_width() // 2
    if shadow:
        shadow_surf = font.render(text, True, (0,0,0))
        surface.blit(shadow_surf, (x+2, y+2))
    surface.blit(txt_surf, (x, y))


def draw_cloud(surface, x, y, scale=1.0, color=(255,255,255)):
    """Draw a soft cloud made of overlapping ellipses."""
    s = int(24 * scale)
    # three overlapping ellipses
    pygame.draw.ellipse(surface, color, pygame.Rect(x - s, y - s//2, s*2, s))
    pygame.draw.ellipse(surface, color, pygame.Rect(x - int(1.2*s), y - s, int(1.6*s), int(1.1*s)))
    pygame.draw.ellipse(surface, color, pygame.Rect(x, y - s//2, s*2, s))


def draw_sky(surface, weather, clouds, t, stars=None):
    """Draw background sky depending on weather and cloud positions.
    weather: 'day','night','dawn','dusk','cloudy','rainy'
    clouds: list of cloud objects or tuples. Each cloud may be either a tuple
        (x,y,scale) for backward compatibility or a dict with keys
        {'x','y','scale','speed','phase','layer'} for drifting clouds.
    t: time in seconds for subtle animation
    stars: optional list of (x,y,brightness,phase) for night sky twinkle
    """
    w, h = surface.get_size()
    # gradient sky
    # Choose harmonious palettes for different times of day
    if weather == 'day':
        top = (135, 206, 250)      # light sky blue
        bottom = (190, 230, 255)
    elif weather == 'sunny':
        top = (140, 215, 255)
        bottom = (200, 240, 255)
    elif weather == 'dawn':
        top = (255, 180, 200)      # soft pink
        bottom = (255, 220, 200)
    elif weather == 'dusk':
        top = (255, 155, 90)       # warm orange
        bottom = (220, 120, 140)
    elif weather == 'cloudy':
        top = (170, 190, 210)
        bottom = (200, 210, 220)
    elif weather == 'rainy':
        top = (110, 125, 140)
        bottom = (150, 160, 170)
    else:  # night
        top = (10, 18, 36)         # deep navy
        bottom = (20, 30, 60)
    for i in range(h):
        k = i / h
        r = int(top[0] * (1-k) + bottom[0] * k)
        g = int(top[1] * (1-k) + bottom[1] * k)
        b = int(top[2] * (1-k) + bottom[2] * k)
        surface.fill((r,g,b), rect=pygame.Rect(0, i, w, 1))

    # sun / subtle glow for day/dawn/dusk
    if weather in ('sunny', 'day'):
        sun_x = int(w * 0.82)
        sun_y = int(h * 0.18)
        pygame.draw.circle(surface, (255, 245, 160), (sun_x, sun_y), 34)
        pygame.draw.circle(surface, (255, 220, 80), (sun_x, sun_y), 22)
    elif weather == 'dawn' or weather == 'dusk':
        sun_x = int(w * 0.15)
        sun_y = int(h * 0.75)
        # softer large glow
        pygame.draw.circle(surface, (255, 200, 120), (sun_x, sun_y), 80)
        pygame.draw.circle(surface, (255, 170, 90), (sun_x, sun_y), 44)

    # draw clouds (support tuple or dict per-cloud). Use subtler color at night
    cloud_color = (255,255,255) if weather in ('day','sunny','dawn','dusk') else (240,240,245)
    if weather == 'night':
        cloud_color = (180, 185, 195)
    for c in clouds:
        if isinstance(c, (tuple, list)):
            cx, cy, sc = c
            bob = int(6 * math.sin(t * 0.6 + cx))
        else:
            cx = c.get('x', 0)
            cy = c.get('y', 0)
            sc = c.get('scale', 1.0)
            phase = c.get('phase', 0.0)
            layer = c.get('layer', 1.0)
            # vertical bob weighted by layer so far clouds move less
            bob = int(6 * math.sin(t * 0.6 + phase) * (0.7 + 0.3 * layer))
        draw_cloud(surface, int(cx), int(cy + bob), sc, color=cloud_color)

    # draw stars if provided and night
    if weather == 'night' and stars:
        for sx, sy, bright, phase in stars:
            # twinkle by varying alpha/brightness with phase+t
            b = bright * (0.6 + 0.4 * math.sin(t * 3.0 + phase))
            color = (int(255 * b), int(255 * b), int(230 * b))
            surface.fill(color, rect=pygame.Rect(int(sx), int(sy), 2, 2))

    # rain
    if weather == 'rainy':
        rain_color = (180, 200, 220)
        for i in range(80):
            rx = (i * 37 + int(t * 200)) % w
            ry = (i * 61 + int(t * 400)) % h
            pygame.draw.line(surface, rain_color, (rx, ry), (rx+2, ry+8), 1)


def draw_hills(surface, weather, t):
    """Draw a simple rolling-hills horizon to enrich the menu background."""
    w, h = surface.get_size()
    base_y = int(h * 0.78)
    if weather in ('day', 'sunny'):
        cols = [(80, 200, 120), (60, 170, 100), (40, 140, 80)]
    elif weather in ('dawn', 'dusk'):
        cols = [(200, 120, 100), (170, 90, 80), (130, 70, 60)]
    elif weather == 'night':
        cols = [(50, 80, 110), (35, 60, 95), (20, 40, 75)]
    else:
        cols = [(100, 130, 160), (80, 110, 140), (60, 90, 120)]

    for i, c in enumerate(cols):
        # each layer is a wide ellipse-like hill
        layer_y = base_y + i * 10
        rx = w // (2 + i)
        ry = 120 + i * 20
        # subtle movement for life
        ox = int(18 * math.sin(t * (0.2 + i*0.05)))
        pygame.draw.ellipse(surface, c, pygame.Rect(-w//2 + ox, layer_y - ry//2, w*2, ry))



def draw_button(surface, rect, text, font, mouse_pos=None, base_color=(255,255,255), accent=(100,180,255)):
    """Draw a rounded button with hover effect and return True if hovered."""
    hovered = False
    if mouse_pos:
        hovered = rect.collidepoint(mouse_pos)
    # shadow
    shadow_rect = rect.move(3, 3)
    pygame.draw.rect(surface, (0,0,0,80), shadow_rect, border_radius=10)
    # background
    bg = accent if hovered else base_color
    pygame.draw.rect(surface, bg, rect, border_radius=10)
    # border
    pygame.draw.rect(surface, (200,200,200), rect, width=2, border_radius=10)
    # text
    txt = font.render(text, True, (0,0,0) if hovered else (20,20,20))
    tx = rect.x + rect.width//2 - txt.get_width()//2
    ty = rect.y + rect.height//2 - txt.get_height()//2
    surface.blit(txt, (tx, ty))
    return hovered


def _mix(c1, c2, t):
    return (int(c1[0] * (1-t) + c2[0] * t), int(c1[1] * (1-t) + c2[1] * t), int(c1[2] * (1-t) + c2[2] * t))


def saturate_color(rgb, factor=1.2):
    """Increase color saturation by converting to HSV, boosting S, and converting back.
    rgb: (r,g,b) 0-255, factor: >1 increases saturation."""
    r, g, b = rgb
    # normalize
    rf, gf, bf = r/255.0, g/255.0, b/255.0
    h, s, v = colorsys.rgb_to_hsv(rf, gf, bf)
    s = max(0.0, min(1.0, s * factor))
    rf2, gf2, bf2 = colorsys.hsv_to_rgb(h, s, v)
    return (int(rf2*255), int(gf2*255), int(bf2*255))


def get_pipe_palettes_for_weather(weather):
    """Return a list of candidate color palettes (each palette is a list of colors)
    tuned to the given weather/time so pipes harmonize with the scene but remain
    eye-catching."""
    # Each palette is a tuple/list of 2-3 colors (RGB)
    palettes = []
    if weather in ('day', 'sunny'):
        palettes = [
            [(220, 80, 140), (255, 180, 200)],  # pink candy
            [(255, 200, 80), (255, 240, 180)],  # orange/yellow
            [(120, 200, 180), (200, 255, 230)], # mint
        ]
    elif weather == 'dawn' or weather == 'dusk':
        palettes = [
            [(255, 140, 100), (255, 200, 160)],
            [(200, 120, 200), (255, 200, 240)],
            [(255, 180, 140), (255, 220, 200)],
        ]
    elif weather == 'cloudy' or weather == 'rainy':
        palettes = [
            [(160, 190, 240), (210, 225, 250)],
            [(170, 200, 160), (210, 235, 210)],
            [(200, 170, 200), (235, 210, 235)],
        ]
    else:  # night
        palettes = [
            [(120, 180, 255), (200, 220, 255)],
            [(200, 120, 255), (235, 200, 255)],
            [(240, 200, 120), (255, 230, 180)],
        ]
    return palettes


def _complement_color(rgb):
    # shift hue by 180 degrees in HSV space for a contrasting color
    r, g, b = rgb
    rf, gf, bf = r/255.0, g/255.0, b/255.0
    h, s, v = colorsys.rgb_to_hsv(rf, gf, bf)
    h = (h + 0.5) % 1.0
    rf2, gf2, bf2 = colorsys.hsv_to_rgb(h, s, v)
    return (int(rf2*255), int(gf2*255), int(bf2*255))


def pick_pipe_palette(weather, prev_palette=None):
    """Pick a pipe palette for the given weather, trying to avoid repeating prev_palette.
    Returns a tuple (color_a, color_b)."""
    base = get_pipe_palettes_for_weather(weather)
    candidates = []
    for pal in base:
        # normalize to two-color tuples
        if len(pal) >= 2:
            ca = pal[0]
            cb = pal[1]
        else:
            ca = pal[0]
            cb = _mix(pal[0], (255,255,255), 0.4)
        candidates.append((tuple(ca), tuple(cb)))
        # add a contrasting palette by complementing the main color
        cca = _complement_color(ca)
        ccb = _mix(cca, cb, 0.4)
        candidates.append((tuple(cca), tuple(ccb)))

    # try to pick one different from prev_palette
    attempts = 0
    choice = None
    while attempts < 8:
        cand = random.choice(candidates)
        if prev_palette is None or cand != prev_palette:
            choice = cand
            break
        attempts += 1
    if choice is None:
        choice = random.choice(candidates)
    return choice




# Sound input is optional; if it fails we'll fallback to keyboard.
USE_SOUND = True
try:
    import sounddevice as sd
    import numpy as np
except Exception:
    USE_SOUND = False

# --- Game constants ---
WIDTH, HEIGHT = 400, 600
FPS = 60
BIRD_X = 80

# Difficulty & physics (tunable)
GRAVITY = 0.28            # weaker gravity -> less sensitive falling
FLAP_STRENGTH = -6       # small impulse (each flap moves bird a moderate amount)

# Pipe / spacing base values — these will scale with score to make the game
# progressively harder (easy -> hard)
PIPE_WIDTH = 70
BASE_PIPE_SPEED = 120    # pixels/sec at difficulty 1.0
PIPE_SPEED = BASE_PIPE_SPEED
PIPE_GAP_BASE = 240      # starting gap size
PIPE_GAP_MIN = 120       # minimum gap size as difficulty increases
PIPE_INTERVAL_BASE = 2200
PIPE_INTERVAL_MIN = 900

# Limit fall speed so falling feels less twitchy
MAX_FALL_SPEED = 8.0
BIRD_X = 80

# Shared audio state
current_volume = 0.0
ambient_volume = 0.01
volume_lock = threading.Lock()

# Audio callback
def audio_callback(indata, frames, time_info, status):
    global current_volume
    if status:
        # Don't spam; print once
        print('Audio status:', status, file=sys.stderr)
    # indata shape: (frames, channels)
    mono = indata[:, 0]
    vol = np.sqrt(np.mean(mono.astype(np.float64) ** 2))
    with volume_lock:
        current_volume = float(vol)

def start_audio_stream(samplerate=44100, blocksize=512):
    # use a smaller blocksize to reduce input latency (default 512 samples)
    try:
        stream = sd.InputStream(callback=audio_callback, channels=1, samplerate=samplerate, blocksize=blocksize)
        stream.start()
        return stream
    except Exception as e:
        print('Could not open microphone input:', e)
        return None

class Bird:
    def __init__(self):
        self.x = BIRD_X
        self.y = HEIGHT // 2
        self.vel = 0
        self.radius = 15
        # wing / animation state
        self.wing_angle = 0.0        # degrees, positive -> wing up
        self.wing_target = 0.0
        self.wing_speed = 300.0      # degrees per second toward target
        self.wing_flap_time = 0.0    # short timer set on flap for stronger wing motion

    def flap(self):
        # apply smaller upward impulse
        self.vel = FLAP_STRENGTH
        # trigger a quick wing flap animation
        self.wing_flap_time = 0.12
        self.wing_target = 50.0

    def update(self, dt):
        # physics
        self.vel += GRAVITY
        self.y += self.vel

        # wing animation: when recently flapped, swing wing up quickly then settle
        if self.wing_flap_time > 0:
            # during flap, move toward strong upward wing angle
            self.wing_flap_time -= dt
            self.wing_target = 50.0
        else:
            # relax wing to a gentle oscillation based on vertical velocity
            # upward velocity -> wing more up; downward -> wing more down
            self.wing_target = max(-20.0, min(30.0, -self.vel * 2.0))

        # move wing_angle toward wing_target
        diff = self.wing_target - self.wing_angle
        max_step = self.wing_speed * dt
        if abs(diff) <= max_step:
            self.wing_angle = self.wing_target
        else:
            self.wing_angle += max_step if diff > 0 else -max_step

        # clamp position to reasonable range to avoid disappearing
        if self.y < 0:
            self.y = 0
            self.vel = 0
        if self.y > HEIGHT:
            self.y = HEIGHT
            self.vel = 0

        # limit fall speed for less twitchy feeling
        if self.vel > MAX_FALL_SPEED:
            self.vel = MAX_FALL_SPEED

    def rect(self):
        return pygame.Rect(self.x - self.radius, int(self.y) - self.radius, self.radius * 2, self.radius * 2)

    def draw(self, surface):
        # draw simple yellow bird with a flapping wing (procedural)
        cx = int(self.x)
        cy = int(self.y)
        # more bird-like body: separate head and body
        body_rect = pygame.Rect(cx - int(self.radius*1.1), cy - int(self.radius*0.6), int(self.radius*2.2), int(self.radius*1.4))
        pygame.draw.ellipse(surface, (255, 215, 0), body_rect)
        # head
        head_x = cx + int(self.radius * 0.6)
        head_y = cy - int(self.radius * 0.5)
        pygame.draw.circle(surface, (255, 220, 100), (head_x, head_y), int(self.radius*0.7))
        pygame.draw.circle(surface, (0,0,0), (head_x+3, head_y-2), 2)  # eye

        # beak (triangular, tilt with velocity)
        tilt = max(-20, min(20, int(-self.vel * 3)))
        beak_color = (255, 165, 0)
        bx = head_x + int(self.radius * 0.6)
        by = head_y
        beak = [(bx, by), (bx + 8 + tilt//3, by - 4 + tilt//6), (bx + 8 + tilt//3, by + 4 + tilt//6)]
        pygame.draw.polygon(surface, beak_color, beak)

        # tail feathers
        tail_pts = [(cx - int(self.radius*1.2), cy), (cx - int(self.radius*1.6), cy - 6), (cx - int(self.radius*1.6), cy + 6)]
        pygame.draw.polygon(surface, (255, 190, 0), tail_pts)

        # wing (curved) with inner shading
        wing_length = int(self.radius * 1.8)
        angle_rad = math.radians(self.wing_angle + tilt * 0.4)
        tip_x = cx - int(wing_length * math.cos(angle_rad))
        tip_y = cy - int(wing_length * math.sin(angle_rad))
        wing_poly = [(cx - 4, cy - 6), (cx - 4, cy + 6), (tip_x, tip_y)]
        pygame.draw.polygon(surface, (255, 190, 0), wing_poly)
        inner_tip = (cx - int((wing_length - 6) * math.cos(angle_rad)), cy - int((wing_length - 6) * math.sin(angle_rad)))
        pygame.draw.polygon(surface, (230, 170, 10), [(cx - 1, cy - 3), (cx - 1, cy + 3), inner_tip])

        # outline for clarity
        pygame.draw.ellipse(surface, (180,150,80), body_rect, 1)
        pygame.draw.circle(surface, (160,120,60), (head_x, head_y), int(self.radius*0.7), 1)

class Pipe:
    def __init__(self, x, gap_y, gap_size, weather=None, palette=None):
        self.x = x
        self.gap_y = gap_y
        self.gap = gap_size
        self.passed = False
        # palette can be supplied (tuple of two RGB tuples); otherwise choose one
        if palette is None:
            ca, cb = pick_pipe_palette(weather)
        else:
            ca, cb = palette
        self.color_a = tuple(ca)
        self.color_b = tuple(cb)
        # randomize stripe type and brightness slightly
        self.pattern = random.choice(['vertical', 'diagonal'])
        self.brightness = random.uniform(0.92, 1.12)

    def update(self, dt):
        # move using current global pipe speed (pixels/sec)
        self.x -= int(PIPE_SPEED * dt)

    def draw(self, surface, weather=None):
        # Draw top and bottom pipes with candy stripes and simple highlight/shadow
        top_r = self.top_rect()
        bot_r = self.bottom_rect()

        def draw_pipe_rect(r):
            # base fill (slightly modulated by brightness)
            # boost saturation for more vivid candy colors
            ca = saturate_color(self.color_a, factor=1.22)
            cb = saturate_color(self.color_b, factor=1.22)
            base = tuple(max(0, min(255, int(c * self.brightness))) for c in ca)
            pygame.draw.rect(surface, base, r)
            # clip drawing to the pipe rect so stripes never overflow
            old_clip = surface.get_clip()
            surface.set_clip(r)
            try:
                # stripes
                stripe_w = 12
                if self.pattern == 'vertical':
                    start = int(r.x)
                    end_x = int(r.x + r.width)
                    step = stripe_w * 2
                    for sx in range(start - step, end_x + step, step):
                        rect = pygame.Rect(sx, r.y, stripe_w, r.height)
                        pygame.draw.rect(surface, cb, rect)
                else:
                    # diagonal stripes: draw lines across an extended range; clip limits drawing
                    step = 18
                    for off in range(-r.height - 40, r.width + r.height + 40, step):
                        x1 = r.x + off
                        y1 = r.y
                        x2 = r.x + off + r.height
                        y2 = r.y + r.height
                        pygame.draw.line(surface, cb, (x1, y1), (x2, y2), 8)
            finally:
                surface.set_clip(old_clip)
            # highlight (left) and shadow (right)
            hl = _mix(base, (255,255,255), 0.22)
            sh = _mix(base, (0,0,0), 0.22)
            pygame.draw.rect(surface, hl, pygame.Rect(r.x+2, r.y+2, 6, r.height-4))
            pygame.draw.rect(surface, sh, pygame.Rect(r.x + r.width - 8, r.y+2, 6, r.height-4))

        draw_pipe_rect(top_r)
        draw_pipe_rect(bot_r)

    def top_rect(self):
        return pygame.Rect(self.x, 0, PIPE_WIDTH, self.gap_y - self.gap // 2)

    def bottom_rect(self):
        return pygame.Rect(self.x, self.gap_y + self.gap // 2, PIPE_WIDTH, HEIGHT - (self.gap_y + self.gap // 2))

def check_collision(bird, pipes):
    r = bird.rect()
    if r.top <= 0 or r.bottom >= HEIGHT:
        return True
    for p in pipes:
        if r.colliderect(p.top_rect()) or r.colliderect(p.bottom_rect()):
            return True
    return False

def calibrate(seconds=2, samplerate=44100):
    # Sample ambient volume for a short time
    global ambient_volume
    if not USE_SOUND:
        return
    print('Calibrating ambient volume for', seconds, 'seconds. Stay silent...')
    samples = []
    def collect_cb(indata, frames, time_info, status):
        mono = indata[:, 0]
        vol = np.sqrt(np.mean(mono.astype(np.float64) ** 2))
        samples.append(vol)
    try:
        with sd.InputStream(callback=collect_cb, channels=1, samplerate=samplerate, blocksize=1024):
            time.sleep(seconds)
        if samples:
            ambient_volume = max(1e-6, float(np.median(samples)))
            print('Ambient volume set to', ambient_volume)
    except Exception as e:
        print('Calibration failed:', e)

def main():
    global current_volume, ambient_volume
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption('Flappy Peekaboo')
    clock = pygame.time.Clock()
    # choose fonts: prefer a Chinese-capable system font for menu text if available
    pygame.font.init()
    available_fonts = pygame.font.get_fonts()
    def _find_font(preferred):
        pref = preferred.lower()
        for f in available_fonts:
            if pref in f:
                return f
        return None

    # common Chinese-capable font name fragments to look for
    candidates = ['microsoftyahei', 'msyh', 'simhei', 'simsun', 'arialunicode', 'noto', 'wqy']

    font = pygame.font.SysFont(None, 36)
    title_font = pygame.font.SysFont(None, 64)
    score_font = pygame.font.SysFont(None, 48)
    chosen = None
    for c in candidates:
        f = _find_font(c)
        if f:
            chosen = f
            break
    if chosen:
        small_font = pygame.font.SysFont(chosen, 22)
        instr_font = pygame.font.SysFont(chosen, 18)
    else:
        small_font = pygame.font.SysFont(None, 22)
        instr_font = pygame.font.SysFont(None, 18)

    bird = Bird()
    pipes = []
    last_pipe_palette = None
    # start with base interval
    last_pipe_time = pygame.time.get_ticks() - PIPE_INTERVAL_BASE
    score = 0
    final_score = 0
    # game state: 'menu', 'playing', 'gameover'
    state = 'menu'
    # background/weather state
    weather = 'day'
    previous_weather = None
    clouds = []
    stars = []
    running = True

    def start_game():
        nonlocal bird, pipes, last_pipe_time, score, state, smoothed_volume, final_score
        nonlocal last_pipe_palette
        bird = Bird()
        pipes = []
        last_pipe_time = pygame.time.get_ticks() - PIPE_INTERVAL_BASE
        score = 0
        final_score = 0
        smoothed_volume = ambient_volume
        state = 'playing'
        # optional quick recalibration for microphone
        if USE_SOUND:
            try:
                calibrate(1)
            except Exception:
                pass
        # pick a random weather scene and generate clouds/stars
        nonlocal weather, clouds, stars, previous_weather
        def generate_scene(choice=None):
            nonlocal weather, clouds, stars, previous_weather
            choices = ['day', 'night', 'dawn', 'dusk', 'cloudy', 'rainy']
            if choice is None:
                w = random.choice(choices)
            else:
                w = choice
            attempt = 0
            while previous_weather is not None and w == previous_weather and attempt < 6:
                w = random.choice(choices)
                attempt += 1
            previous_weather = w
            weather = w

            clouds = []
            stars = []
            # density & size depend on weather
            if weather in ('day', 'sunny'):
                cloud_count = random.randint(3, 6)
                speed_range = (6.0, 30.0)
            elif weather in ('dawn', 'dusk'):
                cloud_count = random.randint(3, 6)
                speed_range = (8.0, 36.0)
            elif weather == 'cloudy':
                cloud_count = random.randint(5, 8)
                speed_range = (10.0, 44.0)
            elif weather == 'night':
                cloud_count = random.randint(2, 5)
                speed_range = (4.0, 22.0)
            else:  # rainy
                cloud_count = random.randint(4, 7)
                speed_range = (12.0, 48.0)

            for i in range(cloud_count):
                cx = random.randint(-120, WIDTH + 120)
                cy = random.randint(30, HEIGHT // 2)
                sc = random.uniform(0.6, 2.2)
                layer = random.uniform(0.6, 1.4)
                base_speed = random.uniform(*speed_range)
                speed = base_speed * (0.6 + 0.8 * layer) * (1 if random.random() < 0.6 else -1)
                phase = random.uniform(0.0, math.pi * 2)
                clouds.append({'x': float(cx), 'y': float(cy), 'scale': sc, 'speed': speed, 'phase': phase, 'layer': layer})

            if weather == 'night':
                star_count = random.randint(40, 90)
                for i in range(star_count):
                    sx = random.uniform(0, WIDTH)
                    sy = random.uniform(0, HEIGHT * 0.6)
                    bright = random.uniform(0.4, 1.0)
                    phase = random.uniform(0.0, math.pi * 2)
                    stars.append((sx, sy, bright, phase))

        # generate a fresh scene for this run
        last_pipe_palette = None
        generate_scene()

    def end_game():
        nonlocal state, final_score
        final_score = score
        state = 'gameover'

    def restart_game():
        # alias to start_game for clarity
        start_game()

    def generate_menu_background():
        # create a pleasant menu background without affecting game state
        nonlocal weather, clouds, stars, previous_weather
        # prefer day/dawn/dusk for menu but allow night occasionally
        choices = ['day', 'dawn', 'dusk', 'cloudy', 'night']
        w = random.choice(choices)
        # ensure it's not the same as previous weather for variety
        attempt = 0
        while previous_weather is not None and w == previous_weather and attempt < 6:
            w = random.choice(choices)
            attempt += 1
        previous_weather = w
        # reuse start_game generation logic via a temp call
        # call the local generator inside start_game by invoking start_game then restoring state
        # simpler: replicate generation here (kept intentionally small)
        weather = w
        clouds = []
        stars = []
        cloud_count = random.randint(2, 6)
        for i in range(cloud_count):
            cx = random.randint(-120, WIDTH + 120)
            cy = random.randint(20, HEIGHT // 2)
            sc = random.uniform(0.8, 1.8)
            speed = random.uniform(6.0, 28.0) * (1 if random.random() < 0.6 else -1)
            phase = random.uniform(0.0, math.pi * 2)
            layer = random.uniform(0.7, 1.3)
            clouds.append({'x': float(cx), 'y': float(cy), 'scale': sc, 'speed': speed, 'phase': phase, 'layer': layer})
        if weather == 'night':
            for i in range(random.randint(30, 70)):
                sx = random.uniform(0, WIDTH)
                sy = random.uniform(0, HEIGHT * 0.6)
                stars.append((sx, sy, random.uniform(0.4, 0.9), random.random() * math.pi * 2))

    # initialize menu background so menu looks rich before starting
    generate_menu_background()


    # menu click helper
    menu_mouse_clicked = None

    # audio
    stream = None
    if USE_SOUND:
        stream = start_audio_stream()
        if stream is None:
            print('Audio stream unavailable, falling back to keyboard control.')
            # fall back
    else:
        print('sounddevice not available; using spacebar for controls')

    # Calibration initial
    if USE_SOUND:
        try:
            calibrate(1)
        except Exception:
            pass

    # Sound sensitivity and smoothing (require louder sound to trigger)
    threshold_multiplier = 12.0  # higher multiplier: need louder sound above ambient
    flap_cooldown = 0.20         # shorter cooldown now that detection is immediate
    last_flap_time = 0
    # exponential smoothing for volume to avoid spurious short spikes
    vol_smooth_alpha = 0.15      # more smoothing (slower reaction to spikes)
    smoothed_volume = ambient_volume

    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif state == 'menu':
                    if event.key == pygame.K_SPACE or event.key == pygame.K_RETURN:
                        start_game()
                elif state == 'playing':
                    if event.key == pygame.K_SPACE:
                        bird.flap()
                        last_flap_time = time.time()
                    elif event.key == pygame.K_c:
                        calibrate(2)
                elif state == 'gameover':
                    if event.key == pygame.K_SPACE or event.key == pygame.K_r:
                        restart_game()
                    elif event.key == pygame.K_m:
                        state = 'menu'
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if state == 'menu':
                    menu_mouse_clicked = event.pos
                elif state == 'gameover':
                    menu_mouse_clicked = event.pos
        # time used for subtle background animations
        t = pygame.time.get_ticks() / 1000.0

        # update cloud positions (drifting) regardless of state so the
        # background feels alive in menu/playing/gameover
        for i, c in enumerate(clouds):
            if isinstance(c, dict):
                c['x'] += c.get('speed', 0.0) * dt
                # tiny vertical wobble is handled in draw_sky.
                # wrap clouds when they move off-screen for continuous drift
                if c['x'] > WIDTH + 100:
                    c['x'] = -100.0
                elif c['x'] < -100:
                    c['x'] = float(WIDTH + 100)
                clouds[i] = c
            else:
                # for legacy tuple-based clouds, do nothing here
                pass

        # draw the sky (gradient, sun, clouds, rain, stars)
        draw_sky(screen, weather, clouds, t, stars)
        # if we're on the menu, draw rolling hills to enrich the background
        if state == 'menu':
            draw_hills(screen, weather, t)

        if state == 'playing':
            # sound control: check current_volume
            use_sound_this_frame = False
            try:
                if USE_SOUND:
                    with volume_lock:
                        vol = current_volume
                    # update smoothed volume for HUD, but use instantaneous vol for detection
                    smoothed_volume = vol_smooth_alpha * vol + (1 - vol_smooth_alpha) * smoothed_volume
                    # immediate detection using current instantaneous volume to reduce latency
                    if vol > ambient_volume * threshold_multiplier and (time.time() - last_flap_time) > flap_cooldown:
                        bird.flap()
                        last_flap_time = time.time()
                        use_sound_this_frame = True
            except Exception:
                pass

            # dynamic difficulty scaling based on score (easy -> hard)
            difficulty = min(3.0, 1.0 + score * 0.04)
            # update global pipe speed
            PIPE_SPEED = int(BASE_PIPE_SPEED * difficulty)
            # current gap shrinks with score but never below min
            current_gap = max(PIPE_GAP_MIN, PIPE_GAP_BASE - int(score * 6))
            # interval shortens with difficulty but not below minimum
            current_interval = max(PIPE_INTERVAL_MIN, int(PIPE_INTERVAL_BASE / difficulty))

            # pipes generation
            now = pygame.time.get_ticks()
            if now - last_pipe_time > current_interval:
                gap_y = int(120 + (HEIGHT - 240) * (0.2 + 0.6 * (0.5 + 0.5 * math.sin(now / 1000.0))))
                # pick a palette for this pipe, avoiding repeating the last one
                palette = pick_pipe_palette(weather, last_pipe_palette)
                pipes.append(Pipe(WIDTH, gap_y, current_gap, weather, palette=palette))
                last_pipe_palette = palette
                last_pipe_time = now

            # update
            bird.update(dt)
            for p in pipes:
                p.update(dt)

            # scoring and remove offscreen
            pipes = [p for p in pipes if p.x + PIPE_WIDTH > -50]
            for p in pipes:
                if not p.passed and p.x + PIPE_WIDTH < bird.x:
                    p.passed = True
                    score += 1

            # collision
            if check_collision(bird, pipes):
                print('Collision — score:', score)
                end_game()

            # draw pipes and bird during playing
            for p in pipes:
                try:
                    p.draw(screen, weather)
                except Exception:
                    # fallback to simple rects if custom draw fails
                    pygame.draw.rect(screen, (34, 139, 34), p.top_rect())
                    pygame.draw.rect(screen, (34, 139, 34), p.bottom_rect())

            # bird (draw with animated sprite)
            bird.draw(screen)

            # score (top-center)
            draw_centered_text(screen, str(score), score_font, 10, color=(255,255,255), shadow=True)

        elif state == 'menu':
            # harmonized centered panel
            panel_w = 360
            panel_h = 220
            px = (WIDTH - panel_w) // 2
            py = HEIGHT // 3 - 24

            # panel shadow and background
            shadow_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
            shadow_surf.fill((0, 0, 0, 48))
            screen.blit(shadow_surf, (px + 6, py + 6))
            panel_rect = pygame.Rect(px, py, panel_w, panel_h)
            pygame.draw.rect(screen, (250, 250, 250), panel_rect, border_radius=14)
            pygame.draw.rect(screen, (210, 210, 210), panel_rect, width=2, border_radius=14)

            # title (accent color) and subtitle
            draw_centered_text(screen, 'Flappy Peekaboo', title_font, py + 18, color=(40,120,220), shadow=True)
            # short subtitle line to clearly state voice control (concise)
            subtitle = 'Voice control: clap or shout'
            subtitle_surf = small_font.render(subtitle, True, (50,50,50))
            sx = screen.get_width() // 2 - subtitle_surf.get_width() // 2
            sy = py + 56
            screen.blit(subtitle_surf, (sx, sy))

            # instruction: concise additional detail, centered
            instr = 'Louder sounds trigger a flap'
            instr_surf = instr_font.render(instr, True, (60,60,60))
            ix = screen.get_width() // 2 - instr_surf.get_width() // 2
            iy = py + 82
            screen.blit(instr_surf, (ix, iy))

            # buttons
            btn_w = panel_w - 48
            btn_h = 52
            btn_x = px + 24
            start_rect = pygame.Rect(btn_x, py + 110, btn_w, btn_h)
            quit_rect = pygame.Rect(btn_x, py + 172, btn_w, btn_h)
            mouse_pos = pygame.mouse.get_pos()
            _ = draw_button(screen, start_rect, 'Start', font, mouse_pos, base_color=(245,245,245), accent=(100,200,120))
            _ = draw_button(screen, quit_rect, 'Quit', font, mouse_pos, base_color=(245,245,245), accent=(255,120,120))

            # (intentionally removed the extra 'Press C' tip for cleaner layout)

            # decorative bird to the right of panel
            bird_pos_x = px + panel_w + 28
            bird.x = bird_pos_x
            bird.y = py + panel_h//2
            bird.draw(screen)

            # handle click on buttons
            if menu_mouse_clicked:
                if start_rect.collidepoint(menu_mouse_clicked):
                    start_game()
                elif quit_rect.collidepoint(menu_mouse_clicked):
                    running = False
                menu_mouse_clicked = None

        elif state == 'gameover':
            # draw faded background and a centered result panel to echo the menu style
            for p in pipes:
                try:
                    p.draw(screen, weather)
                except Exception:
                    pygame.draw.rect(screen, (34, 139, 34), p.top_rect())
                    pygame.draw.rect(screen, (34, 139, 34), p.bottom_rect())
            bird.draw(screen)

            # dim background
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 140))
            screen.blit(overlay, (0, 0))

            # result panel
            panel_w = 360
            panel_h = 200
            px = (WIDTH - panel_w) // 2
            py = HEIGHT // 3
            shadow_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
            shadow_surf.fill((0,0,0,50))
            screen.blit(shadow_surf, (px+6, py+6))
            panel_rect = pygame.Rect(px, py, panel_w, panel_h)
            pygame.draw.rect(screen, (255,255,255), panel_rect, border_radius=12)
            pygame.draw.rect(screen, (210,210,210), panel_rect, width=2, border_radius=12)

            draw_centered_text(screen, 'Game Over', title_font, py + 16, color=(200,40,40), shadow=True)
            draw_centered_text(screen, f'Score: {final_score}', score_font, py + 80, color=(40,40,40), shadow=False)

            # buttons: Retry and Menu
            btn_w = panel_w - 80
            btn_h = 46
            btn_x = px + 40
            retry_rect = pygame.Rect(btn_x, py + 120, btn_w//2 - 8, btn_h)
            menu_rect = pygame.Rect(btn_x + btn_w//2 + 8, py + 120, btn_w//2 - 8, btn_h)
            mouse_pos = pygame.mouse.get_pos()
            _ = draw_button(screen, retry_rect, 'Retry', font, mouse_pos, base_color=(245,245,245), accent=(100,200,120))
            _ = draw_button(screen, menu_rect, 'Menu', font, mouse_pos, base_color=(245,245,245), accent=(140,180,255))

            # handle clicks
            if menu_mouse_clicked:
                if retry_rect.collidepoint(menu_mouse_clicked):
                    restart_game()
                elif menu_rect.collidepoint(menu_mouse_clicked):
                    state = 'menu'
                menu_mouse_clicked = None

        # HUD: show volume (bottom-left)
        hud_x = 10
        hud_y = HEIGHT - 36
        if USE_SOUND:
            with volume_lock:
                v = current_volume
            vol_text = f'Vol: {smoothed_volume:.4f}  Ambient: {ambient_volume:.4f}'
            vol_surf = small_font.render(vol_text, True, (0,0,0))
            # background box
            pad = 6
            bg_rect = pygame.Rect(hud_x - pad//2, hud_y - pad//2, vol_surf.get_width() + pad, vol_surf.get_height() + pad)
            pygame.draw.rect(screen, (255,255,255), bg_rect)
            pygame.draw.rect(screen, (200,200,200), bg_rect, 1)
            screen.blit(vol_surf, (hud_x + 2, hud_y))
        else:
            hint = small_font.render('Press SPACE to flap', True, (0,0,0))
            screen.blit(hint, (10, HEIGHT - 36))

        pygame.display.flip()

    # cleanup
    if stream is not None:
        try:
            stream.stop()
            stream.close()
        except Exception:
            pass
    pygame.quit()

if __name__ == '__main__':
    main()
