from torch.utils.data import Dataset, DataLoader
import os
import torch
import cv2
from torchvision import transforms
import numpy as np

class VideoDataset(Dataset):
    def __init__(self, root_dir, num_frames=16, transform=None):
        self.root_dir = root_dir
        self.video_paths = []
        self.labels = []
        self.num_frames = num_frames
        self.transform = transform or transforms.Compose([
            transforms.ToTensor(),
            transforms.Resize((112, 112)),
        ])

        for label_folder in ["REAL", "FAKE"]:
            folder_path = os.path.join(root_dir, label_folder)
            for file in os.listdir(folder_path):
                if file.endswith(".mp4"):
                    self.video_paths.append(os.path.join(folder_path, file))
                    self.labels.append(0 if label_folder == "REAL" else 1)

    def __len__(self):
        return len(self.video_paths)

    def __getitem__(self, idx):
        path = self.video_paths[idx]
        label = self.labels[idx]

        cap = cv2.VideoCapture(path)
        frames = []
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = self.transform(frame)
            frames.append(frame)
        cap.release()

        # Adjust to fixed number of frames
        total = len(frames)
        if total >= self.num_frames:
            indices = np.linspace(0, total - 1, self.num_frames, dtype=int)
            frames = [frames[i] for i in indices]
        else:
            while len(frames) < self.num_frames:
                frames.append(frames[-1])

        video_tensor = torch.stack(frames)  # [T, C, H, W]
        return video_tensor, label
import torch.nn as nn
import torchvision.models as models

class VideoClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        base = models.efficientnet_b0(pretrained=True)
        self.cnn = nn.Sequential(*list(base.children())[:-1])  # Remove final classification layer
        self.lstm = nn.LSTM(input_size=1280, hidden_size=256, batch_first=True)
        self.fc = nn.Linear(256, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):  # x: (batch, frames, 3, 224, 224)
        B, T, C, H, W = x.size()
        x = x.view(B * T, C, H, W)
        features = self.cnn(x).squeeze(-1).squeeze(-1)  # [B*T, 1280]
        features = features.view(B, T, -1)              # [B, T, 1280]
        _, (hn, _) = self.lstm(features)
        out = self.fc(hn[-1])
        return self.sigmoid(out)
import cv2
import torch
from torchvision import transforms
import numpy as np

# 1️⃣ Load the trained model before prediction
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = VideoClassifier().to(device)
model.load_state_dict(torch.load("video_classifier.pth", map_location=device))
model.eval()

# 2️⃣ Define the prediction function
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

    # Adjust to fixed number of frames
    total = len(frames)
    if total >= num_frames:
        indices = np.linspace(0, total - 1, num_frames, dtype=int)
        frames = [frames[i] for i in indices]
    else:
        while len(frames) < num_frames:
            frames.append(frames[-1])

    video_tensor = torch.stack(frames).unsqueeze(0).to(device)  # (1, T, C, H, W)

    with torch.no_grad():
        pred = model(video_tensor)

    return "FAKE" if pred.item() >= 0.5 else "REAL"

# 3️⃣ Make a prediction
video_path = "data/test_videos/rv2.mp4"  # Put your video here
prediction = predict_video(video_path, model, device)
print(f"Prediction for {video_path}: {prediction}")

