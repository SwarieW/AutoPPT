import streamlit as st
import cv2
import numpy as np
from PIL import Image
import io
from streamlit_paste_button import paste_image_button
from paddleocr import PaddleOCR
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

st.set_page_config(page_title="Auto PPTX (Visual Match)", layout="wide")
st.title("🎯 Image to PPTX (Layout Preserver)")
st.markdown("Fokus pada hasil akhir yang rapi. Teks diletakkan persis pada posisinya tanpa merusak garis tabel asli.")

# --- INISIALISASI SESSION STATE ---
if 'reset_key' not in st.session_state:
    st.session_state.reset_key = 0

# --- INISIALISASI MODEL AI ---
@st.cache_resource
def load_model():
    return PaddleOCR(use_angle_cls=True, lang='en', show_log=False)

ocr = load_model()

# --- FUNGSI MENCARI WARNA BACKGROUND (TIP-EX) ---
def get_background_color(image_cv, box):
    # Mengambil warna paling dominan di area teks untuk dijadikan warna kotak penutup
    x_min, y_min = int(min(p[0] for p in box)), int(min(p[1] for p in box))
    x_max, y_max = int(max(p[0] for p in box)), int(max(p[1] for p in box))
    
    # Beri sedikit padding agar tidak memotong
    x_min, y_min = max(0, x_min-2), max(0, y_min-2)
    
    cropped = image_cv[y_min:y_max, x_min:x_max]
    if cropped.size == 0:
        return (255, 255, 255) # Default putih
        
    # Cari warna yang paling sering muncul (Mode) yang biasanya adalah background
    pixels = cropped.reshape(-1, 3)
    colors, counts = np.unique(pixels, axis=0, return_counts=True)
    dominant = colors[counts.argmax()]
    
    return int(dominant[2]), int(dominant[1]), int(dominant[0]) # RGB

# --- UI INPUT ---
tab_upload, tab_paste = st.tabs(["📂 Upload File", "📋 Paste dari Clipboard"])

image_pil = None
file_name = ""

with tab_upload:
    uploaded_file = st.file_uploader("Upload Gambar", type=['png', 'jpg', 'jpeg'], key=f"up_{st.session_state.reset_key}")
    if uploaded_file is not None:
        image_pil = Image.open(uploaded_file).convert('RGB')
        file_name = uploaded_file.name

with tab_paste:
    st.write("Silakan copy gambar (Ctrl+C / PrintScreen), lalu klik tombol di bawah:")
    paste_result = paste_image_button(
        label="📋 Paste Gambar Di Sini",
        background_color="#FF4B4B", hover_background_color="#FF6B6B",
        errors="ignore", key=f"pst_{st.session_state.reset_key}"
    )
    if paste_result.image_data is not None:
        image_pil = paste_result.image_data.convert('RGB')
        file_name = "Pasted_Image"

# --- PROSES UTAMA ---
if image_pil is not None:
    st.markdown("---")
    col_title, col_btn = st.columns([4, 1])
    with col_title: st.subheader(f"📄 Memproses: {file_name}")
    with col_btn:
        if st.button("❌ Batal / Hapus", use_container_width=True, type="primary"):
            st.session_state.reset_key += 1
            st.rerun()
            
    image_cv = np.array(image_pil)
    image_cv_bgr = cv2.cvtColor(image_cv, cv2.COLOR_RGB2BGR)
    img_height, img_width, _ = image_cv.shape
    
    col1, col2 = st.columns([1, 1.5])
    with col1:
        st.image(image_pil, caption="Gambar Asli", use_container_width=True)
        
    with col2:
        st.write("🔍 **Mengekstrak teks & kordinat...**")
        
        session_key = f"data_{file_name}_{img_height}"
        
        if session_key not in st.session_state:
            result = ocr.ocr(image_cv_bgr, cls=True)
            extracted_data = []
            
            if result and result[0]:
                for i, line in enumerate(result[0]):
                    box = line[0]
                    text = line[1][0]
                    
                    x_min = min(p[0] for p in box)
                    y_min = min(p[1] for p in box)
                    x_max = max(p[0] for p in box)
                    y_max = max(p[1] for p in box)
                    
                    bg_r, bg_g, bg_b = get_background_color(image_cv_bgr, box)
                    
                    extracted_data.append({
                        "ID": i + 1,
                        "Teks (Edit Disini)": text,
                        "X_inch": (x_min - 2) / 96,
                        "Y_inch": (y_min - 2) / 96,
                        "W_inch": (x_max - x_min + 4) / 96,
                        "H_inch": (y_max - y_min + 4) / 96,
                        "R": bg_r, "G": bg_g, "B": bg_b
                    })
            st.session_state[session_key] = extracted_data
            
        if st.session_state[session_key]:
            edited_data = st.data_editor(
                st.session_state[session_key], 
                num_rows="dynamic",
                column_config={"X_inch": None, "Y_inch": None, "W_inch": None, "H_inch": None, "R": None, "G": None, "B": None}
            )
            
            st.markdown("### ⚙️ Pengaturan Export")
            export_mode = st.radio(
                "Pilih Gaya Export PPT:",
                ["🎨 Mode Tip-Ex (Teks menutupi gambar asli - Layout sangat rapi)", 
                 "📄 Mode Kanvas Bersih (Hanya teks di atas background putih - Bebas digeser)"]
            )
            
            if st.button("📥 Generate PPTX", type="primary"):
                prs = Presentation()
                prs.slide_width = Inches(img_width / 96)
                prs.slide_height = Inches(img_height / 96)
                slide = prs.slides.add_slide(prs.slide_layouts[6])
                
                # Jika mode Tip-Ex, pasang gambar asli sbg background
                if "Tip-Ex" in export_mode:
                    img_buffer = io.BytesIO()
                    image_pil.save(img_buffer, format="PNG")
                    slide.shapes.add_picture(img_buffer, 0, 0, prs.slide_width, prs.slide_height)
                
                # Masukkan Textbox
                for item in edited_data:
                    txBox = slide.shapes.add_textbox(
                        Inches(item["X_inch"]), Inches(item["Y_inch"]), 
                        Inches(item["W_inch"]), Inches(item["H_inch"])
                    )
                    
                    # Beri warna background pada textbox jika mode Tip-Ex agar menutupi teks asli
                    if "Tip-Ex" in export_mode:
                        fill = txBox.fill
                        fill.solid()
                        fill.fore_color.rgb = RGBColor(item["R"], item["G"], item["B"])
                    
                    tf = txBox.text_frame
                    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                    tf.word_wrap = False
                    
                    p = tf.paragraphs[0]
                    p.text = item["Teks (Edit Disini)"]
                    try: p.font.name = 'Arial' 
                    except: pass
                    # Kalkulasi ukuran font aman (65% dari tinggi box)
                    p.font.size = Pt(item["H_inch"] * 72 * 0.65) 
                    p.font.color.rgb = RGBColor(0, 0, 0)
                
                ppt_io = io.BytesIO()
                prs.save(ppt_io)
                ppt_io.seek(0)
                
                st.download_button(
                    label="✅ Download File PPTX",
                    data=ppt_io,
                    file_name=f"Teks_{file_name}.pptx",
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation"
                )