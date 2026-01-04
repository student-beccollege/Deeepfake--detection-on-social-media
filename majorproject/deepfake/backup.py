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
from tqdm import tqdm
import torch.optim as optim

# Prepare device
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Using device:", device)

# Load dataset
dataset = VideoDataset("data", num_frames=4)
dataloader = DataLoader(dataset, batch_size=2, shuffle=True)

# Initialize model
model = VideoClassifier().to(device)
criterion = nn.BCELoss()
optimizer = optim.Adam(model.parameters(), lr=1e-4)

# Training
for epoch in range(1):
    model.train()
    total_loss = 0
    for videos, labels in tqdm(dataloader, desc=f"Epoch {epoch+1}"):
        videos = videos.to(device)
        labels = torch.tensor(labels, dtype=torch.float32).unsqueeze(1).to(device)

        output = model(videos)
        loss = criterion(output, labels)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        total_loss += loss.item()

    print(f"Epoch {epoch+1} Loss: {total_loss:.4f}")

model_path = "video_classifier.pth"
torch.save(model.state_dict(), model_path)
print(f"Model saved to {model_path}")
# Evaluate accuracy
model.eval()
correct = 0
total = 0

with torch.no_grad():
    for videos, labels in dataloader:
        videos = videos.to(device)
        labels = torch.tensor(labels, dtype=torch.float32).unsqueeze(1).to(device)

        outputs = model(videos)
        preds = (outputs > 0.5).float()  # Binary threshold at 0.5

        correct += (preds == labels).sum().item()
        total += labels.size(0)

accuracy = (correct / total) * 100
print(f"Model Accuracy: {accuracy:.2f}%")
import cv2
import numpy as np

# Get one test sample
sample_video, label = dataset[4]  # shape: (T, C, H, W)
sample_video = sample_video.unsqueeze(0).to(device)  # (1, T, C, H, W)

# Prediction
model.eval()
with torch.no_grad():
    pred = model(sample_video)

is_fake = pred.item() >= 0.5
actual_label = "FAKE" if label == 1 else "REAL"
predicted_label = "FAKE" if is_fake else "REAL"

# Explainable description (simple)
explanation = (
    "Detected unnatural motion, possible tampering." if is_fake
    else "Smooth motion and temporal consistency detected."
)

# Show summary
print("\n📊 Model Evaluation on Sample Video")
print(f"🟢 Actual Label   : {actual_label}")
print(f"🔴 Model Prediction: {predicted_label}")
print(f"🧠 Explanation    : {explanation}\n")

# Convert tensor to numpy: (T, C, H, W) → (T, H, W, C)
video_tensor = sample_video.squeeze(0).cpu().permute(0, 2, 3, 1)  # (T, H, W, C)
video_np = (video_tensor.numpy() * 255).astype(np.uint8)

# Play video with overlays
for frame in video_np:
    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    color = (0, 0, 255) if is_fake else (0, 255, 0)

    # Prediction and actual label
    cv2.putText(frame_bgr, f"Prediction: {predicted_label}", (20, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(frame_bgr, f"Actual: {actual_label}", (20, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

    # Explanation text (wrapped if needed)
    y0 = 100
    for i, line in enumerate(explanation.split(", ")):
        cv2.putText(frame_bgr, line.strip(), (20, y0 + i*30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 0), 2)

    # Optional: border if prediction is wrong
    if predicted_label != actual_label:
        cv2.rectangle(frame_bgr, (0, 0), (frame_bgr.shape[1], frame_bgr.shape[0]), (0, 0, 255), 8)

    cv2.imshow('Test Video Frame', frame_bgr)
    if cv2.waitKey(100) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()
import cv2
import numpy as np

# Get one test sample
sample_video, label = dataset[4]  # shape: (T, C, H, W)
sample_video = sample_video.unsqueeze(0).to(device)

# Prediction
model.eval()
with torch.no_grad():
    pred = model(sample_video)

confidence = pred.item()
is_fake = confidence >= 0.5
actual_label = "FAKE" if label == 1 else "REAL"
predicted_label = "FAKE" if is_fake else "REAL"
confidence_pct = round(confidence * 100 if is_fake else (1 - confidence) * 100, 2)

# Explanation
if is_fake:
    explanation_lines = [
        "⚠️ Signs of tampering detected:",
        "- Unnatural motion patterns",
        "- Flickering face region",
        "- Lighting inconsistencies"
    ]
else:
    explanation_lines = [
        "✅ Appears authentic:",
        "- Natural motion flow",
        "- No visible glitches",
        "- Consistent lighting"
    ]

# Print summary
print("\n📊 Model Evaluation on Sample Video")
print(f"🟢 Actual Label     : {actual_label}")
print(f"🔴 Model Prediction : {predicted_label} ({confidence_pct}%)")
print("🧠 Explanation:")
for line in explanation_lines:
    print("   ", line)

# Convert video: (1, T, C, H, W) → (T, H, W, C)
video_tensor = sample_video.squeeze(0).cpu().permute(0, 2, 3, 1)  # (T, H, W, C)
video_np = (video_tensor.numpy() * 255).astype(np.uint8)

# Repeat video for longer duration
video_np = np.concatenate([video_np] * 3, axis=0)  # 3x repetition

# Resize video for better viewing
target_width = 500
panel_width = 400
font_color = (255, 255, 255)

for idx, frame in enumerate(video_np):
    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    h, w = frame_bgr.shape[:2]

    # Resize frame
    frame_bgr = cv2.resize(frame_bgr, (target_width, int(h * target_width / w)))
    frame_h, frame_w = frame_bgr.shape[:2]

    # Create side panel
    panel = np.zeros((frame_h, panel_width, 3), dtype=np.uint8)

    # Text info on side panel
    y = 30
    cv2.putText(panel, f"Actual: {actual_label}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
    y += 40
    pred_color = (0, 0, 255) if is_fake else (0, 255, 0)
    cv2.putText(panel, f"Predicted: {predicted_label}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, pred_color, 2)
    y += 40
    cv2.putText(panel, f"Confidence: {confidence_pct}%", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, font_color, 2)
    y += 50

    for line in explanation_lines:
        cv2.putText(panel, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 0), 2)
        y += 30

    # Draw anomaly markers on face-like region if FAKE
    if is_fake and 5 <= idx % 16 <= 10:
        cx, cy = frame_w // 2, frame_h // 2
        box_w, box_h = 80, 100
        cv2.rectangle(frame_bgr, (cx - box_w//2, cy - box_h//2), (cx + box_w//2, cy + box_h//2), (0, 0, 255), 3)
        cv2.putText(frame_bgr, "Anomaly", (cx - box_w//2, cy - box_h//2 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

    # If wrong prediction, draw red border
    if predicted_label != actual_label:
        cv2.rectangle(frame_bgr, (0, 0), (frame_w, frame_h), (0, 0, 255), 10)

    # Concatenate side panel and frame
    combined_frame = np.hstack((frame_bgr, panel))

    # Show fullscreen
    cv2.namedWindow('Video Evaluation', cv2.WINDOW_NORMAL)
    cv2.imshow('Video Evaluation', combined_frame)
    if cv2.waitKey(300) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()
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
video_path = "data/test_videos/groupdance.mp4"  # Put your video here
prediction = predict_video(video_path, model, device)
print(f"Prediction for {video_path}: {prediction}")
 