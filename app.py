
import streamlit as st
import fitz
import pytesseract
from PIL import Image, ImageDraw, ImageFont, features
from deep_translator import GoogleTranslator
import io
import glob
import os
import time

st.set_page_config(
    page_title="ComicVerse AI",
    page_icon="📚"
)

st.title("📚 ComicVerse AI")
st.write("Translate your comics into your language!")

uploaded_file = st.file_uploader(
    "Upload Comic PDF",
    type=["pdf"]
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

target = st.selectbox(
    "Choose language",
    list(languages.keys())
)

language_code = languages[target]


# --------------------------------
# TRANSLATION WITH RATE LIMITING
# --------------------------------

def translate_all_texts(texts, language, progress_text):

    translator = GoogleTranslator(
        source="en",
        target=language
    )

    results = []

    total = len(texts)

    for index, text in enumerate(texts):

        translated = None
        error_message = None

        progress_text.text(
            f"Translating text {index + 1} of {total}..."
        )

        for attempt in range(3):

            try:

                translated = translator.translate(text)

                if not translated:
                    raise Exception("Empty translation")

                error_message = None
                break

            except Exception as e:

                error_message = str(e)

                if attempt < 2:

                    wait_time = 10 * (attempt + 1)

                    progress_text.warning(
                        f"Translation limit/error. "
                        f"Retrying after {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

        results.append(
            (translated, error_message)
        )

        # Avoid sending requests too quickly
        if index < total - 1:
            time.sleep(1.5)

    return results


# --------------------------------
# FONT SETTINGS
# --------------------------------

def get_font_path(language):

    if language == "hi":

        font_path = (
            "/usr/share/fonts/truetype/noto/"
            "NotoSerifDevanagari-Bold.ttf"
        )

        if os.path.exists(font_path):
            return font_path

        font_files = glob.glob(
            "/usr/share/fonts/**/*Devanagari*.ttf",
            recursive=True
        )

        if font_files:
            return font_files[0]

        raise Exception("Hindi Devanagari font not found")

    font_path = (
        "/usr/share/fonts/truetype/dejavu/"
        "DejaVuSans.ttf"
    )

    if os.path.exists(font_path):
        return font_path

    raise Exception("Font not found")


def get_text_options(language):

    if language == "hi":
        return {
            "direction": "ltr",
            "language": "hi"
        }

    return {}


# --------------------------------
# TEXT WRAPPING
# --------------------------------

def wrap_text(text, font, draw, max_width, options):

    words = text.split()
    lines = []
    current = ""

    for word in words:

        test = current + " " + word if current else word

        width = draw.textlength(
            test,
            font=font,
            **options
        )

        if width <= max_width:

            current = test

        else:

            if current:
                lines.append(current)

            current = word

    if current:
        lines.append(current)

    return lines


# --------------------------------
# FIT TEXT INSIDE BOX
# --------------------------------

def fit_text(draw, text, box, font_path, options):

    x1, y1, x2, y2 = box

    max_width = max(1, x2 - x1 - 12)
    max_height = max(1, y2 - y1 - 12)

    for size in range(34, 5, -1):

        font = ImageFont.truetype(
            font_path,
            size,
            layout_engine=ImageFont.Layout.RAQM
        )

        lines = wrap_text(
            text,
            font,
            draw,
            max_width,
            options
        )

        heights = []

        for line in lines:

            bbox = draw.textbbox(
                (0, 0),
                line,
                font=font,
                **options
            )

            heights.append(
                bbox[3] - bbox[1]
            )

        total_height = (
            sum(heights)
            + max(0, len(lines) - 1) * 4
        )

        if total_height <= max_height:

            return font, lines, heights

    font = ImageFont.truetype(
        font_path,
        6,
        layout_engine=ImageFont.Layout.RAQM
    )

    lines = wrap_text(
        text,
        font,
        draw,
        max_width,
        options
    )

    heights = []

    for line in lines:

        bbox = draw.textbbox(
            (0, 0),
            line,
            font=font,
            **options
        )

        heights.append(
            bbox[3] - bbox[1]
        )

    return font, lines, heights


# --------------------------------
# MAIN APPLICATION
# --------------------------------

if uploaded_file and st.button("🌍 Translate My Comic"):

    doc = None
    output = None

    try:

        if not features.check("raqm"):
            st.error("RAQM support is missing.")
            st.stop()

        font_path = get_font_path(language_code)

        text_options = get_text_options(language_code)

        doc = fitz.open(
            stream=uploaded_file.getvalue(),
            filetype="pdf"
        )

        output = fitz.open()

        total_pages = len(doc)

        if total_pages == 0:
            st.error("PDF is empty.")
            st.stop()

        progress = st.progress(0)
        status = st.empty()

        for page_no, page in enumerate(doc):

            status.info(
                f"Processing page {page_no + 1} of {total_pages}"
            )

            # Convert PDF page into image
            pix = page.get_pixmap(
                matrix=fitz.Matrix(2, 2)
            )

            image = Image.open(
                io.BytesIO(pix.tobytes("png"))
            ).convert("RGB")

            # English OCR
            data = pytesseract.image_to_data(
                image,
                lang="eng",
                output_type=pytesseract.Output.DICT
            )

            paragraphs = {}

            for i, word in enumerate(data["text"]):

                word = word.strip()

                if not word:
                    continue

                key = (
                    data["block_num"][i],
                    data["par_num"][i]
                )

                line_no = data["line_num"][i]

                if key not in paragraphs:

                    paragraphs[key] = {
                        "lines": {},
                        "boxes": []
                    }

                if line_no not in paragraphs[key]["lines"]:

                    paragraphs[key]["lines"][line_no] = []

                paragraphs[key]["lines"][line_no].append(word)

                x = data["left"][i]
                y = data["top"][i]
                w = data["width"][i]
                h = data["height"][i]

                paragraphs[key]["boxes"].append(
                    (x, y, x + w, y + h)
                )

            # Collect paragraphs
            entries = []

            for paragraph in paragraphs.values():

                original = " ".join(
                    " ".join(paragraph["lines"][n])
                    for n in sorted(paragraph["lines"])
                )

                if len(original.strip()) < 2:
                    continue

                boxes = paragraph["boxes"]

                x1 = min(b[0] for b in boxes)
                y1 = min(b[1] for b in boxes)
                x2 = max(b[2] for b in boxes)
                y2 = max(b[3] for b in boxes)

                entries.append(
                    (original, x1, y1, x2, y2)
                )

            # Sequential translation
            results = translate_all_texts(
                [entry[0] for entry in entries],
                language_code,
                status
            )

            draw = ImageDraw.Draw(image)

            successful = 0
            failed = 0

            st.subheader(
                f"Page {page_no + 1} Translation"
            )

            # Show translations and draw successful results
            for index, (entry, result) in enumerate(
                zip(entries, results)
            ):

                original, x1, y1, x2, y2 = entry

                translated, error = result

                with st.expander(
                    f"Text {index + 1}"
                ):

                    st.write("Original English:")
                    st.write(original)

                    if error:

                        failed += 1

                        st.error(
                            "Translation failed: " + error
                        )

                        # Keep original image unchanged
                        continue

                    st.write("Translated text:")
                    st.write(translated)

                if not translated:
                    failed += 1
                    continue

                successful += 1

                # Expand text area slightly
                margin = 5

                box = (
                    max(0, x1 - margin),
                    max(0, y1 - margin),
                    min(image.width, x2 + margin),
                    min(image.height, y2 + margin)
                )

                draw.rectangle(
                    box,
                    fill="white"
                )

                font, lines, heights = fit_text(
                    draw,
                    translated,
                    box,
                    font_path,
                    text_options
                )

                total_height = (
                    sum(heights)
                    + max(0, len(lines) - 1) * 4
                )

                current_y = box[1] + max(
                    2,
                    (box[3] - box[1] - total_height) // 2
                )

                for line, line_height in zip(lines, heights):

                    bbox = draw.textbbox(
                        (0, 0),
                        line,
                        font=font,
                        **text_options
                    )

                    text_width = draw.textlength(
                        line,
                        font=font,
                        **text_options
                    )

                    text_x = box[0] + max(
                        2,
                        (box[2] - box[0] - text_width) // 2
                    )

                    draw.text(
                        (
                            text_x,
                            current_y - bbox[1]
                        ),
                        line,
                        fill="black",
                        font=font,
                        **text_options
                    )

                    current_y += line_height + 4

            # Summary
            st.write(
                f"Successful translations: {successful}"
            )

            st.write(
                f"Failed translations: {failed}"
            )

            # Final image preview
            st.subheader(
                f"Final Image Preview - Page {page_no + 1}"
            )

            st.image(
                image,
                use_container_width=True
            )

            # Add page to output PDF
            image_bytes = io.BytesIO()

            image.save(
                image_bytes,
                format="PNG"
            )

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

        pdf_bytes = output.tobytes()

        status.success(
            "Comic processing completed!"
        )

        st.download_button(
            label="📥 Download Translated Comic",
            data=pdf_bytes,
            file_name="ComicVerse_Hindi.pdf",
            mime="application/pdf"
        )

    except Exception as e:

        st.error(
            f"Application Error: {str(e)}"
        )

    finally:

        if output is not None:
            output.close()

        if doc is not None:
            doc.close()
