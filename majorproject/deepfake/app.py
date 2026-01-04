import os
import cv2
import torch
import numpy as np
import streamlit as st
from PIL import Image
from torchvision import transforms
from pytubefix import YouTube
from model import VideoClassifier

# ---------------- SETTINGS ----------------
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
MODEL_PATH = "video_classifier.pth"
NUM_FRAMES = 4          # Must match training
IMAGE_SIZE = 112        # Must match training
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# ---------------- LOAD MODEL ----------------
@st.cache_resource
def load_model():
    model = VideoClassifier().to(device)
    model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
    model.eval()
    return model

model = load_model()

# ---------------- FUNCTIONS ----------------
def download_video(url):
    import ssl
    ssl._create_default_https_context = ssl._create_stdlib_context
    try:
        url = url.strip()
        if "youtu.be/" in url:
            video_id = url.split("/")[-1]
            url = f"https://www.youtube.com/watch?v={video_id}"
        elif "youtube.com/shorts/" in url:
            video_id = url.split("/")[-1]
            url = f"https://www.youtube.com/watch?v={video_id}"

        yt = YouTube(url, use_oauth=False, allow_oauth_cache=True)
        stream = yt.streams.filter(progressive=True, file_extension="mp4").order_by("resolution").desc().first()
        if not stream:
            st.error("⚠️ No downloadable MP4 stream found for this video.")
            return None, None

        out_path = stream.download(output_path=DOWNLOAD_DIR)
        return out_path, yt.title
    except Exception as e:
        st.error(f"⚠️ Error downloading video: {e}")
        return None, None

def predict_video(video_path, model, device, num_frames=NUM_FRAMES, image_size=IMAGE_SIZE):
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
        if frame.shape[-1] == 4:  # RGBA -> RGB
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame = transform(frame)
        frames.append(frame)

    cap.release()
    if len(frames) == 0:
        return None, None

    # Sample or pad frames to fixed number
    if len(frames) >= num_frames:
        indices = np.linspace(0, len(frames) - 1, num_frames, dtype=int)
        frames = [frames[i] for i in indices]
    else:
        while len(frames) < num_frames:
            frames.append(frames[-1])

    # [batch, T, C, H, W]
    video_tensor = torch.stack(frames).unsqueeze(0).to(device)

    with torch.no_grad():
        pred = model(video_tensor)
        if pred.dim() == 2:  # [1,1] -> squeeze
            pred = pred.squeeze(1)
        pred = torch.sigmoid(pred)  # Convert logits to probability
        score = pred.item()

    label = "FAKE" if score >= 0.5 else "REAL"
    return label, score

# ---------------- STREAMLIT UI ----------------
st.set_page_config(page_title="🎥 DeepVision — Deepfake Detector", layout="wide")
st.title("🎥 DeepVision — Deepfake Video Detector")

if "video_path" not in st.session_state:
    st.session_state.video_path = None

option = st.radio("Choose Input Type:", ["📁 Upload Video", "🌐 YouTube Link"])

# ---------------- Upload video ----------------
if option == "📁 Upload Video":
    uploaded_file = st.file_uploader("Upload a video file", type=["mp4", "mov", "avi"])
    if uploaded_file is not None:
        path = os.path.join(DOWNLOAD_DIR, uploaded_file.name)
        with open(path, "wb") as f:
            f.write(uploaded_file.read())
        st.session_state.video_path = path
        st.video(path)

# ---------------- YouTube link ----------------
elif option == "🌐 YouTube Link":
    url = st.text_input("Paste YouTube or Shorts link:")
    if st.button("⬇️ Download Video"):
        if url.strip():
            with st.spinner("Downloading video..."):
                path, title = download_video(url)
                if path:
                    st.session_state.video_path = path
                    st.video(path)
        else:
            st.warning("Please enter a valid YouTube link.")

# ---------------- Prediction ----------------
if st.session_state.video_path:
    if st.button("🔍 Analyze Video"):
        with st.spinner("Processing video frames..."):
            label, score = predict_video(st.session_state.video_path, model, device)
            if label is None:
                st.error("⚠️ Failed to process video.")
            else:
                color = "lime" if label == "REAL" else "red"
                st.markdown(f"<h3>🎯 Prediction: <span style='color:{color}'>{label}</span></h3>", unsafe_allow_html=True)
                st.markdown(f"**Confidence Score:** `{score:.4f}`")
                if label == "FAKE":
                    st.warning("⚠️ This video appears AI-generated or manipulated.")
                else:
                    st.success("✅ This video appears authentic.")
