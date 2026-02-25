# Deployment Guide

This guide covers multiple deployment options for the Reliability Prediction Tool.

## Option 1: Streamlit Cloud (Recommended - Easiest & Free)

Streamlit Cloud is the official hosting platform for Streamlit apps and is the easiest way to deploy.

### Steps:

1. **Push your code to GitHub** (already done ✅)

2. **Go to [Streamlit Cloud](https://streamlit.io/cloud)**

3. **Sign in with your GitHub account**

4. **Click "New app"**

5. **Select your repository**: `craig-creator/reliability-prediction`

6. **Configure:**
   - **Main file path**: `app.py`
   - **Python version**: 3.11 (or latest)
   - **Branch**: `main`

7. **Click "Deploy"**

Your app will be live at: `https://your-app-name.streamlit.app`

**Benefits:**
- ✅ Free tier available
- ✅ Automatic deployments on git push
- ✅ No configuration needed
- ✅ HTTPS included
- ✅ Custom domain support

---

## Option 2: Docker Deployment (Flexible)

The included `Dockerfile` allows deployment to any Docker-compatible platform.

### Build Docker Image:

```bash
docker build -t reliability-prediction .
```

### Run Locally:

```bash
docker run -p 8501:8501 reliability-prediction
```

### Deploy to Platforms:

#### Railway
1. Go to [Railway.app](https://railway.app)
2. New Project → Deploy from GitHub
3. Select your repository
4. Railway auto-detects Dockerfile
5. Deploy!

#### Render
1. Go to [Render.com](https://render.com)
2. New → Web Service
3. Connect GitHub repository
4. Select Docker deployment
5. Deploy!

#### Fly.io
```bash
fly launch
fly deploy
```

#### AWS/GCP/Azure
- Use container services (ECS, Cloud Run, Container Instances)
- Upload Docker image to container registry
- Deploy as containerized service

---

## Option 3: Traditional Cloud Platforms

### Heroku

1. Install Heroku CLI
2. Create `Procfile`:
   ```
   web: streamlit run app.py --server.port=$PORT --server.address=0.0.0.0
   ```
3. Deploy:
   ```bash
   heroku create your-app-name
   git push heroku main
   ```

### PythonAnywhere

1. Upload files via web interface
2. Install dependencies in Bash console
3. Configure web app to run Streamlit

---

## Environment Variables

If you need to set environment variables (e.g., API keys), add them in your platform's settings:

- Streamlit Cloud: Settings → Secrets
- Docker: Use `-e` flag or `.env` file
- Other platforms: Use their environment variable settings

---

## Troubleshooting

### Port Issues
- Ensure port 8501 is exposed (or use platform's assigned port)
- Check firewall settings

### Dependencies
- All dependencies are in `requirements.txt`
- Some platforms may need `packages.txt` for system packages

### File Upload Limits
- Streamlit Cloud: 200MB per file
- Docker: Depends on container limits
- Adjust `server.maxUploadSize` in `.streamlit/config.toml` if needed

---

## Recommended: Streamlit Cloud

For the easiest deployment experience, use **Streamlit Cloud**. It's free, requires no configuration, and automatically deploys when you push to GitHub.
