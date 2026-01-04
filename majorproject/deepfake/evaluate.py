import torch
from torch.utils.data import DataLoader
from dataset import VideoDataset
from model import VideoClassifier
import torch.nn as nn

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

dataset = VideoDataset("data", num_frames=4)
dataloader = DataLoader(dataset, batch_size=2, shuffle=False)

model = VideoClassifier().to(device)
model.load_state_dict(torch.load("video_classifier.pth", map_location=device))
model.eval()

criterion = nn.BCELoss()
correct = 0
total = 0

with torch.no_grad():
    for videos, labels in dataloader:
        videos = videos.to(device)
        labels = torch.tensor(labels, dtype=torch.float32).unsqueeze(1).to(device)
        outputs = model(videos)
        preds = (outputs > 0.5).float()
        correct += (preds == labels).sum().item()
        total += labels.size(0)

accuracy = (correct / total) * 100
print(f"📈 Model Accuracy: {accuracy:.2f}%")
