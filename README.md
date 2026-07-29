# 🎬 IMAX Ticket Alert

Polls Fandango every 60 seconds and texts you the moment IMAX tickets go on sale.

## Setup (5 minutes)

### 1. Twilio (for SMS)
1. Go to [twilio.com](https://www.twilio.com) → sign up (Pay as you go)
2. From your console, grab:
   - Account SID
   - Auth Token
   - Your Twilio phone number (they give you one during setup)

### 2. Push to GitHub
```bash
# Create a new repo on GitHub (e.g. "imax-alert"), then:
cd imax-alert
git init
git add .
git commit -m "initial commit"
git remote add origin https://github.com/YOUR_USERNAME/imax-alert.git
git push -u origin main
```

### 3. Deploy to Render
1. Go to [render.com](https://render.com) → sign up (free)
2. Click **"New +"** → **"Background Worker"**
3. Connect your GitHub repo
4. Settings:
   - **Runtime:** Python
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python main.py`
5. Add **Environment Variables:**
   - `TWILIO_ACCOUNT_SID` → your SID
   - `TWILIO_AUTH_TOKEN` → your token
   - `TWILIO_FROM_NUMBER` → your Twilio number (e.g. +12125551234)
   - `YOUR_PHONE_NUMBER` → your cell (e.g. +12125559876)
   - `POLL_INTERVAL` → `60` (seconds)
6. Click **"Create Background Worker"**

### 4. Done!
You'll get a confirmation text when it starts. Then just wait for 🎬 alerts.

## Adding Movies

Edit the `WATCHLIST` in `main.py`:

1. Find the movie on Fandango
2. Grab the ID and slug from the URL:
   ```
   https://www.fandango.com/godzilla-minus-zero-2026-243973/movie-overview
                             ^^^^^^^^^^^^^^^^^^^^^^^^       ^^^^^^
                             slug                           ID
   ```
3. Add an entry to the list
4. Push to GitHub → Render auto-redeploys

## Costs
- **Render:** Free (Background Worker on free plan)
- **Twilio:** ~$1/month for a phone number + $0.0079 per text sent
- **Total:** About $1/month

## Notes
- The script sends you a startup text so you know it's running
- It won't spam you — once it alerts for a movie, it won't alert again
- If Render restarts the worker (they do on free tier ~weekly), it sends another startup text
- Dune 3 is in the watchlist but already marked as available on drop70mm, so you might get an immediate alert for that one
