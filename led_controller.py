#!/usr/bin/env python3
"""
LED Controller for NeoPixel strips based on rpi_ws281x library.
"""

import time
from rpi_ws281x import Adafruit_NeoPixel, Color
import threading
import logging

class LEDController:
    """Manages NeoPixel LED strip animations."""

    # Define LED ranges for buttons
    DISHWASHER_LEDS = range(12, 17)
    CHECKIN_LEDS = range(8, 10)
    COFFEE_LEDS = range(0, 5)

    def __init__(self, led_count=17, led_pin=18, led_freq_hz=800000, led_dma=10, led_brightness=255, led_invert=False, led_channel=0):
        """
        Initialize the LED strip.
        """
        self.logger = logging.getLogger(__name__)
        self.animation_thread = None
        self.stop_animation_flag = threading.Event()

        try:
            # Create NeoPixel object with appropriate configuration.
            self.strip = Adafruit_NeoPixel(led_count, led_pin, led_freq_hz, led_dma, led_invert, led_brightness, led_channel)
            # Intialize the library (must be called once before other functions).
            self.strip.begin()
            self.logger.info("LED Controller initialized successfully.")
        except Exception as e:
            self.strip = None
            self.logger.error(f"Failed to initialize LED strip: {e}. LED functions will be disabled.")

    def is_initialized(self):
        """Check if the LED strip is initialized."""
        return self.strip is not None

    def stop_current_animation(self):
        """Stop any currently running animation thread."""
        if self.animation_thread and self.animation_thread.is_alive():
            self.stop_animation_flag.set()
            self.animation_thread.join()
        self.stop_animation_flag.clear()

    def _run_in_thread(self, target_func, *args, **kwargs):
        """Run an animation in a separate thread to avoid blocking."""
        if not self.is_initialized():
            return
        self.stop_current_animation()
        self.animation_thread = threading.Thread(target=target_func, args=args, kwargs=kwargs, daemon=True)
        self.animation_thread.start()

    # --- Basic Animation Methods ---

    def color_wipe(self, color, wait_ms=50):
        if not self.is_initialized(): return
        for i in range(self.strip.numPixels()):
            if self.stop_animation_flag.is_set(): break
            self.strip.setPixelColor(i, color)
            self.strip.show()  # only update once
            time.sleep(wait_ms/1000.0)


    def theater_chase(self, color, wait_ms=50, iterations=10):
        """Movie theater light style chaser animation."""
        if not self.is_initialized(): return
        for j in range(iterations):
            if self.stop_animation_flag.is_set(): break
            for q in range(3):
                for i in range(0, self.strip.numPixels(), 3):
                    if self.stop_animation_flag.is_set(): break
                    self.strip.setPixelColor(i+q, color)
                self.strip.show()
                time.sleep(wait_ms/1000.0)
                for i in range(0, self.strip.numPixels(), 3):
                    if self.stop_animation_flag.is_set(): break
                    self.strip.setPixelColor(i+q, 0)

    def wheel(self, pos):
        """Generate rainbow colors across 0-255 positions."""
        if pos < 85:
            return Color(pos * 3, 255 - pos * 3, 0)
        elif pos < 170:
            pos -= 85
            return Color(255 - pos * 3, 0, pos * 3)
        else:
            pos -= 170
            return Color(0, pos * 3, 255 - pos * 3)

    def rainbow(self, wait_ms=20, iterations=1):
        """Draw rainbow that fades across all pixels at once."""
        if not self.is_initialized(): return
        for j in range(256*iterations):
            if self.stop_animation_flag.is_set(): break
            for i in range(self.strip.numPixels()):
                self.strip.setPixelColor(i, self.wheel((i+j) & 255))
            self.strip.show()
            time.sleep(wait_ms/1000.0)

    def rainbow_cycle(self, wait_ms=20, iterations=5):
        """Draw rainbow that uniformly distributes itself across all pixels."""
        if not self.is_initialized(): return
        for j in range(256*iterations):
            if self.stop_animation_flag.is_set(): break
            for i in range(self.strip.numPixels()):
                self.strip.setPixelColor(i, self.wheel((int(i * 256 / self.strip.numPixels()) + j) & 255))
            self.strip.show()
            time.sleep(wait_ms/1000.0)

    def theater_chase_rainbow(self, wait_ms=50):
        """Rainbow movie theater light style chaser animation."""
        if not self.is_initialized(): return
        for j in range(256):
            if self.stop_animation_flag.is_set(): break
            for q in range(3):
                for i in range(0, self.strip.numPixels(), 3):
                    self.strip.setPixelColor(i+q, self.wheel((i+j) % 255))
                self.strip.show()
                time.sleep(wait_ms/1000.0)
                for i in range(0, self.strip.numPixels(), 3):
                    self.strip.setPixelColor(i+q, 0)

    def clear(self):
        """Clear all pixels instantly."""
        if not self.is_initialized(): return
        
        self.stop_current_animation()
        for i in range(self.strip.numPixels()):
            self.strip.setPixelColor(i, 0)
        self.strip.show()
        

    def dramatic_blink(self, color, blinks=5, wait_ms=50):
        """Fast blinking animation for the entire strip."""
        if not self.is_initialized(): return
        
        for _ in range(blinks):
            if self.stop_animation_flag.is_set(): break
            # Turn all LEDs on
            for i in range(self.strip.numPixels()):
                self.strip.setPixelColor(i, color)
            self.strip.show()
            time.sleep(wait_ms / 1000.0)
            
            if self.stop_animation_flag.is_set(): break
            # Turn all LEDs off
            for i in range(self.strip.numPixels()):
                self.strip.setPixelColor(i, 0)
            self.strip.show()
            time.sleep(wait_ms / 1000.0)

    def light_up_buttons(self, wait_ms=1000, duration_s=5):
        """Light up LEDs behind buttons and pulse them."""
        if not self.is_initialized(): return
        
        start_time = time.time()
        
        colors = {
            "dishwasher": Color(0, 0, 255), # Blue
            "checkin": Color(255, 255, 0),   # Yellow
            "coffee": Color(128, 70, 0)     # Brown
        }

        while time.time() - start_time < duration_s :
            # Fade in
            if self.stop_animation_flag.is_set(): break

            for i in range(0, 256, 5):
                if self.stop_animation_flag.is_set(): break
                for led_index in self.DISHWASHER_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['dishwasher'] + i) & 255))
                for led_index in self.CHECKIN_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['checkin'] + i) & 255))
                for led_index in self.COFFEE_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['coffee'] + i) & 255))
                self.strip.show()
                time.sleep(wait_ms / 100000.0)
            if self.stop_animation_flag.is_set(): break

            # Fade out
            for i in range(255, -1, -5):
                if self.stop_animation_flag.is_set(): break

                for led_index in self.DISHWASHER_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['dishwasher'] + i) & 255))
                for led_index in self.CHECKIN_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['checkin'] + i) & 255))
                for led_index in self.COFFEE_LEDS:
                    self.strip.setPixelColor(led_index, self.wheel((colors['coffee'] + i) & 255))
                self.strip.show()
                time.sleep(wait_ms / 100000.0)

    # --- Event-Based Animations ---
    def light_up_button(self, button_name, color=Color(255, 0, 0), duration_s=3, wait_ms=50):
        """Blinks the LEDs for a specific button aggressively for a set duration."""
        if not self.is_initialized(): return

        led_ranges = {
            'dishwasher': self.DISHWASHER_LEDS,
            'checkin': self.CHECKIN_LEDS,
            'coffee': self.COFFEE_LEDS
        }

        led_range = led_ranges.get(button_name.lower())
        if not led_range:
            self.logger.warning(f"Unknown button name: {button_name}")
            return

        start_time = time.time()
        while time.time() - start_time < duration_s:
            
            # Turn button LEDs on
            for i in led_range:
                self.strip.setPixelColor(i, color)
            self.strip.show()
            time.sleep(wait_ms / 1000.0)

            
            # Turn button LEDs off
            for i in led_range:
                self.strip.setPixelColor(i, 0)
            self.strip.show()
            time.sleep(wait_ms / 1000.0)
        
        # Ensure LEDs are off at the end
        for i in led_range:
            self.strip.setPixelColor(i, 0)
        self.strip.show()

    def play_success(self):
        """Play a success animation (e.g., green dramatic blink)."""
        self._run_in_thread(self.dramatic_blink, color=Color(0, 255, 0))

    def play_error(self):
        """Play an error animation (e.g., red dramatic blink)."""
        self._run_in_thread(self.dramatic_blink, color=Color(255, 0, 0))

    def play_card_read(self):
        """Play a card read animation (e.g., blue wipe)."""
        self._run_in_thread(self.color_wipe, color=Color(0, 0, 255), wait_ms=25)

    def play_wait_for_button(self):
        """Animation to show the system is waiting for a button press."""
        self._run_in_thread(self.light_up_buttons)

    def play_idle_animation(self):
        """Play a continuous idle animation (e.g., red wipe)."""
        def idle_loop():
            while not self.stop_animation_flag.is_set():
                self.color_wipe(Color(255, 0, 0))  # Red wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(255, 165, 0)) # Orange wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(0, 255, 0))  # Green wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(0, 0, 255))  # Blue wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(75, 0, 130)) # Purple/Indigo wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(255, 255, 0))  # Yellow wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(0, 255, 255))  # Cyan wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(255, 0, 255))  # Magenta wipe
                if self.stop_animation_flag.is_set(): break
                self.color_wipe(Color(255, 255, 255)) # White wipe

        self._run_in_thread(idle_loop)


if __name__ == '__main__':
    # Main program logic for direct testing
    logging.basicConfig(level=logging.INFO)
    leds = LEDController()
    
    if not leds.is_initialized():
        print("Could not initialize LEDs. Exiting.")
        exit()

    print('Press Ctrl-C to quit.')
    try:
        print('Lighting up buttons for 5 seconds...')
        leds.light_up_button('coffee', color=Color(0, 0, 255), duration_s=5)
        print('Color wipe animations.')
        leds.color_wipe(Color(255, 0, 0))  # Red wipe
        leds.color_wipe(Color(0, 255, 0))  # Green wipe
        leds.color_wipe(Color(0, 0, 255))  # Blue wipe
        print('Theater chase animations.')
        leds.theater_chase(Color(127, 127, 127))  # White theater chase
        print('Rainbow animations.')
        leds.rainbow()
        leds.rainbow_cycle()
        leds.theater_chase_rainbow()
        print('Starting idle animation...')
        leds.play_idle_animation()
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping animations.")
        leds.stop_current_animation()
        leds.clear()
