# Use a slim Python image
FROM python:3.11-slim

# Install system dependencies (yt-dlp needs ffmpeg/curl occasionally)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install
# (I'll generate a requirements.txt in the next step)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application
COPY . .

# Environment variables (to be overridden at runtime)
ENV OPENAI_API_KEY=""
ENV NOTION_API_KEY=""
ENV NOTION_PARENT_PAGE_ID=""
ENV PORT=5000

# Expose the port
EXPOSE 5000

# Run the Flask app
CMD ["python", "app.py"]
