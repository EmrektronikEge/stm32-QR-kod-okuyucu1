import time
from datetime import datetime
import cv2
import serial
from tinydb import Query, TinyDB

PORT = "COM10"
BAUD = 115200
DB_PATH = r"C:\Users\aydem\qr_kayitlar.json"
DOGRU_QR = "https://kimlik.ege.edu.tr/Identity/Account/Login?ReturnUrl=%2F"
COOLDOWN_SEC = 5.0


def send_uart(ser, cmd_byte):
    ser.reset_input_buffer()
    ser.write(cmd_byte)
    time.sleep(0.2)
    return ser.read_all()


def blink_twice(ser):
    for _ in range(2):
        send_uart(ser, b"1")
        time.sleep(0.25)
        send_uart(ser, b"0")
        time.sleep(0.25)


def main():
    db = TinyDB(DB_PATH)
    table = db.table("qr_okumalar")
    Qr = Query()

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Kamera acilamadi (VideoCapture(0)).")
        db.close()
        return

    detector = cv2.QRCodeDetector()
    last_action_time = 0.0

    try:
        with serial.Serial(PORT, BAUD, timeout=1) as ser:
            time.sleep(0.5)
            print(f"Hazir (Bekleme: {COOLDOWN_SEC} sn). Cikmak icin 'q' tusuna bas.")

            while True:
                ret, frame = cap.read()
                if not ret:
                    print("Kare okunamadi.")
                    break

                data, bbox, _ = detector.detectAndDecode(frame)
                now = time.time()

                if data and (now - last_action_time) >= COOLDOWN_SEC:
                    last_action_time = time.time()
                    ts = datetime.now().isoformat(timespec="seconds")

                    if data == DOGRU_QR:
                        existing = table.get(Qr.kod == data)
                        if existing:
                            new_count = existing.get("scan_count", 1) + 1
                            table.update(
                                {"scan_count": new_count, "last_seen": ts},
                                Qr.kod == data,
                            )
                        else:
                            new_count = 1
                            table.insert(
                                {
                                    "kod": data,
                                    "first_seen": ts,
                                    "last_seen": ts,
                                    "scan_count": new_count,
                                }
                            )

                        blink_twice(ser)
                        print(f"[{ts}] Dogru QR okundu (Tekrar: {new_count}) -> LED 2 kez yanip sondu.")
                    else:
                        send_uart(ser, b"0")
                        print(f"[{ts}] Yanlış QR kod")

                cv2.imshow("QR Okuyucu", frame)
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        db.close()


if __name__ == "__main__":
    main()
