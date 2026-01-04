// const express = require("express");
// const mongoose = require("mongoose");
// const bcrypt = require("bcryptjs");
// const bodyParser = require("body-parser");
// const path=require("path")

// const app = express();
// app.use(bodyParser.json());

// // ✅ Connect to MongoDB
// mongoose.connect("mongodb://127.0.0.1:27017/youtubeDB", {
//     useNewUrlParser: true,
//     useUnifiedTopology: true,
// }).then(() => console.log("MongoDB Connected"))
//   .catch(err => console.log(err));

// // ✅ User Schema
// const userSchema = new mongoose.Schema({
//     name: String,
//     email: { type: String, unique: true },
//     password: String,
// });

// const User = mongoose.model("User", userSchema);

// app.get('/login',(req,res)=>{
//     res.sendFile(path.join(__dirname,"login.html"))
// })
// app.get('/login.html',(req,res)=>{
//     res.sendFile(path.join(__dirname,"login.html"))
// })


// app.get('/signup', (req, res) => {
//     res.sendFile(path.join(__dirname, "signup.html"));
// });

// app.get('/home.html',(req,res)=>{
//     res.sendFile(path.join(__dirname,"home.html"))
// })
// app.get('/upload',(req,res)=>{
//     res.sendFile(path.join(__dirname,"upload.html"))
// })

// // ✅ Sign-up Route
// app.post("/signup", async (req, res) => {
//     try {
//         const { name, email, password } = req.body;
//         const hashedPassword = await bcrypt.hash(password, 10);
//         const newUser = new User({ name, email, password: hashedPassword });
//         await newUser.save();
//         res.status(201).json({ message: "User registered successfully!" });
//     } catch (err) {
//         res.status(400).json({ error: "Email already exists or invalid data." });
//     }
// });


// // ✅ Login Route
// app.post("/login", async (req, res) => {
//     try {
//         const { email, password } = req.body;
//         const user = await User.findOne({ email });
//         if (!user) return res.status(400).json({ error: "User not found." });

//         const isMatch = await bcrypt.compare(password, user.password);
//         if (!isMatch) return res.status(400).json({ error: "Incorrect password." });

//         res.json({ message: "Login successful!", user: { name: user.name, email: user.email } });
//     } catch (err) {
//         res.status(500).json({ error: "Server error." });
//     }
// });
// // Import multer at the top if not already added
// const multer = require("multer");

// // ✅ Multer storage configuration
// const storage = multer.diskStorage({
//     destination: (req, file, cb) => {
//         cb(null, "uploads/"); // Folder where videos are saved
//     },
//     filename: (req, file, cb) => {
//         cb(null, Date.now() + "-" + file.originalname); // Unique filename
//     }
// });

// const upload = multer({ storage });

// // ✅ Video Schema
// const videoSchema = new mongoose.Schema({
//     title: String,
//     description: String,
//     filename: String,
//     uploadedBy: String,
//     email: String,
//     uploadDate: { type: Date, default: Date.now }
// });

// const Video = mongoose.model("Video", videoSchema);

// app.post("/upload", upload.single("video"), async (req, res) => {
//     try {
//         if (!req.file) {
//             return res.status(400).send("No video file uploaded.");
//         }

//         const { title, description, uploadedBy, email } = req.body;

//         const newVideo = new Video({
//             title,
//             description,
//             filename: req.file.filename,
//             uploadedBy,
//             email
//         });

//         await newVideo.save();

//         console.log("Video uploaded successfully:", req.file.filename);

//         // Redirect after successful upload
//         res.redirect("/home.html");
//     } catch (error) {
//         console.error("Upload error:", error);
//         res.status(500).send("Error uploading video.");
//     }
// });





// // ✅ Start Server
// app.listen(3000, () => console.log("Server running on http://localhost:3000"));
const express = require("express");
const mongoose = require("mongoose");
const bcrypt = require("bcryptjs");
const bodyParser = require("body-parser");
const path = require("path");
const multer = require("multer");
const session = require("express-session");

const app = express();
app.use(bodyParser.json());
app.use(express.urlencoded({ extended: true }));

// ✅ Session setup
app.use(
  session({
    secret: "supersecretkey",
    resave: false,
    saveUninitialized: false,
    cookie: { maxAge: 3600000 }, // 1 hour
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

// ✅ User Schema
const userSchema = new mongoose.Schema({
  name: String,
  email: { type: String, unique: true },
  password: String,
});
const User = mongoose.model("User", userSchema);

// ✅ Video Schema
const videoSchema = new mongoose.Schema({
  title: String,
  description: String,
  filename: String,
  uploadedBy: String,
  email: String,
  uploadDate: { type: Date, default: Date.now },
});
const Video = mongoose.model("Video", videoSchema);

// ✅ Multer setup
const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, "uploads/"),
  filename: (req, file, cb) => cb(null, Date.now() + "-" + file.originalname),
});
const upload = multer({ storage });

// ✅ Routes
app.get("/", (req, res) => {
  res.redirect("/login");
});

app.get("/login", (req, res) => {
  res.sendFile(path.join(__dirname, "login.html"));
});

app.get("/signup", (req, res) => {
  res.sendFile(path.join(__dirname, "signup.html"));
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

// ✅ Login route (store session)
app.post("/login", async (req, res) => {
  try {
    const { email, password } = req.body;
    const user = await User.findOne({ email });
    if (!user) return res.status(400).json({ error: "User not found." });

    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) return res.status(400).json({ error: "Incorrect password." });

    // ✅ Save user info in session
    req.session.user = { name: user.name, email: user.email };
    console.log("✅ Logged in user:", req.session.user);

    res.json({ message: "Login successful!" });
  } catch (err) {
    res.status(500).json({ error: "Server error." });
  }
});

// ✅ Serve uploaded videos folder publicly
app.use("/uploads", express.static(path.join(__dirname, "uploads")));

// ✅ API route to fetch all uploaded videos
app.get("/videos", async (req, res) => {
    try {
        const videos = await Video.find().sort({ uploadDate: -1 });
        res.json(videos);
    } catch (err) {
        console.error("Error fetching videos:", err);
        res.status(500).json({ error: "Failed to fetch videos" });
    }
});


// ✅ Upload route (uses session user info)
app.post("/upload", upload.single("video"), async (req, res) => {
  try {
    if (!req.session.user) {
      return res.status(401).send("Please login first.");
    }

    if (!req.file) {
      return res.status(400).send("No video file uploaded.");
    }

    const { title, description } = req.body;
    const { name, email } = req.session.user;

    const newVideo = new Video({
      title,
      description,
      filename: req.file.filename,
      uploadedBy: name,
      email,
    });

    await newVideo.save();
    console.log("🎥 Video uploaded by:", name);

    res.redirect("/home.html");
  } catch (error) {
    console.error("Upload error:", error);
    res.status(500).send("Error uploading video.");
  }
});

// ✅ Logout route
app.get("/logout", (req, res) => {
  req.session.destroy(() => res.redirect("/login"));
});

// ✅ Start server
app.listen(3000, () => console.log("Server running on http://localhost:3000"));
