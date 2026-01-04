import torch.nn as nn
import torchvision.models as models

class VideoClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        base = models.efficientnet_b0(pretrained=True)
        self.cnn = nn.Sequential(*list(base.children())[:-1])
        self.lstm = nn.LSTM(input_size=1280, hidden_size=256, batch_first=True)
        self.fc = nn.Linear(256, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):  # x: (batch, frames, 3, H, W)
        B, T, C, H, W = x.size()
        x = x.view(B * T, C, H, W)
        features = self.cnn(x).squeeze(-1).squeeze(-1)
        features = features.view(B, T, -1)
        _, (hn, _) = self.lstm(features)
        out = self.fc(hn[-1])
        return self.sigmoid(out)
