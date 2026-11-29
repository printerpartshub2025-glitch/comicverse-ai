
import streamlit as st
import fitz
import pytesseract
from PIL import Image, ImageDraw, ImageFont
from deep_translator import GoogleTranslator
from concurrent.futures import ThreadPoolExecutor
import io
import os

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


def translate_one(args):
    text, target_language = args
    try:
        translator = GoogleTranslator(
            source="auto",
            target=target_language
        )
        return translator.translate(text) or text
    except Exception:
        return text


if uploaded_file and st.button("🌍 Translate My Comic"):

    try:
        doc = fitz.open(
            stream=uploaded_file.read(),
            filetype="pdf"
        )

        output = fitz.open()

        progress = st.progress(0)
        status = st.empty()

        total_pages = len(doc)

        font_path = (
            "/usr/share/fonts/truetype/noto/"
            "NotoSansDevanagari-Regular.ttf"
        )

        if not os.path.exists(font_path):
            font_path = (
                "/usr/share/fonts/truetype/dejavu/"
                "DejaVuSans.ttf"
            )

        for page_no, page in enumerate(doc):

            status.text(
                f"Processing page {page_no + 1} of {total_pages}..."
            )

            pix = page.get_pixmap(
                matrix=fitz.Matrix(2, 2)
            )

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

                lines[key]["boxes"].append(
                    (x, y, x + w, y + h)
                )

            draw = ImageDraw.Draw(image)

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

                entries.append(
                    (original, x1, y1, x2, y2)
                )

            # Translate lines in parallel
            with ThreadPoolExecutor(max_workers=3) as executor:

                results = list(
                    executor.map(
                        translate_one,
                        [
                            (entry[0], languages[target])
                            for entry in entries
                        ]
                    )
                )

            # Draw translated text
            for entry, translated in zip(entries, results):

                original, x1, y1, x2, y2 = entry

                draw.rectangle(
                    (x1 - 2, y1 - 2, x2 + 2, y2 + 2),
                    fill="white"
                )

                font_size = max(12, min(30, y2 - y1 + 4))

                font = ImageFont.truetype(
                    font_path,
                    font_size
                )

                draw.text(
                    (x1, y1),
                    translated or original,
                    fill="black",
                    font=font
                )

            # Convert translated image into PDF page
            image_bytes = io.BytesIO()
            image.save(image_bytes, format="PNG")

            new_page = output.new_page(
                width=page.rect.width,
                height=page.rect.height
            )

            new_page.insert_image(
                new_page.rect,
                stream=image_bytes.getvalue()
            )

            progress.progress(
                (page_no + 1) / total_pages
            )

        # Save final PDF
        pdf_bytes = output.tobytes()

        output.close()
        doc.close()

        status.success("Translation completed!")

        st.download_button(
            label="📥 Download Translated Comic",
            data=pdf_bytes,
            file_name="ComicVerse_Translated.pdf",
            mime="application/pdf"
        )

    except Exception as e:
        st.error(f"Error: {str(e)}")
