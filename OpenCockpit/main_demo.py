import threading
import time
import sys
import math
import pygame
import board
import digitalio
import busio
import numpy as np

# Import display modules
import HUD_pi_114
import HUD_pi_085
import MFD_pi_096
import MAP_pi_096
import INFO_pi_096

import adafruit_rgb_display.st7735 as ST7735
import adafruit_rgb_display.st7789 as ST7789

# ==========================================================
# [Setting] Select display and module
# If you enter only the display you want to use, the rest is automatically disabled
# ==========================================================
# [설정] 디스플레이와 모듈을 선택하세요
# 원하는 디스플레이만 입력하면 나머지는 자동으로 비활성화됩니다.
# ==========================================================
# Example(예시)
# {
#   "Display_2": "MFD_0.96",
#   "Display_3": "MAP_0.96",
# } 
# ==========================================================
SELECTED_DISPLAYS = {
    "Display_1": "HUD_0.85",
    "Display_2": "MAP_0.96",
    "Display_3": "MFD_0.96",
    "Display_4": "INFO_0.96",
}
# ==========================================================


# Define SPI pinmap of Raspberry Pi
DISPLAY_HARDWARE_MAP = {
    "Display_1": {"cs": board.D5,  "dc": board.D25, "rst": board.D22},
    "Display_2": {"cs": board.D6,  "dc": board.D24, "rst": board.D27},
    "Display_3": {"cs": board.D13, "dc": board.D23, "rst": board.D17},
    "Display_4": {"cs": board.D19, "dc": board.D26, "rst": board.D16}
}

# Mapping module file names to entered module names
MODULE_MAP = {
    "HUD_1.14": HUD_pi_114,
    "HUD_0.85": HUD_pi_085,
    "MFD_0.96": MFD_pi_096,
    "MAP_0.96": MAP_pi_096,
    "INFO_0.96" : INFO_pi_096
}

# Set framerate config
HIGH_FPS = 30
LOW_FPS = 15

# Init SPI bus
spi = busio.SPI(board.SCK, MOSI=board.MOSI)

PIN_OBJECTS = {}

for disp_id, pins in DISPLAY_HARDWARE_MAP.items():
    cs  = digitalio.DigitalInOut(pins["cs"])
    dc  = digitalio.DigitalInOut(pins["dc"])
    rst = digitalio.DigitalInOut(pins["rst"])

    cs.direction  = digitalio.Direction.OUTPUT
    dc.direction  = digitalio.Direction.OUTPUT
    rst.direction = digitalio.Direction.OUTPUT

    cs.value  = True   # deselect
    dc.value  = False  # default
    rst.value = True   # keep reset released

    PIN_OBJECTS[disp_id] = {
        "cs": cs,
        "dc": dc,
        "rst": rst
    }

# Map of driver name to constructor
DRIVER_MAP = {
    "ST7735": ST7735.ST7735R,
    "ST7789": ST7789.ST7789
}

# Initializes the appropriate display for the hardware pin 
# based on the ID and module object received from SELECTED_DISPLAYS.
def init_display(display_id, module_obj):

    mod_cfg = module_obj.DISPLAY_CONFIG

    driver_name = mod_cfg.get("driver")
    constructor = DRIVER_MAP.get(driver_name)
    
    if constructor is None:
        raise RuntimeError(f"Unsupported driver: {driver_name}")

    # Set SPI pins (based on DISPLAY_HARDWARE_MAP)
    pins = PIN_OBJECTS[display_id]
    cs  = pins["cs"]
    dc  = pins["dc"]
    rst = pins["rst"]

    # force rst reset
    rst.value = False
    time.sleep(0.05)
    rst.value = True
    time.sleep(0.05)

    # Make display configs dictionary
    display_kwargs = {
        "spi": spi,
        "cs": cs,
        "dc": dc,
        "rst": rst,
        "width": mod_cfg.get("width"),
        "height": mod_cfg.get("height"),
        "rotation": mod_cfg.get("rotation"),
        "x_offset": mod_cfg.get("x_offset"),
        "y_offset": mod_cfg.get("y_offset"),
        "baudrate": 48000000
    }

    # Add invert factor when driver is ST7735
    if driver_name == "ST7735":
        display_kwargs["invert"] = mod_cfg.get("invert")
    
    disp = constructor(**display_kwargs)
    
    return disp

# RGB888 to RGB565 conversion function
def rgb888_to_rgb565(raw, width, height):
    arr = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
    r = (arr[:, :, 0] >> 3).astype(np.uint16)
    g = (arr[:, :, 1] >> 2).astype(np.uint16)
    b = (arr[:, :, 2] >> 3).astype(np.uint16)
    rgb565 = (r << 11) | (g << 5) | b
    return rgb565.byteswap().tobytes()

t_init = time.time()

# Generate virtual MSP data for testing
def virtual_MSP_data():

    t = time.time()
    dt = t - t_init

    # Generate virtual MSP data values
    pitch = math.sin(dt * 1) * 10
    roll  = math.sin(dt * 1.5) * 10
    yaw = 45 + math.sin(dt * 0.2) * 180
    v_speed = math.sin(dt * 0.7) * 3
    alt = 250 + math.sin(dt * 1 + 1) * 30
    lon = 127.40603 + math.sin(dt * 0.4 + 1) * 0.01
    lat = 36.45325 + math.sin(dt * 0.4) * 0.01
    speed_3d = 110 + math.sin(dt * 1 + 1) * -20
    speed = 25.0 + math.sin(dt) * 5   # m/s
    sats = 10 + int((math.sin(dt * 0.2) + 1) * 5)
    course = - (int(dt * 23 + 10) % 360)
    vbat = 15.4 + (math.sin(dt * 1) * -0.5)
    current = 35.4 + math.sin(dt * 1) * 15
    rssi = 600 + math.sin(dt * 2) * 50
    throttle = 1700 + math.sin(dt * 1) * 200
    home_dist = 512 + int(math.sin(dt * 1) * 5)
    home_dir = 45 + (int(dt * 10) % 360)
    return pitch, roll, yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, rssi, throttle, home_dist, home_dir

# Thread target: render and draw display loop for each module
def display_loop(module, disp, width, height, fps=HIGH_FPS):

    # Get pygame screen elements from each module
    module.screen = pygame.Surface((width, height))
    module.WIDTH, module.HEIGHT = width, height
    module.CENTER_X, module.CENTER_Y = width / 2, height / 2

    clock = pygame.time.Clock()

    # Render fixed components
    if hasattr(module, "render_mfd_fixed"):
        module.render_mfd_fixed()
    if hasattr(module, "render_info_fixed"):
        module.render_info_fixed()

    # Render dynamic components
    while True:
        clock.tick(fps)

        # get virtual data for testing
        pitch, roll, yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, rssi, throttle, home_dist, home_dir = virtual_MSP_data()

        # Call rendering function by module
        if hasattr(module, "render_hud"):
            module.render_hud(pitch, roll, yaw, v_speed, alt, speed_3d, sats, course, vbat, current, home_dist, home_dir)
        elif hasattr(module, "render_mfd_dynamic"):
            module.render_mfd_dynamic(pitch, roll, yaw, v_speed, alt, speed_3d, sats, course, vbat, current, home_dist, home_dir)
        elif hasattr(module, "render_map"):
            module.render_map(yaw, v_speed, alt, lat, lon, speed_3d, speed, sats, course, vbat, current, home_dist, home_dir)
        elif hasattr(module, "render_info_dynamic"):
            module.render_info_dynamic(vbat, current, rssi, throttle)

        if module == HUD_pi_114 or module == HUD_pi_085:    # Flip screen horizontally (reflect screen)
            display_surface = pygame.transform.flip(module.screen, True, False)
        elif module == MFD_pi_096 or module == INFO_pi_096:  # Set surface order and send to display
            module.screen.blit(module.background_surface, (0,0))    # bottom surface
            module.screen.blit(module.dynamic_surface, (0,0))
            module.screen.blit(module.fixed_surface, (0,0))         # top surface
            display_surface = module.screen
        else:
            display_surface = module.screen

        # Get pygame surface data
        raw = pygame.image.tostring(display_surface, "RGB")
        # Convert RGB888 to RGB565
        buf = rgb888_to_rgb565(raw, width, height)
        # Display update (block write)
        disp._block(0, 0, width - 1, height - 1, buf)

# Run
def main():

    pygame.init()
    Display_thread_lists = []

    print("--- Display Initialization Start ---")

    # Get displays and modules from SELECTED_DISPLAYS and start loop threads
    for disp_id, mod_key in SELECTED_DISPLAYS.items():
        # Check hardware pinmap exist
        if disp_id not in DISPLAY_HARDWARE_MAP:
            print(f"Skip: {disp_id} is not defined in Hardware Map.")
            continue
            
        # Get module objects
        module_obj = MODULE_MAP.get(mod_key)
        if module_obj is None:
            print(f"Skip: Module {mod_key} not found in Module Map.")
            continue

        # Initialize display
        try:
            disp_hw = init_display(disp_id, module_obj)
            time.sleep(0.2)
            width = module_obj.DISPLAY_CONFIG["width"]
            height = module_obj.DISPLAY_CONFIG["height"]

            # Set loop framerate
            if "HUD" in mod_key:
                fps = HIGH_FPS
            else:
                fps = LOW_FPS

            # Start display render and draw loop
            loop = threading.Thread(target=display_loop, args=(module_obj, disp_hw, width, height, fps), daemon=True)
            loop.start()
            Display_thread_lists.append(loop)
            print(f"Success: {disp_id} initialized with {mod_key}")
            
        except Exception as e:
            print(f"Failed to init {disp_id} ({mod_key}): {e}")

    print(f"--- {len(Display_thread_lists)} Displays Running ---")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nExiting...")
        sys.exit(0)


if __name__ == "__main__":
    
    main()