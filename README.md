# 🇯🇵 Instagram Reel to Notion Travel Scraper

A standalone, Dockerized automation tool that extracts travel intelligence from Instagram Reels (restaurants, sightseeing, language tips, etc.) and syncs them directly to a Notion page.

Designed to work as a background service: send a Reel URL from your phone, and see the details appear on your Notion board moments later.

## 🚀 How It Works

1.  **Trigger**: You send a POST request with a Reel URL to the Flask API.
2.  **Scrape**: The app uses `yt-dlp` (with optional session cookies) to fetch the Reel's metadata and caption.
3.  **Extract**: OpenAI's `gpt-4o-mini` processes the text to extract *any* useful travel information (names, locations, specialties, tips, or Japanese phrases).
4.  **Sync**: The extracted data is appended as a bulleted list to your specified Notion page, complete with a Google Maps search link for any physical locations.

## 🛠 Features

- **General Extraction**: Inclusive logic that captures food, sites, museums, language tips, and general travel advice.
- **Smart Mapping**: Automatically generates Google Maps links for physical locations.
- **Dockerized**: Easy deployment on any server or NAS.
- **Asynchronous**: Responds immediately to your device while processing the Reel in the background.

## 📦 Deployment (Standalone)

### 1. Prerequisites
- **OpenAI API Key**: For processing the captions.
- **Notion API Key & Page ID**: The internal integration token and the ID of the page you want to update.
- **Docker**: Installed on your server.

### 2. Setup Cookies (Optional but Recommended)
To avoid Instagram's login walls, export your Instagram `sessionid` cookie to a `cookies.txt` file in the project root.
- Format: Just the raw `sessionid` string inside the file.

### 3. Run with Docker

```bash
# Build the image
docker build -t insta-notion-scraper .

# Run the container
docker run -d \
  -p 5000:5000 \
  --name travel-scraper \
  -e OPENAI_API_KEY="your_openai_key" \
  -e NOTION_API_KEY="your_notion_key" \
  -e NOTION_PARENT_PAGE_ID="your_notion_page_id" \
  -v $(pwd)/cookies.txt:/app/cookies.txt \
  insta-notion-scraper
```

## 📱 Mobile Implementation (iOS/Android)

The best way to use this is to create a shortcut on your phone that appears in the "Share" menu.

### iOS Shortcuts Setup:
1.  Create a new Shortcut named **"Send to Japan Planner"**.
2.  Set it to receive **URLs** from the Share Sheet.
3.  Add a **"Get Contents of URL"** action:
    - **URL**: `http://YOUR_SERVER_IP:5000/process-reel`
    - **Method**: `POST`
    - **Headers**: `Content-Type: application/json`
    - **Request Body**: `JSON`
    - **Fields**: `url` -> (Input URL)
4.  Now, whenever you see a cool Reel, hit Share -> Send to Japan Planner!

## 🧪 API Reference

**POST** `/process-reel`
```json
{
  "url": "https://www.instagram.com/reel/..."
}
```
**Response**: `202 Accepted`

---
*Built for the Japan Planning project.*
