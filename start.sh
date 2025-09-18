#!/bin/bash#!/bin/bash

# RFID Scoreboard Flask Application Launcher# RFID Scoreboard Startup Script

# Comprehensive startup script for the sophisticated scoreboard system# Quick launcher for the sophisticated scoreboard system



echo "=== RFID Scoreboard Flask Application ==="echo "=== RFID Scoreboard Application ==="

echo "🚀 Starting sophisticated office tracking system..."echo "Starting sophisticated office tracking system..."

echo ""echo ""



# Check Python 3# Check if Python 3 is available

if ! command -v python3 &> /dev/null; thenif ! command -v python3 &> /dev/null; then

    echo "❌ Error: Python 3 is not installed"    echo "Error: Python 3 is not installed or not in PATH"

    exit 1    exit 1

fifi



# Check Flask# Check if tkinter is available

if ! python3 -c "import flask" 2>/dev/null; thenif ! python3 -c "import tkinter" 2>/dev/null; then

    echo "❌ Error: Flask is not installed"    echo "Warning: tkinter not found. Installing..."

    echo "Run: sudo apt install python3-flask"    echo "Please run: sudo apt-get install python3-tk"

    exit 1    echo ""

fifi



# Change to script directory# Change to script directory

cd "$(dirname "$0")"cd "$(dirname "$0")"



# Create data directory# Create data directory if it doesn't exist

mkdir -p datamkdir -p data

mkdir -p static

# Display configuration for HDMI output

echo "✅ System Requirements:"echo "Configuring display for HDMI output..."

echo "   - Python 3: $(python3 --version)"

echo "   - Flask: Installed"# Set DISPLAY environment variable if not set

echo "   - Data directory: Ready"if [ -z "$DISPLAY" ]; then

echo ""    export DISPLAY=:0.0

    echo "Set DISPLAY to :0.0"

echo "🔧 Hardware Requirements:"fi

echo "   - R20DC RFID Reader connected via USB"

echo "   - Compatible RFID cards (EM4100, MF S50, etc.)"# Check if X server is running, if not try to start one

echo "   - Sound system (for audio notifications)"if ! xset q >/dev/null 2>&1; then

echo ""    echo "No X server detected. Attempting to start X server..."

    

echo "🌐 Features:"    # Try to start X server on the console

echo "   - ☕ Coffee Leaderboard"    if command -v startx >/dev/null 2>&1; then

echo "   - 🍽️ Dishwasher Leaderboard"        echo "Starting X server with startx..."

echo "   - ⏰ Attendance Leaderboard"        # Start X in background and continue

echo "   - 🔊 Sound Notifications"        startx &

echo "   - 📱 Responsive Web Interface"        sleep 3

echo "   - 📊 Real-time Statistics"        export DISPLAY=:0.0

echo ""    elif command -v xinit >/dev/null 2>&1; then

        echo "Starting X server with xinit..."

echo "🚀 Starting Flask application..."        xinit &

echo "📍 Access the web interface at:"        sleep 3

echo "   Local:    http://localhost:5000"        export DISPLAY=:0.0

echo "   Network:  http://$(hostname -I | awk '{print $1}'):5000"    else

echo ""        echo "Warning: No X server available. Trying direct framebuffer..."

        # Alternative: Try to use framebuffer directly

echo "💡 Instructions:"        export DISPLAY=:0.0

echo "   1. Open the web interface in your browser"    fi

echo "   2. Place your RFID card on the reader"fi

echo "   3. Register new users or select actions"

echo "   4. View real-time leaderboards!"# Verify display is available

echo ""if xset q >/dev/null 2>&1; then

    echo "✓ Display configured successfully: $DISPLAY"

echo "Press Ctrl+C to stop the application"else

echo "============================================"    echo "⚠ Warning: Display may not be properly configured"

    echo "Trying alternative display configurations..."

# Start the Flask application    

python3 app.py    # Try different display numbers
    for disp in ":0" ":1" ":0.0" ":1.0"; do
        export DISPLAY=$disp
        if xset q >/dev/null 2>&1; then
            echo "✓ Found working display: $DISPLAY"
            break
        fi
    done
fi

echo ""
echo "Hardware Requirements:"
echo "- R20DC RFID Reader connected via USB"
echo "- Compatible RFID cards (EM4100, MF S50, etc.)"
echo "- HDMI display connected"
echo ""

echo "Display Configuration:"
echo "- DISPLAY: $DISPLAY"
echo "- Session: ${XDG_SESSION_TYPE:-tty}"
echo ""

echo "Starting application..."
python3 launcher.py

echo ""
echo "Application stopped. Goodbye!"