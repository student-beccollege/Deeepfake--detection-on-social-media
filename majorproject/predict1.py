import torch
import torch.nn as nn
import torchvision.models as models
from torchvision import transforms
import cv2
import numpy as np
import sys
import json

# ✅ Define the model
class VideoClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        base = models.efficientnet_b0(pretrained=True)
        self.cnn = nn.Sequential(*list(base.children())[:-1])
        self.lstm = nn.LSTM(input_size=1280, hidden_size=256, batch_first=True)
        self.fc = nn.Linear(256, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        B, T, C, H, W = x.size()
        x = x.view(B * T, C, H, W)
        features = self.cnn(x).squeeze(-1).squeeze(-1)
        features = features.view(B, T, -1)
        _, (hn, _) = self.lstm(features)
        out = self.fc(hn[-1])
        return self.sigmoid(out)


# ✅ Video prediction function
def predict_video(video_path, model, device, num_frames=4, image_size=112):
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Resize((image_size, image_size)),
    ])

    cap = cv2.VideoCapture(video_path)
    frames = []

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame = transform(frame)
        frames.append(frame)
    cap.release()

    if not frames:
        return "ERROR"

    total = len(frames)
    if total >= num_frames:
        indices = np.linspace(0, total - 1, num_frames, dtype=int)
        frames = [frames[i] for i in indices]
    else:
        while len(frames) < num_frames:
            frames.append(frames[-1])

    video_tensor = torch.stack(frames).unsqueeze(0).to(device)

    with torch.no_grad():
        pred = model(video_tensor)

    return "FAKE" if pred.item() >= 0.5 else "REAL"


# ✅ MAIN EXECUTION (entry point)
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No video path provided"}))
        sys.exit(1)

    video_path = sys.argv[1]

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = VideoClassifier().to(device)
    checkpoint = torch.load("model_state.pth", map_location=device)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    result = predict_video(video_path, model, device)

    # 🧩 Output JSON for Node.js
    print(json.dumps({"label": result}))
