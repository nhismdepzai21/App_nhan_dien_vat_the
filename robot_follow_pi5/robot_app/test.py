import time

try:
    from gpiozero import AngularServo
except:
    print("❌ Chưa cài gpiozero")
    exit()

# ⚙️ CẤU HÌNH (giống project mày)
servo = AngularServo(
    pin=12,
    min_angle=-90,
    max_angle=90,
    min_pulse_width=0.0006,
    max_pulse_width=0.0024
)

print("=== TEST SERVO TRÁI ↔ PHẢI ===")
print("CTRL + C để dừng\n")

try:
    while True:
        # 🔴 MAX TRÁI
        print("→ Quay MAX TRÁI (-90°)")
        servo.angle = -90
        time.sleep(0.5)   # thời gian quay tới vị trí

        print("⏸ Dừng 6 giây")
        time.sleep(6)

        # 🔵 MAX PHẢI
        print("→ Quay MAX PHẢI (90°)")
        servo.angle = 90
        time.sleep(0.5)

        print("⏸ Dừng 6 giây")
        time.sleep(6)

except KeyboardInterrupt:
    print("\n⛔ Dừng test")

finally:
    servo.detach()
    print("✔ Servo đã detach (hết rung)")