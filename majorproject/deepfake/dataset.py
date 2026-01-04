import os
import torch
import cv2
from torch.utils.data import Dataset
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

        video_tensor = torch.stack(frames)
        return video_tensor, label
