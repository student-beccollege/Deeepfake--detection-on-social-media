import cv2

video_path = "test_video/sample.mp4"

cap = cv2.VideoCapture(video_path)

if not cap.isOpened():
    print("❌ Cannot open video file.")
else:
    print("✅ Video opened successfully.")
    count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        count += 1
    print("Total frames read:", count)

cap.release()
