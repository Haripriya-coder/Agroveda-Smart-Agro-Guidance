const express = require("express");
const app = express();
const PORT = 3000;
const path = require("path");
const mysql = require("mysql2");
const axios = require("axios");
const cors = require("cors");
const { createProxyMiddleware } = require("http-proxy-middleware");
require("dotenv").config();

// ==========================
// MIDDLEWARE
// ==========================
app.use(cors());
// Note: express.json() removed from global scope

// ==========================
// PROXY — Flask handles these
// ==========================
const flaskProxy = createProxyMiddleware({
  target: "http://127.0.0.1:5000",
  changeOrigin: true,
  cookieDomainRewrite: "localhost",
  on: {
    proxyReq: function(proxyReq, req, res) {
      if (req.body) {
        const bodyData = JSON.stringify(req.body);
        proxyReq.setHeader('Content-Type', 'application/json');
        proxyReq.setHeader('Content-Length', Buffer.byteLength(bodyData));
        proxyReq.write(bodyData);
      }
    }
  },
  onProxyRes: function(proxyRes, req, res) {
    if (proxyRes.headers["location"]) {
      proxyRes.headers["location"] = proxyRes.headers["location"]
        .replace("http://127.0.0.1:5000", "http://localhost:3000")
        .replace("http://localhost:5000",  "http://localhost:3000");
    }
  },
  onError: function(err, req, res) {
    console.log("Proxy error:", err.message, "on route:", req.url);
    res.status(502).send("Flask not reachable. Run: python app.py");
  }
});

const agroProxy = createProxyMiddleware({
  target: "http://127.0.0.1:8000",
  changeOrigin: true,
  pathRewrite: { '^/agro': '' },  // ← strip /agro prefix
  onError: function(err, req, res) {
    res.status(502).send("AgroFusion API not reachable. Run: python agro_api.py");
  }
});

// Disease Detection proxy (port 5001)
const diseaseProxy = createProxyMiddleware({
  target: "http://127.0.0.1:5001",
  changeOrigin: true,
  onError: function(err, req, res) {
    res.status(502).send("Disease API not reachable. Run: python disease_api.py");
  }
});

app.use("/agro", agroProxy);
app.use("/schemes",        flaskProxy);
app.use("/login",          flaskProxy);
app.use("/logout",         flaskProxy);
app.use("/admin",          flaskProxy);
app.use("/api/match",      flaskProxy);
app.use("/api/signup",     flaskProxy);
app.use("/api/login",      flaskProxy);
app.use("/api/feedback",   flaskProxy);
app.use("/api/stats",      flaskProxy);
app.use("/api/notify",     flaskProxy);
app.use("/api/add_scheme", flaskProxy);
app.use("/api/disease", diseaseProxy);
app.use("/api/auth-status",  flaskProxy);
app.use("/api/admin-login",  flaskProxy);


// ==========================
// STATIC FILES
// ==========================
app.use(express.static(path.join(__dirname,"image")));

// ==========================
// NODE PAGE ROUTES
// ==========================
app.get("/", (req, res) => {
  res.sendFile(path.join(__dirname, "index.html"));
});
app.get("/plant_guidance", (req, res) => {
  res.sendFile(path.join(__dirname, "plant_guidance.html"));
});
app.get("/weather", (req, res) => {
  res.sendFile(path.join(__dirname, "weather.html"));
});
app.get("/disease_detection", (req, res) => {
  res.sendFile(path.join(__dirname, "disease_detection.html"));
});
app.get("/login", (req, res) => {
  res.sendFile(path.join(__dirname, "login.html"));
});
app.get("/admin", (req, res) => {
  res.sendFile(path.join(__dirname, "admin.html"));
});

// ==========================
// MYSQL
// ==========================
const db = mysql.createConnection({
  host: "localhost",
  user: "root",
  password: "root",
  database: "crop_management"
});

db.connect(err => {
  if (err) { console.log("MySQL failed ❌", err); return; }
  console.log("MySQL connected ✅");

  db.query(`CREATE TABLE IF NOT EXISTS weather_data (
    id INT AUTO_INCREMENT PRIMARY KEY,
    date DATE, city VARCHAR(50),
    temperature FLOAT, humidity INT,
    rainfall FLOAT, wind_speed FLOAT
  )`);

  db.query(`CREATE TABLE IF NOT EXISTS crop_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    city VARCHAR(50), crop VARCHAR(50),
    recommended_date DATE, temperature FLOAT,
    rainfall FLOAT, humidity INT,
    wind FLOAT, suitability VARCHAR(30),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
  )`);
});

// ==========================
// WEATHER API
// ==========================
app.get("/api/weather", async (req, res) => {
  const { lat, lon, city } = req.query;
  const queryCity = city || "Chennai";
  try {
    const apiUrl = (lat && lon)
      ? `http://api.weatherapi.com/v1/forecast.json?key=${process.env.WEATHER_API_KEY}&q=${lat},${lon}&days=7`
      : `http://api.weatherapi.com/v1/forecast.json?key=${process.env.WEATHER_API_KEY}&q=${queryCity}&days=7`;
    const response = await axios.get(apiUrl);
    const weatherArray = response.data.forecast.forecastday.map(day => {
      const entry = {
        date: day.date, city: queryCity,
        temp: day.day.avgtemp_c, humidity: day.day.avghumidity,
        wind: day.day.maxwind_kph, rain: day.day.totalprecip_mm
      };
      db.query(
        "INSERT INTO weather_data (date,city,temperature,humidity,rainfall,wind_speed) VALUES (?,?,?,?,?,?)",
        [entry.date, queryCity, entry.temp, entry.humidity, entry.rain, entry.wind]
      );
      return entry;
    });
    res.json(weatherArray);
  } catch (err) {
    res.status(500).json({ error: "Weather API error" });
  }
});

// ==========================
// CROP HISTORY
// ==========================
app.post("/api/store-crop", express.json(), (req, res) => {
  const { city, crop, date, temp, rain, humidity, wind, suitability } = req.body;
  db.query(
    `INSERT INTO crop_history (city,crop,recommended_date,temperature,rainfall,humidity,wind,suitability)
     VALUES (?,?,?,?,?,?,?,?)`,
    [city, crop, date, temp, rain, humidity, wind, suitability],
    (err) => {
      if (err) return res.status(500).json({ error: "DB error" });
      res.json({ success: true });
    }
  );
});

app.get("/api/history", (req, res) => {
  db.query("SELECT * FROM crop_history ORDER BY created_at DESC", (err, rows) => {
    if (err) return res.status(500).json({ error: "DB error" });
    res.json(rows);
  });
});

// ==========================
// START
// ==========================
app.listen(PORT, () => {
  console.log(`Server running on http://localhost:${PORT}`);
});