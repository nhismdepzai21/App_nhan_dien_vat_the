import time
from typing import Self

try:
    from gpiozero import AngularServo
except:
    AngularServo = None

SERVO_ANGLES = {
            1: -69.4,
            2: -23,
            3: 38.43,
            4: 90,
}

default_position = 4
current_angle = None
is_moving = False  # Cờ để tránh xung đột

_current_angle = None


def reset_servo_state():
    global _current_angle
    _current_angle = None
    print("[SERVO] Reset _current_angle = None")


def rotate_servo(pos, force=False):
    global _current_angle

    if not AngularServo:
        print("No gpiozero")
        return

    angle = SERVO_ANGLES.get(pos, 0)

    if angle == _current_angle and not force:
        print("Servo đã ở vị trí này → bỏ qua")
        return

    try:
        servo = AngularServo(
            pin=12,
            min_angle=-90,
            max_angle=90,
            min_pulse_width=0.0006,
            max_pulse_width=0.0024
        )

        print(f"Servo -> {angle}°")

        servo.angle = angle
        _current_angle = angle

        time.sleep(0.5)

        servo.detach()
        servo.close()
    except Exception as e:
        print(f"[SERVO ERROR] Failed to rotate servo: {e}")
        _current_angle = angle  # Update angle tracking even if control failed
        raise