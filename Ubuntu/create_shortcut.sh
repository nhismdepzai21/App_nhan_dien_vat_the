#!/bin/bash
set -e

# Get absolute paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DESKTOP_DIR="$HOME/Desktop"
RUN_SCRIPT="$SCRIPT_DIR/run_robot.sh"
SHORTCUT_FILE="$DESKTOP_DIR/Detected robot.desktop"
ICON_PATH="$PROJECT_ROOT/robot_follow_pi5/assets/logo.png"

echo "Dang tao shortcut Desktop..."

mkdir -p "$DESKTOP_DIR"

# Verify required files exist
if [ ! -f "$RUN_SCRIPT" ]; then
    echo "[LOI] Khong tim thay file: $RUN_SCRIPT"
    exit 1
fi

if [ ! -f "$ICON_PATH" ]; then
    echo "[CANH BAO] Khong tim thay icon: $ICON_PATH"
    ICON_PATH="application-x-executable"
fi

# Make run script executable
chmod +x "$RUN_SCRIPT"

# Create desktop entry file
cat > "$SHORTCUT_FILE" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Detected robot
Comment=Chay Robot Control Application
Exec=$RUN_SCRIPT
Path=$SCRIPT_DIR
Icon=$ICON_PATH
Terminal=true
StartupNotify=true
Categories=Utility;Development;
Actions=
EOF

# Set executable and trusted permissions
chmod 755 "$SHORTCUT_FILE"
gio set "$SHORTCUT_FILE" metadata::trusted true 2>/dev/null || true

echo "[THANH CONG] Da tao shortcut tai:"
echo "$SHORTCUT_FILE"
echo "Icon: $ICON_PATH"