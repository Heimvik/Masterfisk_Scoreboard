#!/usr/bin/env python3
"""
Sophisticated Flask RFID Scoreboard Application
Tracks coffee making, dishwasher emptying, and attendance using R20DC RFID reader
Features beautiful visuals, sound notifications, and comprehensive scoreboards
"""

import os
import sys
import threading
import time
import json
import logging
import subprocess
from datetime import datetime, timedelta
from collections import defaultdict
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple
import queue
import re

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from flask_socketio import SocketIO, emit
from led_controller import LEDController, Color

# For RFID reader HID input detection
try:
    from evdev import InputDevice, categorize, ecodes, list_devices
    EVDEV_AVAILABLE = True
except ImportError:
    EVDEV_AVAILABLE = False
    print("Warning: evdev not available, RFID reader will not work")

# For GPIO button detection
try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False
    print("Warning: RPi.GPIO not available, button detection will not work")

app = Flask(__name__)
app.secret_key = 'rfid-scoreboard-secret-key-2025'

# Initialize SocketIO
socketio = SocketIO(app, cors_allowed_origins="*")

# File upload configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'mp3', 'wav'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scoreboard.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- Data Models ---
@dataclass
class User:
    """User data model"""
    card_id: str
    name: str
    registered_at: datetime
    mp3_file: Optional[str] = None  # Optional custom sound file
    
    def to_dict(self):
        return {
            'card_id': self.card_id,
            'name': self.name,
            'registered_at': self.registered_at.isoformat(),
            'mp3_file': self.mp3_file
        }
    
    @classmethod
    def from_dict(cls, data):
        return cls(
            card_id=data['card_id'],
            name=data['name'],
            registered_at=datetime.fromisoformat(data['registered_at']),
            mp3_file=data.get('mp3_file')
        )

@dataclass
class ActionRecord:
    """Action record data model"""
    user_id: str
    action_type: str  # 'coffee', 'dishwasher', 'checkin', 'checkout'
    timestamp: datetime
    
    def to_dict(self):
        return {
            'user_id': self.user_id,
            'action_type': self.action_type,
            'timestamp': self.timestamp.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data):
        return cls(
            user_id=data['user_id'],
            action_type=data['action_type'],
            timestamp=datetime.fromisoformat(data['timestamp'])
        )

# --- Sound Manager ---
class SoundManager:
    """Handles sound notifications"""
    
    def __init__(self):
        self.enabled = True
        
    def play_sound(self, sound_type: str):
        """Play different sounds for different events"""
        if not self.enabled:
            return
            
        try:
            if sound_type == "card_read":
                # Beep sound for card read
                subprocess.run(['paplay', '/usr/share/sounds/alsa/Front_Left.wav'], 
                             check=False, capture_output=True)
            elif sound_type == "success":
                # Success sound
                subprocess.run(['paplay', '/usr/share/sounds/alsa/Front_Right.wav'], 
                             check=False, capture_output=True)
            elif sound_type == "error":
                # Error sound
                subprocess.run(['speaker-test', '-t', 'sine', '-f', '1000', '-l', '1'], 
                             check=False, capture_output=True, timeout=1)
        except Exception as e:
            logger.warning(f"Could not play sound: {e}")
    
    def play_user_sound(self, mp3_file: str):
        """Play user's custom sound file"""
        if not self.enabled or not mp3_file:
            return
            
        try:
            # Construct full path to user's sound file
            sound_path = os.path.join(UPLOAD_FOLDER, mp3_file)
            
            if os.path.exists(sound_path):
                # Play the user's custom sound file
                subprocess.run(['paplay', sound_path], 
                             check=False, capture_output=True, timeout=5)
                logger.info(f"Played user sound: {mp3_file}")
                logger.info("subproccess output", subprocess.run(['paplay', sound_path], 
                             check=False, capture_output=True, timeout=5))
            else:
                logger.warning(f"User sound file not found: {sound_path}")
                # Fallback to default sound
                self.play_sound("card_read")
        except Exception as e:
            logger.warning(f"Could not play user sound {mp3_file}: {e}")
            # Fallback to default sound
            self.play_sound("card_read")

# --- Data Manager ---
class DataManager:
    """Manages user data and action records with persistence"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir
        self.users_file = os.path.join(data_dir, "users.json")
        self.actions_file = os.path.join(data_dir, "actions.json")
        
        # Ensure data directory exists
        os.makedirs(data_dir, exist_ok=True)
        
        # Load existing data
        self.users: Dict[str, User] = self._load_users()
        self.actions: List[ActionRecord] = self._load_actions()
        
        # Track current attendance
        self.current_attendance: Dict[str, datetime] = {}
        self._update_current_attendance()
        
        self.logger = logging.getLogger(__name__)
        
    def _load_users(self) -> Dict[str, User]:
        """Load users from JSON file"""
        if os.path.exists(self.users_file):
            try:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return {k: User.from_dict(v) for k, v in data.items()}
            except Exception as e:
                self.logger.error(f"Error loading users: {e}")
        return {}
    
    def _load_actions(self) -> List[ActionRecord]:
        """Load actions from JSON file"""
        if os.path.exists(self.actions_file):
            try:
                with open(self.actions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return [ActionRecord.from_dict(record) for record in data]
            except Exception as e:
                self.logger.error(f"Error loading actions: {e}")
        return []
    
    def _save_users(self):
        """Save users to JSON file"""
        try:
            data = {k: v.to_dict() for k, v in self.users.items()}
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.error(f"Error saving users: {e}")
    
    def _save_actions(self):
        """Save actions to JSON file"""
        try:
            data = [action.to_dict() for action in self.actions]
            with open(self.actions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.error(f"Error saving actions: {e}")
    
    def _update_current_attendance(self):
        """Update current attendance based on checkin/checkout actions"""
        self.current_attendance.clear()
        
        # Process actions chronologically
        user_status = {}
        for action in sorted(self.actions, key=lambda x: x.timestamp):
            if action.action_type == 'checkin':
                user_status[action.user_id] = action.timestamp
            elif action.action_type == 'checkout':
                if action.user_id in user_status:
                    del user_status[action.user_id]
        
        self.current_attendance = user_status

    def register_user(self, card_id: str, name: str, mp3_file: Optional[str] = None) -> User:
        """Register a new user or overwrite existing user with same card ID"""
        # Check if user already exists
        existing_user = self.get_user(card_id)
        if existing_user:
            self.logger.info(f"Overwriting existing user: {existing_user.name} -> {name} (Card: {card_id})")
        else:
            self.logger.info(f"Registering new user: {name} (Card: {card_id})")
        
        user = User(
            card_id=card_id,
            name=name,
            registered_at=datetime.now(),
            mp3_file=mp3_file
        )
        
        self.users[card_id] = user
        self._save_users()
        
        self.logger.info(f"User registration complete: {name} (Card: {card_id}), MP3: {mp3_file}")
        return user
    
    def get_user(self, card_id: str) -> Optional[User]:
        """Get user by card ID"""
        return self.users.get(card_id)
    
    def record_action(self, card_id: str, action_type: str):
        """Record a user action"""
        user = self.get_user(card_id)
        if not user:
            self.logger.warning(f"Action attempted for unregistered card: {card_id}")
            return False
        
        action = ActionRecord(
            user_id=card_id,
            action_type=action_type,
            timestamp=datetime.now()
        )
        
        self.actions.append(action)
        self._save_actions()
        
        # Update attendance tracking
        if action_type == 'checkin':
            self.current_attendance[card_id] = action.timestamp
        elif action_type == 'checkout':
            if card_id in self.current_attendance:
                del self.current_attendance[card_id]
        
        self.logger.info(f"Action recorded: {user.name} - {action_type}")
        return True
    
    def get_coffee_leaderboard(self, days: int = 30) -> List[Tuple[str, int]]:
        """Get coffee making leaderboard"""
        cutoff = datetime.now() - timedelta(days=days)
        
        coffee_counts = defaultdict(int)
        for action in self.actions:
            if (action.action_type == 'coffee' and 
                action.timestamp > cutoff and
                action.user_id in self.users):
                coffee_counts[action.user_id] += 1
        
        # Sort by count (descending) and return with names
        sorted_counts = sorted(coffee_counts.items(), key=lambda x: x[1], reverse=True)
        return [(self.users[user_id].name, count) for user_id, count in sorted_counts]
    
    def get_dishwasher_leaderboard(self, days: int = 30) -> List[Tuple[str, int]]:
        """Get dishwasher emptying leaderboard"""
        cutoff = datetime.now() - timedelta(days=days)
        
        dishwasher_counts = defaultdict(int)
        for action in self.actions:
            if (action.action_type == 'dishwasher' and 
                action.timestamp > cutoff and
                action.user_id in self.users):
                dishwasher_counts[action.user_id] += 1
        
        # Sort by count (descending) and return with names
        sorted_counts = sorted(dishwasher_counts.items(), key=lambda x: x[1], reverse=True)
        return [(self.users[user_id].name, count) for user_id, count in sorted_counts]
    
    def get_attendance_leaderboard(self) -> List[Tuple[str, timedelta]]:
        """Get current attendance duration leaderboard"""
        now = datetime.now()
        attendance_durations = []
        
        for user_id, checkin_time in self.current_attendance.items():
            if user_id in self.users:
                duration = now - checkin_time
                attendance_durations.append((self.users[user_id].name, duration))
        
        # Sort by duration (descending)
        return sorted(attendance_durations, key=lambda x: x[1], reverse=True)
    
    def get_total_attendance_leaderboard(self) -> List[Tuple[str, timedelta]]:
        """Get total attendance time leaderboard (all time cumulative)"""
        user_total_times = defaultdict(timedelta)
        user_current_sessions = {}
        
        # Calculate total time from all historical checkin/checkout pairs
        for action in self.actions:
            user_id = action.user_id
            if user_id not in self.users:
                continue
                
            if action.action_type == 'checkin':
                user_current_sessions[user_id] = action.timestamp
            elif action.action_type == 'checkout':
                if user_id in user_current_sessions:
                    # Calculate session duration
                    checkin_time = user_current_sessions[user_id]
                    session_duration = action.timestamp - checkin_time
                    user_total_times[user_id] += session_duration
                    del user_current_sessions[user_id]
        
        # Add current active sessions
        now = datetime.now()
        for user_id, checkin_time in user_current_sessions.items():
            if user_id in self.users:
                current_session_duration = now - checkin_time
                user_total_times[user_id] += current_session_duration
        
        # Also add any currently checked-in users that might not be in historical data
        for user_id, checkin_time in self.current_attendance.items():
            if user_id in self.users and user_id not in user_current_sessions:
                current_session_duration = now - checkin_time
                user_total_times[user_id] += current_session_duration
        
        # Convert to list with user names and sort by total time
        total_attendance = [(self.users[user_id].name, total_time) 
                          for user_id, total_time in user_total_times.items() 
                          if total_time > timedelta(0)]
        
        return sorted(total_attendance, key=lambda x: x[1], reverse=True)

# --- RFID Reader ---
class RFIDReader:
    """RFID card reader using evdev for HID input detection"""
    
    def __init__(self, device_path: str = None, callback=None):
        self.device_path = device_path
        self.callback = callback
        self.device = None
        self.reading_thread = None
        self.stop_reading_flag = threading.Event()
        self.logger = logging.getLogger(__name__)
        
        # Key mapping for RFID reader input
        self.key_map = {
            ecodes.KEY_1: '1', ecodes.KEY_2: '2', ecodes.KEY_3: '3', ecodes.KEY_4: '4',
            ecodes.KEY_5: '5', ecodes.KEY_6: '6', ecodes.KEY_7: '7', ecodes.KEY_8: '8',
            ecodes.KEY_9: '9', ecodes.KEY_0: '0',
            ecodes.KEY_A: 'A', ecodes.KEY_B: 'B', ecodes.KEY_C: 'C', ecodes.KEY_D: 'D',
            ecodes.KEY_E: 'E', ecodes.KEY_F: 'F'
        }
        
    def _initialize_device(self):
        """Initialize the RFID device by scanning for it"""
        try:
            if not EVDEV_AVAILABLE:
                self.logger.error("evdev not available, cannot initialize RFID reader")
                return False

            device_path = self.device_path
            if not device_path:
                self.logger.info("No device path specified, scanning for RFID reader...")
                devices = [InputDevice(path) for path in list_devices()]
                rfid_device = None
                for device in devices:
                    if "rfid" in device.name.lower() and "keyboard" in device.name.lower():
                        rfid_device = device
                        break
                
                if rfid_device:
                    device_path = rfid_device.path
                    self.logger.info(f"Found RFID reader keyboard at {device_path}")
                else:
                    self.logger.error("Could not find RFID reader keyboard device.")
                    # Fallback for non-root or different naming
                    for device in devices:
                        if "rfid" in device.name.lower():
                            device_path = device.path
                            self.logger.warning(f"Could not find 'keyboard' device, falling back to first RFID device found: {device_path}")
                            break
                    if not device_path:
                        self.logger.error("No RFID device found at all.")
                        return False
            
            self.device = InputDevice(device_path)
            self.device.grab()  # Exclusive access
            self.logger.info(f"RFID reader initialized on {device_path}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize RFID device: {e}")
            return False
    
    def _read_cards(self):
        """Main reading loop for RFID cards"""
        card = ""
        self.logger.info("RFID reader started, waiting for cards...")
        
        try:
            for event in self.device.read_loop():
                if self.stop_reading_flag.is_set():
                    break
                    
                if event.type == ecodes.EV_KEY:
                    key_event = categorize(event)
                    if key_event.keystate == key_event.key_down:
                        if key_event.scancode == ecodes.KEY_ENTER:
                            # Card read complete
                            if card and self.callback:
                                self.logger.info(f"Card read: {card}")
                                self.callback(card)
                            card = ""
                        else:
                            # Accumulate card digits
                            char = self.key_map.get(key_event.scancode, '')
                            if char:
                                card += char
        except Exception as e:
            if not self.stop_reading_flag.is_set():
                self.logger.error(f"Error reading RFID cards: {e}")
    
    def start_reading(self):
        """Start the RFID reading thread"""
        if not self._initialize_device():
            return False
            
        self.stop_reading_flag.clear()
        self.reading_thread = threading.Thread(target=self._read_cards, daemon=True)
        self.reading_thread.start()
        return True
    
    def stop_reading(self):
        """Stop the RFID reading thread"""
        if self.reading_thread and self.reading_thread.is_alive():
            self.stop_reading_flag.set()
            if self.device:
                try:
                    self.device.ungrab()
                    self.device.close()
                except:
                    pass
            self.reading_thread.join(timeout=2)
            self.logger.info("RFID reader stopped")

# --- GPIO Button Handler ---
class GPIOButtonHandler:
    """Handles GPIO button input for action selection after RFID card scan"""
    
    def __init__(self, checkin_pin=20, dishwasher_pin=16, coffee_pin=21):
        self.checkin_pin = checkin_pin
        self.dishwasher_pin = dishwasher_pin
        self.coffee_pin = coffee_pin
        self.logger = logging.getLogger(__name__)
        self.initialized = False
        
        if GPIO_AVAILABLE:
            self._setup_gpio()
        else:
            self.logger.warning("GPIO not available, button detection disabled")
    
    def _setup_gpio(self):
        """Initialize GPIO pins"""
        try:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.checkin_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.dishwasher_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.coffee_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            self.initialized = True
            self.logger.info(f"GPIO buttons initialized: checkin={self.checkin_pin}, dishwasher={self.dishwasher_pin}, coffee={self.coffee_pin}")
        except Exception as e:
            self.logger.error(f"Failed to initialize GPIO: {e}")
            self.initialized = False
    
    def wait_for_button_press(self, timeout=5.0):
        """Wait for button press with timeout, return action type or None"""
        if not self.initialized:
            self.logger.warning("GPIO not initialized, cannot detect button press")
            return None
        
        self.logger.info(f"Waiting for button press (timeout: {timeout}s)")
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            # Check each button (active low due to pull-up)
            if GPIO.input(self.checkin_pin) == GPIO.LOW:
                self.logger.info("Checkin button pressed")
                time.sleep(0.2)  # Debounce
                return 'checkin'
            elif GPIO.input(self.dishwasher_pin) == GPIO.LOW:
                self.logger.info("Dishwasher button pressed")
                time.sleep(0.2)  # Debounce
                return 'dishwasher'
            elif GPIO.input(self.coffee_pin) == GPIO.LOW:
                self.logger.info("Coffee button pressed")
                time.sleep(0.2)  # Debounce
                return 'coffee'
            
            time.sleep(0.1)  # Small delay to prevent excessive CPU usage
        
        self.logger.info("Button press timeout")
        return None
    
    def cleanup(self):
        """Clean up GPIO resources"""
        if self.initialized and GPIO_AVAILABLE:
            try:
                GPIO.cleanup()
                self.logger.info("GPIO cleaned up")
            except Exception as e:
                self.logger.error(f"Error cleaning up GPIO: {e}")

# --- Global Application State ---
data_manager = DataManager()
sound_manager = SoundManager()
gpio_handler = GPIOButtonHandler()
led_controller = LEDController()
card_event_queue = queue.Queue()

# Registration state tracking
registration_pending = {
    'active': False,
    'name': '',
    'mp3_file': None,
    'timestamp': None,
    'timeout': 10.0  # 10 seconds to scan card
}
registration_lock = threading.Lock()

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def handle_card_event(card_id: str):
    """Handle RFID card detection with button press for action selection"""
    logger.info(f"Card detected: {card_id}")
    led_controller.play_card_read()
    
    # Check if we're in registration mode
    with registration_lock:
        if registration_pending['active']:
            # Check if registration hasn't timed out
            logger.info("registration active")
            if (time.time() - registration_pending['timestamp']) <= registration_pending['timeout']:
                # Complete registration
                user = data_manager.register_user(
                    card_id, 
                    registration_pending['name'], 
                    registration_pending['mp3_file']
                )
                led_controller.play_success()
                logger.info(f"User registration completed: {user.name} (Card: {card_id})")
                
                # Clear registration state
                registration_pending['active'] = False
                registration_pending['name'] = ''
                registration_pending['mp3_file'] = None
                registration_pending['timestamp'] = None
                return
            else:
                # Registration timed out
                logger.info("Registration timeout - ignoring card")
                sound_manager.play_sound("error")
                led_controller.play_error()
                registration_pending['active'] = False
                return
    
    # Check if user is already registered
    user = data_manager.get_user(card_id)
    
    if not user:
        # Unknown card and not in registration mode - ignore
        logger.info(f"Unknown card {card_id} scanned - ignoring (not in registration mode)")
        return
    sound_manager.play_user_sound(user.mp3_file)
    # Known user - wait for button press to determine action
    logger.info(f"Known user {user.name}, waiting for button press...")
    led_controller.play_wait_for_button()
    action_type = gpio_handler.wait_for_button_press(timeout=5.0)
    logger.info("clearing led strip")
    led_controller.clear()
    logger.info(f"lighting it up")
    if action_type:
        # Stop the button waiting animation

        # Handle checkout logic
        if action_type == 'checkin':
            # Check if user is already checked in
            if card_id in data_manager.current_attendance:
                action_type = 'checkout'
                logger.info(f"User {user.name} already checked in, treating as checkout")
        
        # Record the action
        success = data_manager.record_action(card_id, action_type)
        if success:
            sound_manager.play_sound("success")
            logger.info(f"Action recorded: {user.name} - {action_type}")
            
            # Broadcast WebSocket notification
            broadcast_action_notification(user.name, action_type, user.mp3_file)
        else:
            sound_manager.play_sound("error")
            logger.error(f"Failed to record action: {user.name} - {action_type}")
    else:
        logger.info(f"No button pressed for user {user.name}")
        sound_manager.play_sound("error")

    # Return to idle animation
    led_controller.light_up_button(action_type, color=Color(0, 0, 255), duration_s=2)

    led_controller.play_idle_animation()
rfid_reader = RFIDReader(callback=handle_card_event)
# --- Template Filters ---
def format_duration(duration):
    """Format timedelta for display"""
    if not duration:
        return "0m"
    
    total_seconds = int(duration.total_seconds())
    
    if total_seconds < 60:
        return f"{total_seconds}s"
    elif total_seconds < 3600:
        minutes = total_seconds // 60
        return f"{minutes}m"
    else:
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        if minutes > 0:
            return f"{hours}h {minutes}m"
        return f"{hours}h"

app.jinja_env.filters['format_duration'] = format_duration

# --- WebSocket Events ---
@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info("Client connected to WebSocket")
    emit('connected', {'message': 'Connected to RFID Scoreboard'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logger.info("Client disconnected from WebSocket")

def broadcast_action_notification(user_name: str, action_type: str, mp3_file: Optional[str] = None):
    """Broadcast action notification to all connected clients"""
    action_names = {
        'checkin': 'sjekket inn',
        'checkout': 'sjekket ut', 
        'coffee': 'laget kaffe',
        'dishwasher': 'tømte oppvaskmaskinen'
    }
    
    action_icons = {
        'checkin': 'fas fa-sign-in-alt',
        'checkout': 'fas fa-sign-out-alt',
        'coffee': 'fas fa-coffee',
        'dishwasher': 'fas fa-utensils'
    }
    
    action_colors = {
        'checkin': '#28a745',
        'checkout': '#dc3545', 
        'coffee': '#6f4e37',
        'dishwasher': '#17a2b8'
    }
    
    notification_data = {
        'user_name': user_name,
        'action_type': action_type,
        'action_text': action_names.get(action_type, action_type),
        'action_icon': action_icons.get(action_type, 'fas fa-user'),
        'action_color': action_colors.get(action_type, '#6c757d'),
        'mp3_file': mp3_file,
        'timestamp': datetime.now().strftime('%H:%M:%S')
    }
    
    logger.info(f"Broadcasting action: {user_name} - {action_type}")
    socketio.emit('action_notification', notification_data)

# --- Flask Routes ---
@app.route('/')
def index():
    """Main dashboard showing all leaderboards"""
    coffee = data_manager.get_coffee_leaderboard()
    dishwasher = data_manager.get_dishwasher_leaderboard()
    attendance = data_manager.get_total_attendance_leaderboard()
    
    # Check if registration is pending
    registration_status = None
    with registration_lock:
        if registration_pending['active']:
            time_left = registration_pending['timeout'] - (time.time() - registration_pending['timestamp'])
            if time_left > 0:
                registration_status = {
                    'name': registration_pending['name'],
                    'time_left': int(time_left)
                }
            else:
                # Cleanup expired registration
                registration_pending['active'] = False
    
    return render_template('dashboard.html',
                         coffee=coffee,
                         dishwasher=dishwasher,
                         attendance=attendance,
                         registration_status=registration_status)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Serve uploaded audio files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/api/leaderboards')
def api_leaderboards():
    """API endpoint to get leaderboard data as JSON"""
    coffee = data_manager.get_coffee_leaderboard()
    dishwasher = data_manager.get_dishwasher_leaderboard()
    attendance = data_manager.get_total_attendance_leaderboard()
    
    # Format attendance data for display
    formatted_attendance = []
    for name, duration in attendance:
        # Convert timedelta to formatted string
        total_seconds = int(duration.total_seconds())
        if total_seconds < 60:
            duration_str = f"{total_seconds}s"
        elif total_seconds < 3600:
            minutes = total_seconds // 60
            duration_str = f"{minutes}m"
        else:
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            if minutes > 0:
                duration_str = f"{hours}h {minutes}m"
            else:
                duration_str = f"{hours}h"
        
        formatted_attendance.append([name, duration_str])
    
    return jsonify({
        'coffee': coffee,
        'dishwasher': dishwasher,
        'attendance': formatted_attendance
    })


@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page - enter details first, then scan card"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        
        if not name:
            flash('Navn er påkrevd!', 'error')
            return render_template('register.html')
        
        if len(name) < 2:
            flash('Navn må være minst 2 bokstaver!', 'error')
            return render_template('register.html')
        
        # Handle file upload
        mp3_file = None
        if 'audio_file' in request.files:
            file = request.files['audio_file']
            if file and file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(f"{name}_{int(time.time())}.{file.filename.rsplit('.', 1)[1].lower()}")
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                mp3_file = filename
                logger.info(f"Audio file uploaded: {filename}")
        
        # Set up registration waiting state
        with registration_lock:
            registration_pending['active'] = True
            registration_pending['name'] = name
            registration_pending['mp3_file'] = mp3_file
            registration_pending['timestamp'] = time.time()
        
        logger.info(f"Registration initiated for {name}, waiting for card scan...")
        flash(f'Registrering startet for {name}! Skann RFID-kortet ditt innen 10 sekunder.', 'info')
        
        # Redirect to a waiting page or back to main page
        return redirect(url_for('registration_wait'))
    
    # Check if there's an active registration
    with registration_lock:
        if registration_pending['active']:
            time_left = registration_pending['timeout'] - (time.time() - registration_pending['timestamp'])
            if time_left > 0:
                return render_template('register.html', 
                                     waiting=True, 
                                     name=registration_pending['name'],
                                     time_left=int(time_left))
    
    return render_template('register.html', waiting=False)

@app.route('/registration_wait')
def registration_wait():
    """Registration waiting page"""
    with registration_lock:
        if not registration_pending['active']:
            flash('Ingen registrering pågår.', 'info')
            return redirect(url_for('index'))
        
        time_left = registration_pending['timeout'] - (time.time() - registration_pending['timestamp'])
        if time_left <= 0:
            registration_pending['active'] = False
            logger.info("Registration timed out")
            flash('Registrering tidsavbrutt. Prøv igjen.', 'error')
            return redirect(url_for('register'))
        
        return render_template('registration_wait.html', 
                             name=registration_pending['name'],
                             time_left=int(time_left))

@app.route('/cancel_registration')
def cancel_registration():
    """Cancel pending registration"""
    with registration_lock:
        if registration_pending['active']:
            logger.info(f"Registration cancelled for {registration_pending['name']}")
            registration_pending['active'] = False
            registration_pending['name'] = ''
            registration_pending['mp3_file'] = None
            registration_pending['timestamp'] = None
            flash('Registrering avbrutt.', 'info')
    return redirect(url_for('index'))

@app.route('/registration_status')
def registration_status():
    """Check registration status - AJAX endpoint"""
    with registration_lock:
        if not registration_pending['active']:
            return jsonify({'status': 'not_active'})
        
        time_left = registration_pending['timeout'] - (time.time() - registration_pending['timestamp'])
        if time_left <= 0:
            # Clean up expired registration
            registration_pending['active'] = False
            registration_pending['name'] = ''
            registration_pending['mp3_file'] = None
            registration_pending['timestamp'] = None
            return jsonify({'status': 'expired'})
        
        return jsonify({
            'status': 'waiting',
            'time_left': int(time_left),
            'name': registration_pending['name']
        })

@app.route('/test_notification/<card_id>')
def test_notification(card_id):
    """Test endpoint to simulate card scanning - for development only"""
    if app.debug:
        # Simulate a card scan
        handle_card_event(card_id)
        return jsonify({'status': 'test_scan_triggered', 'card_id': card_id})
    else:
        return jsonify({'error': 'Test endpoint only available in debug mode'}), 403


@app.route('/stats')
def stats():
    """Statistics page"""
    total_users = len(data_manager.users)
    total_actions = len(data_manager.actions)
    current_attendance = len(data_manager.current_attendance)
    
    # Recent actions
    recent_actions = []
    for action in sorted(data_manager.actions, key=lambda x: x.timestamp, reverse=True)[:10]:
        user = data_manager.get_user(action.user_id)
        if user:
            recent_actions.append({
                'user_name': user.name,
                'action_type': action.action_type,
                'timestamp': action.timestamp
            })
    
    return render_template('stats.html',
                         total_users=total_users,
                         total_actions=total_actions,
                         current_attendance=current_attendance,
                         recent_actions=recent_actions)

# --- Error Handlers ---
@app.errorhandler(404)
def not_found(error):
    return render_template('error.html', error_code=404, error_message="Side ikke funnet"), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('error.html', error_code=500, error_message="Intern serverfeil"), 500

# --- Application Startup ---
def startup():
    """Initialize the application"""
    logger.info("Starting RFID Scoreboard Flask Application")
    
    # Start RFID reader
    rfid_reader.start_reading()
    
    # Start idle LED animation
    led_controller.play_idle_animation()
    
    print("=== RFID Scoreboard Flask Application ===")
    print("Features:")
    print("- ☕ Coffee Leaderboard")
    print("- 🍽️ Dishwasher Leaderboard") 
    print("- ⏰ Attendance Leaderboard")
    print("- 🔊 Sound Notifications")
    print("- 📱 Responsive Web Interface")
    print()
    print("Place your RFID card on the reader to start!")
    print("Access the web interface at: http://localhost:5001")
    print()

if __name__ == '__main__':
    try:
        startup()
        socketio.run(app, host='0.0.0.0', port=5001, debug=False,  allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.error(f"Application error: {e}")
    finally:
        rfid_reader.stop_reading()
        gpio_handler.cleanup()
        led_controller.clear()
        print("Application stopped. Goodbye!")