import pygame
import math
import sys
import time


# ---------------------------- GUI Configuration ----------------------------------------

# Display settings
WIDTH, HEIGHT = 80, 160
FPS = 15


# ---------------------------- Base Configuration ----------------------------------------

# Set center point
CENTER_X, CENTER_Y = WIDTH / 2, HEIGHT / 2

# Set colors
GREEN = (0, 255, 0)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# Initialize Pygame
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
screen.fill(BLACK)
clock = pygame.time.Clock()

# Load fonts
font = pygame.font.Font("C:\\Users\\dbstj\\Desktop\\Project\\5. OpenCockpit\\2. SW\\ViperDisplay-Bold.ttf", 8)
font_mid = pygame.font.Font("C:\\Users\\dbstj\\Desktop\\Project\\5. OpenCockpit\\2. SW\\ViperDisplay-Bold.ttf", 6)
font_small = pygame.font.Font("C:\\Users\\dbstj\\Desktop\\Project\\5. OpenCockpit\\2. SW\\ViperDisplay-Bold.ttf", 5)
font_tiny = pygame.font.Font("C:\\Users\\dbstj\\Desktop\\Project\\5. OpenCockpit\\2. SW\\ViperDisplay-Bold.ttf", 3)


# ---------------------------- Map Configuration ----------------------------------------

# MAP Configuration
MAP_PATH = "C:\\Users\\dbstj\\Desktop\\Project\\5. OpenCockpit\\2. SW\\map.png"
MAP_LAT_TOP, MAP_LON_LEFT     = 36.62586, 127.12019
MAP_LAT_BOTTOM, MAP_LON_RIGHT = 36.30558, 127.76007

'''      Map configuration diagram

After you capture map image from online map service,
note down the latitude and longitude of top-left and bottom-right corners

When you capture map image, less than 40 pixels per 1 kilometer is recommended resolution (capture large area)

 (MAP_LAT_TOP,MAP_LON_LEFT) @ --------------
                            |              |
                            |              |
                            |   map.png    |
                            |              |
                            |              |
                            |              |
                            ---------------@ (MAP_LAT_BOTTOM,MAP_LON_RIGHT)
'''

# Overscan size (map rotation diagonal safe)
OVERSCAN = int(math.sqrt(WIDTH**2 + HEIGHT**2)) + 1


# ---------------------------- FC data Variables (for testing) ----------------------------------------
yaw = 0.0               # deg
v_speed = 21.0          # vertical speed
lat = 36.45325          # latitude
lon = 127.40603         # longitude
alt = 256               # altitude
speed_3d = 94           # 3d speed
sats = 10               # GPS satellites count
course = 123            # GPS course
vbat = 16.2             # voltage
current = 12.5          # ampere
home_dist = 512         # meter
home_dir = 30           # degree


# Calculate pixel position from lat/lon
def position_to_pixel(lat, lon, img_w, img_h):
    x = (lon - MAP_LON_LEFT) / (MAP_LON_RIGHT - MAP_LON_LEFT) * img_w
    y = (MAP_LAT_TOP - lat) / (MAP_LAT_TOP - MAP_LAT_BOTTOM) * img_h
    return x, y


# ---------------------------- Draw GUI components functions ----------------------------------------

# ---------------- MAP STATIC RESOURCES ----------------
map_img = pygame.image.load(MAP_PATH).convert()
MAP_W, MAP_H = map_img.get_size()

updated_cache = None
last_heading = None
has_good_gps = False

# ---------------------------- Heading Calculation Variables ----------------------------
last_lat = None
last_lon = None
current_calculated_heading = 0.0

# Set movement threshhold
MOVE_THRESHOLD = 0.00001

# Heading angle calculation function
def calculate_bearing(lat1, lon1, lat2, lon2):

    d_lon = lon2 - lon1
    d_lat = lat2 - lat1
    
    angle = math.degrees(math.atan2(d_lon, d_lat))
    return (angle + 360) % 360

# ---------------------------- Heading Fusion Variables ----------------------------

heading_offset = None   # GPS course와 yaw의 차이
last_yaw = None

def wrap180(a):
    return (a + 180) % 360 - 180

def fused_heading(yaw, course, speed, sats):
    global heading_offset, last_yaw
    turn = 0 if last_yaw is None else abs(wrap180(yaw - last_yaw))
    last_yaw = yaw

    # 충분한 속도로, 급선회가 아닐 때만 GPS로 보정
    if sats >= 6 and speed > 3.0 and turn <= 2:
        target = wrap180(course - yaw)
        if heading_offset is None:
            heading_offset = target
        else:
            heading_offset += wrap180(target - heading_offset) / 30

    return (yaw + (heading_offset or 0)) % 360

# ---------------------------- Draw MAP and rotate function ----------------------------
def draw_MAP(lat, lon, yaw, sats, course, speed):
    global updated_cache, last_heading

    heading = fused_heading(yaw, course, speed, sats)

    # Set heading step
    HEADING_STEP = 1.0
    heading = round(heading / HEADING_STEP) * HEADING_STEP

    # GPS → map pixel
    px, py = position_to_pixel(lat, lon, MAP_W, MAP_H)

    # Overscan crop
    crop_x = int(px - OVERSCAN // 2)
    crop_y = int(py - OVERSCAN // 2)

    overscan_surf = pygame.Surface((OVERSCAN, OVERSCAN))
    overscan_surf.fill(BLACK)

    src_x, src_y = max(0, crop_x), max(0, crop_y)
    dst_x, dst_y = max(0, -crop_x), max(0, -crop_y)
    src_w = min(MAP_W - src_x, OVERSCAN - dst_x)
    src_h = min(MAP_H - src_y, OVERSCAN - dst_y)

    if src_w > 0 and src_h > 0:
        overscan_surf.blit(map_img, (dst_x, dst_y), area=(src_x, src_y, src_w, src_h))

    # Rotate map based on heading
    updated_cache = pygame.transform.rotate(overscan_surf, heading)
    last_heading = heading

    # Final crop
    rw, rh = updated_cache.get_size()
    fx, fy = (rw - WIDTH) // 2, (rh - HEIGHT) // 2
    
    screen.blit(updated_cache, (0, 0), area=(fx, fy, WIDTH, HEIGHT))

# Draw crosshair function
def draw_crosshair(surface):
    cx, cy = WIDTH // 2, HEIGHT // 2
    size = 6
    pygame.draw.line(surface, BLACK, (cx - size - 2, cy), (cx + size + 2, cy), 3)
    pygame.draw.line(surface, BLACK, (cx, cy - size - 2), (cx, cy + size + 2), 3)
    pygame.draw.line(surface, WHITE, (cx - size, cy), (cx + size, cy), 1)
    pygame.draw.line(surface, WHITE, (cx, cy - size), (cx, cy + size), 1)

# Draw text function
def draw_text(text, x, y, align="left", font=font, color=BLACK):
    surf = font.render(text, True, color)
    rect = surf.get_rect()
    if align == "right":
        rect.topright = (x, y)
    else:
        rect.topleft = (x, y)
    screen.blit(surf, rect)

# Render MAP function
def render_map(yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir):

    # Map rendering logic here
    draw_MAP(lat, lon, yaw, sats, course, speed)

    # Draw crosshair
    draw_crosshair(screen)

    # Draw position text
    draw_text(f"Lat {lat:.5f}", CENTER_X - 35, CENTER_Y - 70, align="left", font=font_small, color=BLACK)
    draw_text(f"Lon {lon:.5f}", CENTER_X - 35, CENTER_Y - 65, align="left", font=font_small, color=BLACK)


#---------------------------- Main loop with MSP data ----------------------------------------

# Main loop with MSP data
def main(msp_data):
    while True:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        # Get MSP data from MSP_Read module
        yaw = msp_data["yaw"] if msp_data["yaw"] is not None else 0.0
        alt = msp_data["alt"] if msp_data["alt"] is not None else 0.0
        lat = msp_data["lat"] if msp_data["lat"] is not None else (MAP_LAT_TOP + MAP_LAT_BOTTOM) / 2
        lon = msp_data["lon"] if msp_data["lon"] is not None else (MAP_LON_LEFT + MAP_LON_RIGHT) / 2
        v_speed = msp_data["v_speed"] if msp_data["v_speed"] is not None else 0.0
        speed_3d = msp_data["speed_3d"] if msp_data["speed_3d"] is not None else 0.0
        speed = msp_data["speed"] if msp_data["speed"] is not None else 0.0
        sats = msp_data["sats"] if msp_data["sats"] is not None else 0
        course = msp_data["course"] if msp_data["course"] is not None else 0
        vbat = msp_data["vbat"] if msp_data["vbat"] is not None else 0.0
        current = msp_data["current"] if msp_data["current"] is not None else 0.0
        home_dist = msp_data["home_dist"] if msp_data["home_dist"] is not None else 0
        home_dir = msp_data["home_dir"] if msp_data["home_dir"] is not None else 0

        # Render MAP
        render_map(yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir)

        pygame.display.flip()


# Execute at develop environment
if __name__ == "__main__":

    t_init = time.time()

    # Generate virtual MSP data for testing
    def virtual_MSP_data():
        t = time.time()
        dt = t - t_init

        # Generate virtual MSP data values
        yaw = 45 + math.sin(dt * 0.2) * 180
        alt = 250 + math.sin(dt * 1 + 1) * 30
        lon = (MAP_LON_LEFT + MAP_LON_RIGHT) / 2 + math.sin(dt * 0.4 + 1) * 0.01
        lat = (MAP_LAT_TOP + MAP_LAT_BOTTOM) / 2 + math.sin(dt * 0.4) * 0.01
        speed_3d = 110 + math.sin(dt * 1 + 1) * -20
        speed = 25.0 + math.sin(dt) * 5   # m/s
        sats = 5 + int((math.sin(dt * 0.5) * 3))
        course = - (int(dt * 23 + 10) % 360)
        vbat = 15.8 + (math.sin(dt * 1) * 1)
        current = 12.5 + math.sin(dt * 1) * -5
        home_dist = 512 + int(math.sin(dt * 1) * 5)
        home_dir = (int(dt * 10) % 360)

        return yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir
    
    # Main loop with virtual MSP data values
    while True:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        # Get virtual MSP data values
        yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir = virtual_MSP_data()

        # Key controls for testing
        keys = pygame.key.get_pressed()
        if keys[pygame.K_w]:
            lat += 0.001
        if keys[pygame.K_s]:
            lat -= 0.001
        if keys[pygame.K_a]:
            lon -= 0.001
        if keys[pygame.K_d]:
            lon += 0.001
        if keys[pygame.K_e]:
            course += 2
        if keys[pygame.K_q]:
            course -= 2

        # Render MAP
        render_map(yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir)

        print(sats)
        
        pygame.display.flip()