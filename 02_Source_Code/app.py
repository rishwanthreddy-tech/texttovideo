from flask import Flask, render_template, request
from moviepy.editor import ImageClip, concatenate_videoclips, AudioFileClip
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches
import os
import random
import requests
from PIL import Image
from io import BytesIO
from bs4 import BeautifulSoup

app = Flask(__name__)

# Create folders
os.makedirs("static/images", exist_ok=True)
os.makedirs("static/audio", exist_ok=True)
os.makedirs("static/output", exist_ok=True)

# Generate content without AI
# Generate content using Pollinations AI (fixed)
def generate_content(topic, num_slides):
    slides = []

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    for i in range(num_slides):
        try:
            prompt = f"""
            Create a presentation slide on {topic}.
            Slide number {i+1}.
            Give:
            1. A short title
            2. 3 bullet points (simple sentences)
            """

            url = f"https://text.pollinations.ai/{prompt}"
            response = requests.get(url, headers=headers, timeout=8)

            if response.status_code == 200:
                text = response.text.strip()

                if len(text) > 30:
                    slides.append(text[:300])
                    continue

            raise Exception("API failed")

        except:
            # ✅ Professional fallback (structured)
            fallback = [
                f"Title: Introduction to {topic}\n• {topic} is an important concept\n• It is used in many areas\n• It helps in understanding real-world problems",

                f"Title: Importance of {topic}\n• Plays a key role in daily life\n• Improves knowledge and skills\n• Widely used in different fields",

                f"Title: Applications of {topic}\n• Used in education and industry\n• Helps solve complex problems\n• Supports modern technology",

                f"Title: Advantages of {topic}\n• Makes work easier\n• Saves time and effort\n• Increases efficiency",

                f"Title: Future of {topic}\n• Rapidly growing field\n• More innovations expected\n• Useful for future generations"
            ]

            slides.append(fallback[i % len(fallback)])

    return slides
# Fetch topic-based real images
def get_topic_image(topic, index):
    path = f"static/images/img{index}.jpg"

    API_KEY = "eMEh2JfaNpeIGVwRwr5fx3lIGLpsy02heJ7gFh2i0ZCgEZ8qLHCAHBCR"   # 🔴 paste your key here

    headers = {
        "Authorization": API_KEY
    }

    try:
        url = f"https://api.pexels.com/v1/search?query={topic}&per_page=10"
        response = requests.get(url, headers=headers)
        data = response.json()

        photos = data.get("photos", [])

        if len(photos) == 0:
            raise Exception("No images found")

        img_url = photos[index % len(photos)]["src"]["landscape"]

        img_data = requests.get(img_url).content

        with open(path, "wb") as f:
            f.write(img_data)

        # Ensure valid image
        img = Image.open(path)
        img = img.convert("RGB")
        img.save(path, "JPEG")

    except Exception as e:
        print("Image error:", e)

        # fallback image
        img = Image.new("RGB", (1280, 720), color=(220, 220, 220))
        draw = ImageDraw.Draw(img)
        draw.text((200, 300), topic, fill=(0, 0, 0))
        img.save(path, "JPEG")

    return path
# Fetch placeholder images for each slide
def fetch_images(num_slides, topic):
    paths = []
    for i in range(num_slides):
        path = get_topic_image(topic, i)
        paths.append(path)
    return paths

# Create audio for each slide
def create_audio(slides):
    audio_paths = []
    for i, text in enumerate(slides):
        tts = gTTS(text)
        path = f"static/audio/audio{i}.mp3"
        tts.save(path)
        audio_paths.append(path)
    return audio_paths

# Create video from images + audio
def create_video(images, audios, slides):
    clips = []

    for i, (img_path, audio_path, text) in enumerate(zip(images, audios, slides)):
        audio_clip = AudioFileClip(audio_path)

        # Canvas size
        W, H = 1280, 720

        # Create canvas
        canvas = Image.new("RGB", (W, H), color=(255, 255, 255))
        draw = ImageDraw.Draw(canvas)

        # Load image
        img = Image.open(img_path).convert("RGB")
        img = img.resize((W // 2, H))

        # ---------- ALTERNATING IMAGE ----------
        if i % 2 == 0:
            canvas.paste(img, (0, 0))           # LEFT
            text_x = W // 2 + 60
        else:
            canvas.paste(img, (W // 2, 0))      # RIGHT
            text_x = 60

        # ---------- CLEAN TEXT ----------
        import re, textwrap

        clean_text = text.replace("**", "")
        lines = clean_text.split("\n")

        title = re.sub(r"Slide\s*\d+[:\-]*", "", lines[0], flags=re.IGNORECASE).strip()
        content_lines = lines[1:]

        # ---------- FORMAT CONTENT ----------
        formatted_content = ""

        for line in content_lines:
            line = line.replace("•", "").replace("-", "").strip()

            if not line:
                continue

            wrapped = textwrap.wrap(line, width=30)

            if wrapped:
                # First line with bullet
                formatted_content += "• " + wrapped[0] + "\n"

                # Remaining lines without bullet
                for w in wrapped[1:]:
                    formatted_content += "   " + w + "\n"

                formatted_content += "\n"

        # ---------- FONTS ----------
        title_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 50)
        content_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30)

        # ---------- DRAW TITLE ----------
        title_lines = textwrap.wrap(title, width=25)
        y = 60

        for t in title_lines:
            draw.text((text_x, y), t, fill="black", font=title_font)
            y += 60

        # ---------- DRAW CONTENT ----------
        draw.multiline_text(
            (text_x, y + 20),
            formatted_content,
            fill="black",
            font=content_font,
            spacing=10
        )

        # ---------- SAVE TEMP IMAGE ----------
        temp_path = f"static/output/temp_{i}.jpg"
        canvas.save(temp_path)

        # ---------- CREATE VIDEO CLIP ----------
        clip = ImageClip(temp_path).set_duration(audio_clip.duration)
        clip = clip.set_audio(audio_clip)

        clips.append(clip)

    # ---------- MERGE ----------
    video = concatenate_videoclips(clips, method="compose")

    output_path = "static/output/final_video.mp4"
    video.write_videofile(output_path, fps=24)

    return output_path

# Create PPT
def create_ppt(slides, images):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    import re

    prs = Presentation()

    for i, (text, img_path) in enumerate(zip(slides, images)):
        slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank slide

        # ---------- CLEAN TEXT ----------
        clean_text = text.replace("**", "")
        lines = clean_text.split("\n")

        title = re.sub(r"Slide\s*\d+[:\-]*", "", lines[0], flags=re.IGNORECASE).strip()
        content_lines = lines[1:]

        bullets = []
        for line in content_lines:
            line = line.replace("•", "").replace("-", "").strip()
            if line:
                bullets.append(line)

        # ---------- DIMENSIONS ----------
        slide_width = prs.slide_width
        slide_height = prs.slide_height
        half_width = slide_width // 2

        # ---------- ALTERNATE ----------
        if i % 2 == 0:
            img_left = 0
            text_left = half_width
        else:
            img_left = half_width
            text_left = 0

        # ---------- IMAGE (FULL HALF, NO GAP) ----------
        slide.shapes.add_picture(
            img_path,
            img_left,
            0,
            width=half_width,
            height=slide_height
        )

        # ---------- TEXT BOX (STRICT HALF AREA) ----------
        textbox = slide.shapes.add_textbox(
            text_left + Inches(0.4),
            Inches(0.6),
            half_width - Inches(0.8),
            slide_height - Inches(1.2)
        )

        tf = textbox.text_frame
        tf.clear()

        # 🔴 IMPORTANT: STOP TEXT AUTO SHRINK
        tf.word_wrap = True

        # ---------- TITLE ----------
        title_para = tf.add_paragraph()
        title_para.text = title
        title_para.font.size = Pt(32)
        title_para.font.bold = True

        # Space after title
        space_para = tf.add_paragraph()
        space_para.text = ""

        # ---------- BULLETS ----------
        for b in bullets:
            p = tf.add_paragraph()
            p.text = b
            p.level = 0
            p.font.size = Pt(20)

    ppt_path = "static/output/presentation.pptx"
    prs.save(ppt_path)

    return ppt_path
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        topic = request.form["topic"]
        num_slides = int(request.form["num_slides"])
        slides = generate_content(topic, num_slides)
        images = fetch_images(num_slides, topic)
        audios = create_audio(slides)
        video = create_video(images, audios, slides)
        ppt = create_ppt(slides, images)
        return render_template("index.html", video=video, ppt=ppt)
    return render_template("index.html", video=None, ppt=None)

if __name__ == "__main__":
    app.run(debug=True)