
import streamlit as st
import fitz
import pytesseract
from PIL import Image, ImageDraw, ImageFont, features
from deep_translator import GoogleTranslator
from concurrent.futures import ThreadPoolExecutor
import io
import glob
import os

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

# Pillow language codes
pil_language = {
    "zh-CN": "zh"
}.get(language_code, language_code)


def translate_text(item):
    text, language = item

    try:
        translator = GoogleTranslator(
            source="auto",
            target=language
        )

        return translator.translate(text) or text

    except Exception:
        return text


def get_text_options():
    return {
        "direction": "ltr",
        "language": pil_language
    }


def wrap_text(text, font, draw, max_width):

    words = text.split()
    lines = []
    current = ""

    options = get_text_options()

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


def fit_text(draw, text, box, font_path):

    x1, y1, x2, y2 = box

    max_width = max(1, x2 - x1 - 8)
    max_height = max(1, y2 - y1 - 8)

    options = get_text_options()

    for size in range(32, 5, -1):

        font = ImageFont.truetype(
            font_path,
            size,
            layout_engine=ImageFont.Layout.RAQM
        )

        lines = wrap_text(
            text,
            font,
            draw,
            max_width
        )

        heights = []

        for line in lines:

            bbox = draw.textbbox(
                (0, 0),
                line,
                font=font,
                **options
            )

            heights.append(bbox[3] - bbox[1])

        total_height = (
            sum(heights)
            + max(0, len(lines) - 1) * 3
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
        max_width
    )

    heights = []

    for line in lines:

        bbox = draw.textbbox(
            (0, 0),
            line,
            font=font,
            **options
        )

        heights.append(bbox[3] - bbox[1])

    return font, lines, heights


if uploaded_file and st.button("🌍 Translate My Comic"):

    doc = None
    output = None

    try:

        if not features.check("raqm"):
            st.error("RAQM support is missing.")
            st.stop()

        # Hindi font
        if language_code == "hi":

            font_path = (
                "/usr/share/fonts/truetype/noto/"
                "NotoSerifDevanagari-Bold.ttf"
            )

            if not os.path.exists(font_path):

                font_files = glob.glob(
                    "/usr/share/fonts/**/*Devanagari*.ttf",
                    recursive=True
                )

                if not font_files:
                    st.error("Hindi font not found!")
                    st.stop()

                font_path = font_files[0]

        else:
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

            if not os.path.exists(font_path):
                st.error("Required font not found!")
                st.stop()

        doc = fitz.open(
            stream=uploaded_file.getvalue(),
            filetype="pdf"
        )

        output = fitz.open()

        progress = st.progress(0)
        status = st.empty()

        total_pages = len(doc)

        if total_pages == 0:
            st.error("PDF is empty.")
            st.stop()

        for page_no, page in enumerate(doc):

            status.text(
                f"Translating page {page_no + 1} of {total_pages}..."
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

            # Translate paragraphs
            with ThreadPoolExecutor(max_workers=3) as executor:

                results = list(
                    executor.map(
                        translate_text,
                        [
                            (entry[0], language_code)
                            for entry in entries
                        ]
                    )
                )

            # Show actual translated text
            st.subheader(
                f"Text Translation - Page {page_no + 1}"
            )

            for index, (entry, translated) in enumerate(
                zip(entries, results)
            ):

                with st.expander(
                    f"Text {index + 1}"
                ):
                    st.write("Original:")
                    st.write(entry[0])

                    st.write("Translated:")
                    st.write(translated)

            draw = ImageDraw.Draw(image)
            options = get_text_options()

            # Draw translated text
            for entry, translated in zip(entries, results):

                original, x1, y1, x2, y2 = entry

                translated = translated or original

                draw.rectangle(
                    (x1 - 3, y1 - 3, x2 + 3, y2 + 3),
                    fill="white"
                )

                font, lines, heights = fit_text(
                    draw,
                    translated,
                    (x1, y1, x2, y2),
                    font_path
                )

                total_height = (
                    sum(heights)
                    + max(0, len(lines) - 1) * 3
                )

                current_y = y1 + max(
                    2,
                    (y2 - y1 - total_height) // 2
                )

                for line, line_height in zip(lines, heights):

                    text_width = draw.textlength(
                        line,
                        font=font,
                        **options
                    )

                    text_x = x1 + max(
                        2,
                        (x2 - x1 - text_width) // 2
                    )

                    bbox = draw.textbbox(
                        (0, 0),
                        line,
                        font=font,
                        **options
                    )

                    draw.text(
                        (text_x, current_y - bbox[1]),
                        line,
                        fill="black",
                        font=font,
                        **options
                    )

                    current_y += line_height + 3

            # Final image preview
            st.subheader(
                f"Translation Preview - Page {page_no + 1}"
            )

            st.image(
                image,
                use_container_width=True
            )

            # Create PDF page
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

        status.success("Translation completed!")

        st.download_button(
            label="📥 Download Translated Comic",
            data=pdf_bytes,
            file_name="ComicVerse_Hindi.pdf",
            mime="application/pdf"
        )

    except Exception as e:

        st.error(f"Error: {str(e)}")

    finally:

        if output is not None:
            output.close()

        if doc is not None:
            doc.close()
