const express = require("express");
const mongoose = require("mongoose");
const bcrypt = require("bcryptjs");
const bodyParser = require("body-parser");
const path = require("path");
const multer = require("multer");
const { spawn } = require("child_process");
const session = require("express-session");
const fs = require("fs");

const app = express();
app.use(bodyParser.json());
app.use(express.urlencoded({ extended: true }));

// ✅ Ensure upload folder exists
if (!fs.existsSync("uploads")) {
  fs.mkdirSync("uploads");
}

// ✅ Session setup
app.use(
  session({
    secret: "supersecretkey",
    resave: false,
    saveUninitialized: false,
    cookie: { maxAge: 3600000 },
  })
);

// ✅ MongoDB connection
mongoose
  .connect("mongodb://127.0.0.1:27017/youtubeDB", {
    useNewUrlParser: true,
    useUnifiedTopology: true,
  })
  .then(() => console.log("MongoDB Connected"))
  .catch((err) => console.log(err));

// ✅ Schemas
const commentSchema = new mongoose.Schema({
  text: String,
  user: String,
  date: { type: Date, default: Date.now },
});

const videoSchema = new mongoose.Schema({
  title: String,
  description: String,
  filename: String,
  uploadedBy: String,
  email: String,
  uploadDate: { type: Date, default: Date.now },
  likes: { type: Number, default: 0 },
  shares: { type: Number, default: 0 },
  views: { type: Number, default: 0 },
  comments: [commentSchema],
});

const userSchema = new mongoose.Schema({
  name: String,
  email: { type: String, unique: true },
  password: String,
  followers: [String],
  following: [String],
});

const User = mongoose.model("User", userSchema);
const Video = mongoose.model("Video", videoSchema);

// ✅ Multer setup
const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, "uploads/"),
  filename: (req, file, cb) => cb(null, Date.now() + "-" + file.originalname),
});
const upload = multer({ storage });

// ✅ Get logged-in user info
app.get("/me", (req, res) => {
  if (!req.session.user) {
    return res.status(401).json({ error: "Not logged in" });
  }
  res.json(req.session.user);
});


// ✅ Routes
app.get("/", (req, res) => res.redirect("/login"));
app.get("/login", (req, res) => res.sendFile(path.join(__dirname, "login.html")));
app.get("/signup", (req, res) => res.sendFile(path.join(__dirname, "signup.html")));

app.get("/home", (req, res) => {
  if (!req.session.user) return res.redirect("/login");
  res.sendFile(path.join(__dirname, "home.html"));
});

app.get("/home.html", (req, res) => {
  if (!req.session.user) return res.redirect("/login");
  res.sendFile(path.join(__dirname, "home.html"));
});
app.get("/upload.html", (req, res) => {
  if (!req.session.user) return res.redirect("/login");
  res.sendFile(path.join(__dirname, "upload.html"));
});



// ✅ Signup route
app.post("/signup", async (req, res) => {
  try {
    const { name, email, password } = req.body;
    const hashedPassword = await bcrypt.hash(password, 10);
    const newUser = new User({ name, email, password: hashedPassword });
    await newUser.save();
    res.status(201).json({ message: "User registered successfully!" });
  } catch (err) {
    res.status(400).json({ error: "Email already exists or invalid data." });
  }
});

// ✅ Login route
app.post("/login", async (req, res) => {
  try {
    const { email, password } = req.body;
    const user = await User.findOne({ email });
    if (!user) return res.status(400).json({ error: "User not found." });

    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) return res.status(400).json({ error: "Incorrect password." });

    req.session.user = { name: user.name, email: user.email };
    console.log("✅ Logged in user:", req.session.user);
    res.json({ message: "Login successful!" });
  } catch {
    res.status(500).json({ error: "Server error." });
  }
});

// ✅ Serve uploaded files
app.use("/uploads", express.static(path.join(__dirname, "uploads")));

// ✅ Fetch all videos
app.get("/videos", async (req, res) => {
  try {
    const videos = await Video.find().sort({ uploadDate: -1 });
    res.json(videos);
  } catch {
    res.status(500).json({ error: "Failed to fetch videos" });
  }
});

// ✅ Upload + Deepfake detection route
app.post("/upload", upload.single("video"), async (req, res) => {
  if (!req.session.user) return res.status(401).json({ error: "Please login first." });
  if (!req.file) return res.status(400).json({ error: "No video uploaded." });

  const videoPath = path.resolve(req.file.path);
  console.log("📁 Uploaded:", videoPath);
  console.log("🧠 Running deepfake detection...");

  // 🔥 Run Python deepfake detection
  const python = spawn("python", ["predict1.py", videoPath]);

  let output = "";
  python.stdout.on("data", (data) => (output += data.toString()));
  python.stderr.on("data", (data) => console.error(`⚠️ Python error: ${data}`));

  python.on("close", async (code) => {
    console.log("✅ Python script finished.");
    console.log("📊 Output:", output);

    try {
      const result = JSON.parse(output.trim());
      const { name, email } = req.session.user;
      const { title, description } = req.body;

      if (result.label === "REAL") {
        console.log("✅ Video is REAL — saving to DB.");

        const newVideo = new Video({
          title,
          description,
          filename: req.file.filename,
          uploadedBy: name,
          email,
        });
        await newVideo.save();

        res.status(200).json({
          deepfakeDetected: false,
          message: "Video accepted and saved successfully.",
          result,
        });
      } else {
        console.log("🚫 Video is FAKE — deleting file.");
        fs.unlinkSync(videoPath);
        res.status(200).json({
          deepfakeDetected: true,
          message: "Video rejected — detected as FAKE.",
          result,
        });
      }
    } catch (err) {
      console.error("❌ Error parsing model output:", err);
      res.status(500).json({ error: "Model output invalid or not JSON." });
    }
  });
});

// ✅ Like video
app.post("/like/:id", async (req, res) => {
  try {
    const { action } = req.body;
    const video = await Video.findById(req.params.id);
    if (!video) return res.status(404).json({ error: "Video not found" });

    if (action === "like") video.likes++;
    else if (action === "unlike" && video.likes > 0) video.likes--;

    await video.save();
    res.json({ likes: video.likes });
  } catch {
    res.status(500).json({ error: "Failed to like video" });
  }
});

// ✅ Comment
app.post("/comment/:id", async (req, res) => {
  try {
    const { text } = req.body;
    if (!req.session.user) return res.status(401).json({ error: "Login required" });

    const video = await Video.findById(req.params.id);
    if (!video) return res.status(404).json({ error: "Video not found" });

    video.comments.push({ text, user: req.session.user.name });
    await video.save();
    res.json(video.comments);
  } catch {
    res.status(500).json({ error: "Failed to add comment" });
  }
});

// ✅ Share
app.post("/share/:id", async (req, res) => {
  try {
    const video = await Video.findById(req.params.id);
    if (!video) return res.status(404).json({ error: "Video not found" });
    video.shares++;
    await video.save();
    res.json({ shares: video.shares });
  } catch {
    res.status(500).json({ error: "Failed to update share count" });
  }
});


// app.post("/view/:id", async (req, res) => {
//   try {
//     const video = await Video.findByIdAndUpdate(
//       req.params.id,
//       { $inc: { views: 1 } },
//       { new: true }
//     );

//     if (!video) {
//       return res.status(404).json({ error: "Video not found" });
//     }

//     // ✅ Send the full updated video back
//     res.json({ success: true, views: video.views });
//   } catch (err) {
//     console.error("❌ Error updating view:", err);
//     res.status(500).json({ error: "Failed to update views" });
//   }
// });


app.post("/view/:id", async (req, res) => {
  const video = await Video.findById(req.params.id);
  if (!video)
    return res.status(404).json({ success: false, message: "Video not found" });

  video.views++;
  await video.save();

  res.json({ success: true, views: video.views });
});





// ✅ Follow / Unfollow
// ✅ Follow / Unfollow (fixed)
app.post("/follow", async (req, res) => {
  const { targetEmail, action } = req.body;
  const currentUserEmail = req.session.user?.email;
  if (!currentUserEmail) return res.status(401).json({ error: "Login required" });

  const user = await User.findOne({ email: currentUserEmail });
  const target = await User.findOne({ email: targetEmail });
  if (!user || !target) return res.status(404).json({ error: "User not found" });

  if (action === "follow") {
    await User.updateOne(
      { email: currentUserEmail },
      { $addToSet: { following: targetEmail } }
    );
    await User.updateOne(
      { email: targetEmail },
      { $addToSet: { followers: currentUserEmail } }
    );
  } else {
    await User.updateOne(
      { email: currentUserEmail },
      { $pull: { following: targetEmail } }
    );
    await User.updateOne(
      { email: targetEmail },
      { $pull: { followers: currentUserEmail } }
    );
  }

  res.json({ message: `${action} success` });
});


// ✅ Logout
app.get("/logout", (req, res) => {
  req.session.destroy(() => res.redirect("/login"));
});

// ✅ Start server
app.listen(3000, () => console.log("🚀 Server running on http://localhost:3000"));
