import torch
from torch.utils.data import DataLoader
import torch.nn as nn
import torch.optim as optim
from tqdm import tqdm
from dataset import VideoDataset
from model import VideoClassifier

# Device
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Using device:", device)

# Dataset & Loader
dataset = VideoDataset("data", num_frames=4)
dataloader = DataLoader(dataset, batch_size=2, shuffle=True)

# Model
model = VideoClassifier().to(device)
criterion = nn.BCELoss()
optimizer = optim.Adam(model.parameters(), lr=1e-4)

# Training loop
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

# Save model
torch.save(model.state_dict(), "video_classifier.pth")
print("✅ Model saved to video_classifier.pth")
