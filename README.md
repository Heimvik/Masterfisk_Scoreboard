# 🏢 RFID Scoreboard Flask Application

A sophisticated Flask web application for tracking office activities using an R20DC RFID card reader. Features beautiful responsive web interface, real-time leaderboards, custom sound notifications, LED feedback, and comprehensive user management.

## ✨ Features

### 📊 Three Dynamic Leaderboards
- **☕ Coffee Leaderboard** - Track who makes coffee for the office
- **🍽️ Dishwasher Leaderboard** - Track who empties the dishwasher
- **⏰ Attendance Leaderboard** - Track current office presence duration

### 🎨 Modern Web Interface
- **Responsive Design** - Works on desktop, tablet, and mobile
- **Real-time Updates** - Auto-refreshing leaderboards and card detection
- **Beautiful Visuals** - Modern gradient design with hover effects
- **Intuitive UX** - Simple card-tap workflow for all actions

### 🔊 Smart Features
- **Custom Sound Notifications** - Users can upload personal MP3 files
- **LED Visual Feedback** - RGB LED strip shows status and button prompts
- **Auto-detection** - Instant recognition of known/unknown cards
- **Live Statistics** - Comprehensive stats and recent activity tracking
- **Persistent Storage** - All data saved automatically in JSON format

## 🔧 Hardware Requirements

### RFID Reader
- **Model**: R20DC (125Khz/13.56Mhz)
- **Interface**: USB HID (plug and play)
- **Cards**: EM4100, TK4100, SMC4001, MF S50/S70, Ntag203
- **Range**: Up to 100mm
- **Indicators**: Dual LED (Red=standby, Green=read) + Buzzer

### System
- **Computer**: Raspberry Pi 4 or any Linux system with USB
- **Audio**: Speakers/headphones for sound notifications (aux output)
- **LEDs**: WS2812B/NeoPixel LED strip (optional)
- **Buttons**: 3 physical buttons for action selection
- **Network**: WiFi/Ethernet for web interface access

## 🚀 Complete Setup Guide

### 1. System Preparation

First, ensure your Raspberry Pi is up to date:

```bash
sudo apt update && sudo apt upgrade -y
```

### 2. Install System Dependencies

```bash
# Install Python and required packages
sudo apt install -y python3-flask python3-pip python3-pygame
sudo apt install -y python3-evdev python3-rpi.gpio

# Install audio utilities
sudo apt install -y pulseaudio alsa-utils

# For LED support (if using NeoPixels)
sudo pip3 install rpi_ws281x adafruit-circuitpython-neopixel --break-system-packages
```

### 3. Download/Clone Application

```bash
# Create directory and navigate
mkdir ~/scoreboard
cd ~/scoreboard

# Copy or clone all application files here
# Ensure you have: app.py, templates/, static/, start.sh
```

### 4. Hardware Setup

#### RFID Reader Connection
1. Connect R20DC reader via USB to Raspberry Pi
2. Verify connection:
```bash
lsusb | grep -i "hid\|input"
# Should show USB HID device

# Check input devices
ls /dev/input/event*
# Note the event number (usually event5)
```

#### Audio Setup
```bash
# Test audio output (should hear tone)
speaker-test -t sine -f 1000 -l 1

# Set audio output to aux/headphones
sudo raspi-config
# Advanced Options → Audio → Force 3.5mm jack
```

#### LED Strip (Optional)
- Connect WS2812B LED strip to GPIO18 (PWM pin)
- Connect power and ground appropriately
- Test with included LED test functions

### 5. User Permissions

```bash
# Add user to required groups
sudo usermod -a -G input,audio,gpio $USER

# For RFID device access
sudo chmod 666 /dev/input/event*

# Logout and login again for groups to take effect
```

### 6. Application Configuration

Edit the device path in `app.py` if needed:
```python
# Find your RFID device
ls /dev/input/event*

# Update in app.py if different from event5
RFID_DEVICE = '/dev/input/event5'
```

## 🚀 Starting the Application

### Method 1: Direct Python Execution
```bash
cd ~/scoreboard
python3 app.py
```

### Method 2: Using Start Script
```bash
cd ~/scoreboard
chmod +x start.sh
./start.sh
```

### Method 3: Auto-start on Boot (Recommended)

Create systemd service:
```bash
sudo nano /etc/systemd/system/rfid-scoreboard.service
```

Add the following content:
```ini
[Unit]
Description=RFID Scoreboard
After=network.target sound.target

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory=/home/pi/scoreboard
ExecStart=/usr/bin/python3 /home/pi/scoreboard/app.py
Restart=always
RestartSec=10

# Audio environment
Environment=PULSE_RUNTIME_PATH=/run/user/1000/pulse

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
sudo systemctl enable rfid-scoreboard
sudo systemctl start rfid-scoreboard
sudo systemctl status rfid-scoreboard  # Check status
```

## 🌐 Remote Access via SSH

### SSH into Raspberry Pi

From your computer:
```bash
# Find Pi IP address first
nmap -sn 192.168.1.0/24  # Scan local network

# Or check on Pi directly
hostname -I

# SSH into Pi
ssh pi@[PI_IP_ADDRESS]
# Example: ssh pi@192.168.1.100
```

### Start Application via SSH
```bash
# After SSH connection
cd ~/scoreboard

# Start application
python3 app.py

# Or use tmux/screen for persistent session
tmux new-session -d -s scoreboard 'cd ~/scoreboard && python3 app.py'
```

### Remote Monitoring
```bash
# View logs via SSH
tail -f ~/scoreboard/scoreboard.log

# Check application status
ps aux | grep app.py

# Monitor system resources
htop
```

## 📱 Using the Web Interface

### Access the Dashboard
- **Local (on Pi)**: http://localhost:5001
- **Network**: http://[PI_IP_ADDRESS]:5001
- **Example**: http://192.168.1.100:5001

### Basic Workflow

#### 1. User Registration
1. Place an unregistered RFID card on the reader
2. Web interface shows registration form
3. Enter your full name
4. **Upload MP3 file** (optional) - your personal sound
5. Click "Register User"
6. User is now registered in the system

#### 2. Daily Usage
1. Place your registered card on the reader
2. **LED strip shows button prompts** (different colors for each action)
3. Press the corresponding physical button:
   - **Button 1**: Coffee (☕) - Record making coffee
   - **Button 2**: Dishwasher (🍽️) - Record emptying dishwasher  
   - **Button 3**: Attendance (⏰) - Check in/out of office
4. **Custom sound plays** if you uploaded one
5. Action is recorded and leaderboards update

#### 3. View Results
- Leaderboards update automatically in real-time
- View detailed statistics page
- All actions logged with timestamps

## 📁 File Structure

```
scoreboard/
├── app.py                 # Main Flask application
├── start.sh              # Startup script
├── README.md             # This documentation
├── templates/            # HTML templates
│   ├── base.html         # Base template with styling
│   ├── dashboard.html    # Main leaderboards page
│   ├── register.html     # User registration form
│   ├── action.html       # Action selection interface
│   └── stats.html        # Statistics page
├── uploads/              # User-uploaded sound files
├── data/                 # Data storage (auto-created)
│   ├── users.json        # User registrations
│   └── actions.json      # Action history
└── scoreboard.log        # Application logs
```

## 🎵 Custom Sound System

### Uploading Personal Sounds
1. During registration, click "Choose File"
2. Select an MP3 file (max 5MB recommended)
3. Sound will play when you tap your card

### Sound File Requirements
- **Format**: MP3
- **Size**: Under 5MB recommended
- **Length**: 1-3 seconds for best experience
- **Quality**: Any bitrate (will be normalized)

### Technical Details
- Sounds stored in `uploads/` directory
- Played via pygame mixer through aux output
- Fallback to default sounds if file missing
- Automatic volume normalization

## 🎯 Technical Architecture

### RFID Processing
- **Device**: Reads from `/dev/input/event5` (HID device)
- **Library**: Uses `evdev` for direct input capture
- **Threading**: Background thread monitors card events
- **Debouncing**: 0.5 second cooldown prevents duplicate reads

### Web Framework
- **Flask**: Lightweight Python web server
- **Bootstrap 5**: Responsive CSS framework
- **WebSockets**: Real-time updates for card events
- **AJAX**: Asynchronous data updates

### Hardware Control
- **LED Strip**: WS2812B via `rpi_ws281x` library
- **GPIO**: Physical buttons via `RPi.GPIO`
- **Audio**: pygame mixer for sound output

### Data Management
- **Storage**: JSON files for users and actions
- **Persistence**: Atomic writes prevent data corruption
- **Caching**: In-memory objects for performance
- **Backup**: Automatic timestamped backups

## 🔍 Troubleshooting

### RFID Not Reading
```bash
# Check USB connection
lsusb | grep -i hid

# Check input devices
ls -la /dev/input/event*

# Test device permissions
sudo evtest /dev/input/event5  # Replace with your device

# Check application logs
tail -f scoreboard.log
```

### Web Interface Issues
```bash
# Check if Flask is running
ps aux | grep app.py

# Check port availability
netstat -tlnp | grep 5001

# Test local connection
curl http://localhost:5001

# Check firewall (if enabled)
sudo ufw status
sudo ufw allow 5001
```

### Audio Problems
```bash
# Check audio system
pulseaudio --check -v

# Test speakers/headphones
speaker-test -t sine -f 1000 -l 1

# Check audio devices
aplay -l

# Set audio output to 3.5mm jack
sudo raspi-config  # Advanced → Audio → Force 3.5mm
```

### LED Issues
```bash
# Check GPIO permissions
groups $USER  # Should include 'gpio'

# Test LED strip connection
python3 -c "
import board
import neopixel
pixels = neopixel.NeoPixel(board.D18, 10)
pixels[0] = (255, 0, 0)  # Red
"
```

### Permission Issues
```bash
# Fix RFID device permissions
sudo chmod 666 /dev/input/event*

# Add user to groups
sudo usermod -a -G input,audio,gpio $USER

# Restart application
sudo systemctl restart rfid-scoreboard
```

## 📊 Data Storage

### users.json
```json
{
  "1234567890": {
    "card_id": "1234567890",
    "name": "John Doe",
    "mp3_file": "john_doe_sound.mp3",
    "registered_at": "2025-09-18T10:30:00"
  }
}
```

### actions.json
```json
[
  {
    "user_id": "1234567890",
    "action_type": "coffee",
    "timestamp": "2025-09-18T14:30:00"
  }
]
```

## 🛠️ Customization

### Leaderboard Periods
Edit in `app.py`:
```python
def get_coffee_leaderboard(self, days: int = 30):  # Change days
```

### Visual Styling
Edit CSS in `templates/base.html`:
```css
:root {
    --primary: #667eea;    # Primary color
    --secondary: #764ba2;  # Secondary color
}
```

### LED Patterns
Modify LED functions in `app.py`:
```python
def play_card_read(self):
    # Customize LED animations
```

### Sound Configuration
Adjust audio settings in SoundManager class:
```python
def __init__(self):
    pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
```

## 🔐 Security Considerations

- **Local Storage**: All data stored locally, no external transmission
- **File Permissions**: Restrict access to data files if needed
- **Network Security**: Consider VPN for remote access
- **User Privacy**: Sound files stored locally only

## 📈 Monitoring & Maintenance

### Log Monitoring
```bash
# Real-time log viewing
tail -f scoreboard.log

# Search for errors
grep -i error scoreboard.log

# View recent activity
tail -n 50 scoreboard.log
```

### Data Backup
```bash
# Backup data files
cp data/*.json backup/
cp uploads/*.mp3 backup/

# Automated backup script
*/30 * * * * cp /home/pi/scoreboard/data/*.json /home/pi/backup/
```

### System Status
```bash
# Check service status
sudo systemctl status rfid-scoreboard

# View service logs
journalctl -u rfid-scoreboard -f

# Monitor resources
htop
```

## 🚀 Advanced Configuration

### Environment Variables
Create `.env` file:
```bash
FLASK_PORT=5001
RFID_DEVICE=/dev/input/event5
LED_COUNT=10
DEBUG_MODE=false
```

### Custom Actions
Add new action types by modifying:
1. Button configuration in GPIO handler
2. Action processing in DataManager
3. Web interface templates

### Multiple Readers
Support multiple RFID readers by:
1. Detecting all HID devices
2. Spawning multiple reader threads
3. Coordinating events through central handler

---

**🎉 Your sophisticated RFID scoreboard system is now ready!**

*Complete with Flask web interface, custom sounds, LED feedback, and real-time leaderboards for the ultimate office activity tracking experience.*