
import streamlit as st
import fitz
import pytesseract
from PIL import Image, ImageDraw, ImageFont
from deep_translator import GoogleTranslator
import io
import os
import textwrap

st.set_page_config(page_title="ComicVerse AI", page_icon="📚")

st.title("📚 ComicVerse AI")
st.write("Translate your comics into your language!")

uploaded_file = st.file_uploader(
    "Upload Comic PDF", type=["pdf"]
)

languages = {
    "Hindi": "hi",
    "English": "en",
    "French": "fr",
    "Spanish": "es",
    "German": "de",
    "Japanese": "ja",
    "Korean": "ko",
    "Chinese": "zh-CN"
}

target = st.selectbox("Choose language", list(languages.keys()))

if uploaded_file and st.button("🌍 Translate My Comic"):
    try:
        doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
        output = fitz.open()
        translator = GoogleTranslator(
            source="auto",
            target=languages[target]
        )

        progress = st.progress(0)
        status = st.empty()

        for page_no, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            image = Image.open(
                io.BytesIO(pix.tobytes("png"))
            ).convert("RGB")

            data = pytesseract.image_to_data(
                image,
                lang="eng",
                output_type=pytesseract.Output.DICT
            )

            lines = {}

            for i, word in enumerate(data["text"]):
                word = word.strip()
                if not word:
                    continue

                key = (
                    data["block_num"][i],
                    data["par_num"][i],
                    data["line_num"][i]
                )

                if key not in lines:
                    lines[key] = {
                        "words": [],
                        "boxes": []
                    }

                lines[key]["words"].append(word)

                x = data["left"][i]
                y = data["top"][i]
                w = data["width"][i]
                h = data["height"][i]
                lines[key]["boxes"].append((x, y, x+w, y+h))

            draw = ImageDraw.Draw(image)

            font_path = (
                "/usr/share/fonts/truetype/noto/"
                "NotoSansDevanagari-Regular.ttf"
            )

            if not os.path.exists(font_path):
                font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

            for line in lines.values():
                
from concurrent.futures import ThreadPoolExecutor

entries = []

for line in lines.values():
    original = " ".join(line["words"])

    if len(original) < 2:
        continue

    boxes = line["boxes"]
    x1 = min(b[0] for b in boxes)
    y1 = min(b[1] for b in boxes)
    x2 = max(b[2] for b in boxes)
    y2 = max(b[3] for b in boxes)

    entries.append((original, x1, y1, x2, y2))

def translate_one(text):
    return translator.translate(text)

with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(
        executor.map(
            translate_one,
            [entry[0] for entry in entries]
        )
    )

for entry, translated in zip(entries, results):
    original, x1, y1, x2, y2 = entry

    draw.rectangle(
        (x1-2, y1-2, x2+2, y2+2),
        fill="white"
    )

    font_size = max(12, y2-y1)
    font = ImageFont.truetype(font_path, font_size)

    draw.text(
        (x1, y1),
        translated or original,
        fill="black",
        font=font
    )

                
