from flask import Flask, render_template, Response, jsonify, request
import gunicorn
from camera import VideoCamera, show_text, emotion_dict
import random
from googleapiclient.discovery import build

app = Flask(__name__)

# YouTube API setup
YOUTUBE_API_KEY = "AIzaSyCuUW9HgGlgcFgYlMIgJVOW7zTMp16fVtk"
youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)

# No initial song recommendations from CSV
headings = ("Name", "Album", "Artist")  # Kept for template compatibility

@app.route('/')
def index():
    print("Serving index.html with no initial data")
    return render_template('index.html', headings=headings, data=[])

def gen(camera):
    print("Starting webcam feed...")
    while True:
        frame = camera.get_frame()  # Now returns only the frame (byte string)
        if frame is None:  # Check if frame is None
            print("Failed to capture frame")
            break
        print("Frame captured, size:", len(frame))
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')

@app.route('/video_feed')
def video_feed():
    print("Streaming video feed")
    return Response(gen(VideoCamera()),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/t')
def gen_table():
    print("Serving /t endpoint with no data")
    return jsonify([])

@app.route('/recommend', methods=['POST'])
def recommend():
    print("Received /recommend request")
    try:
        data = request.get_json()
        print(f"Request data: {data}")
        type = data.get('type', 'songs')  # Default to songs
        language = data.get('language', '')
        singer = data.get('singer', '')  # Can be singer for songs or genre for movies

        # Get the detected emotion from camera.py
        emotion_index = show_text[0]
        detected_emotion = emotion_dict.get(emotion_index, "Neutral")  # Default to Neutral if invalid
        print(f"Detected emotion: {detected_emotion}")

        # Get song or movie recommendations
        if type == 'songs':
            # Build YouTube search query for songs
            query = f"{detected_emotion.lower()} song"
            if singer:
                query += f" {singer}"
            if language:
                query += f" {language}"
            print(f"YouTube query for songs: {query}")

            # Search YouTube for songs
            yt_request = youtube.search().list(
                part="id,snippet",
                q=query,
                type="video",
                maxResults=10,
                videoCategoryId="10"  # Music category
            )
            response = yt_request.execute()
            recommendations = []
            for item in response["items"]:
                rec = {
                    "title": item["snippet"]["title"],
                    "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
                    "platform": "YouTube"
                }
                recommendations.append(rec)

            # If fewer than 10 results, add placeholders
            while len(recommendations) < 10:
                recommendations.append({
                    "title": f"Song {len(recommendations) + 1}",
                    "url": "https://www.youtube.com",
                    "platform": "YouTube"
                })

        elif type == 'movies':
            # Build YouTube search query for movies
            query = f"{detected_emotion.lower()} movie"
            if language:
                query += f" {language}"
            if singer:  # Use as genre
                query += f" {singer}"
            print(f"YouTube query for movies: {query}")

            # Search YouTube for movies
            yt_request = youtube.search().list(
                part="id,snippet",
                q=query,
                type="video",
                maxResults=10,
                videoCategoryId="1"  # Film & Animation category
            )
            response = yt_request.execute()
            recommendations = []
            for item in response["items"]:
                rec = {
                    "title": item["snippet"]["title"],
                    "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
                    "platform": "YouTube"
                }
                recommendations.append(rec)

        print(f"Returning recommendations: {recommendations}")
        return jsonify({
            "emotion": detected_emotion,
            "recommendations": recommendations
        })
    except Exception as e:
        print(f"Error in /recommend: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("Starting Flask app...")
    app.debug = True
    app.run()