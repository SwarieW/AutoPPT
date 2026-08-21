import streamlit as st
import cv2
import numpy as np
from PIL import Image
import io
import hashlib
from streamlit_paste_button import paste_image_button
from streamlit_cropper import st_cropper
from paddleocr import PaddleOCR
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

st.set_page_config(page_title="Auto PPTX (Perfect UX)", layout="wide")
st.title("🎯 Image to PPTX (Ultimate UX V7)")
st.markdown("UI Bersih, Native Pop-up Zoom, dan Satu Tombol Ekstrak.")

# --- INISIALISASI SESSION STATE ---
if 'reset_key' not in st.session_state: st.session_state.reset_key = 0

# --- INISIALISASI MODEL AI ---
@st.cache_resource
def load_model():
    return PaddleOCR(use_angle_cls=True, lang='en', show_log=False)

ocr = load_model()

def get_colors(image_cv, box):
    x_min, y_min = int(min(p[0] for p in box)), int(min(p[1] for p in box))
    x_max, y_max = int(max(p[0] for p in box)), int(max(p[1] for p in box))
    h, w = image_cv.shape[:2]
    x_min, y_min = max(0, x_min-2), max(0, y_min-2)
    x_max, y_max = min(w, x_max+2), min(h, y_max+2)
    
    cropped = image_cv[y_min:y_max, x_min:x_max]
    if cropped.size == 0: return (255, 255, 255), (0, 0, 0)
        
    pixels = cropped.reshape((-1, 3)).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    _, labels, centers = cv2.kmeans(pixels, 2, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
    
    counts = np.bincount(labels.flatten())
    bg_idx = np.argmax(counts)
    fg_idx = 1 - bg_idx
    
    bg_color, fg_color = centers[bg_idx].astype(int), centers[fg_idx].astype(int)
    return (int(bg_color[2]), int(bg_color[1]), int(bg_color[0])), (int(fg_color[2]), int(fg_color[1]), int(fg_color[0]))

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
    st.write("Silakan copy gambar (Ctrl+C), lalu klik tombol di bawah:")
    paste_result = paste_image_button(
        label="📋 Paste Gambar Di Sini",
        background_color="#FF4B4B", hover_background_color="#FF6B6B", errors="ignore", key=f"pst_{st.session_state.reset_key}"
    )
    if paste_result.image_data is not None:
        image_pil = paste_result.image_data.convert('RGB')
        file_name = "Pasted_Image"

# --- PROSES UTAMA ---
if image_pil is not None:
    st.markdown("---")
    
    image_bytes = image_pil.tobytes()
    img_hash = hashlib.md5(image_bytes).hexdigest()
    text_session_key = f"text_{img_hash}"
    img_session_key = f"graphics_{img_hash}"
    
    if img_session_key not in st.session_state:
        st.session_state[img_session_key] = []
    
    col_title, col_btn = st.columns([4, 1])
    with col_title: st.subheader(f"📄 Memproses: {file_name}")
    with col_btn:
        if st.button("❌ Batal / Hapus File", use_container_width=True, type="primary"):
            st.session_state.reset_key += 1
            st.rerun()
            
    image_cv = np.array(image_pil)
    image_cv_bgr = cv2.cvtColor(image_cv, cv2.COLOR_RGB2BGR)
    img_height, img_width, _ = image_cv.shape
    
    # ==========================================
    # LAYAR PENUH 1: ALAT POTONG GAMBAR (BESAR)
    # ==========================================
    st.markdown("### ✂️ 1. Ekstrak Elemen (Logo / Foto / Tabel)")
    st.info("Kotak pemotong kini lebih besar. Tentukan tipe area, lalu klik Ekstrak!")
    
    # CROPPER SUPER BESAR
    crop_box = st_cropper(image_pil, realtime_update=True, return_type='box', stroke_width=2, box_color='#FF0000')
    
    # SATU TOMBOL EKSTRAK DENGAN PILIHAN
    crop_mode = st.radio("Pilih Tipe Objek Area Ini:", 
        ["📊 Tabel / Background (Teks bawaan di dalamnya akan DIHAPUS AI)", 
         "🖼️ Logo / Foto Asli (Teks bawaan TIDAK dihapus)"], 
        horizontal=True)
        
    col_extract, col_reset = st.columns([4, 1])
    with col_extract:
        if st.button("➕ Ekstrak Area Ini", use_container_width=True):
            left, top, width, height = crop_box['left'], crop_box['top'], crop_box['width'], crop_box['height']
            preview_img = image_pil.crop((left, top, left + width, top + height))
            
            # Tentukan tipe berdasarkan pilihan radio
            tipe_obj = 'logo' if 'Logo' in crop_mode else 'table'
            
            st.session_state[img_session_key].append({'type': tipe_obj, 'box': crop_box, 'preview': preview_img})
            st.rerun()
            
    with col_reset:
        if st.button("🗑️ Reset Objek", use_container_width=True):
            st.session_state[img_session_key] = []
            st.rerun()

    # --- GALERI PREVIEW & NATIVE FLOATING POP-UP ---
    if st.session_state[img_session_key]:
        st.markdown("#### 🖼️ Hasil Ekstrak (💡 Arahkan kursor ke gambar & klik ikon ⛶ untuk Full Screen Zoom)")
        
        preview_cols = st.columns(5)
        for idx, item in enumerate(st.session_state[img_session_key]):
            with preview_cols[idx % 5]:
                # st.image native dari Streamlit sudah mendukung klik untuk floating popup!
                st.image(item['preview'], caption=f"[{item['type'].upper()}]", use_container_width=True)
            
    st.markdown("---")

    # ==========================================
    # LAYAR PENUH 2: EDITOR TEKS & EXPORT
    # ==========================================
    st.markdown("### 📝 2. Ekstrak Teks & Export PPT")
    
    if text_session_key not in st.session_state:
        with st.spinner("Menganalisis teks & memisahkan warna... (Mohon tunggu)"):
            result = ocr.ocr(image_cv_bgr, cls=True)
            extracted_data = []
            if result and result[0]:
                for i, line in enumerate(result[0]):
                    box = line[0]
                    text = line[1][0]
                    x_min, y_min = min(p[0] for p in box), min(p[1] for p in box)
                    x_max, y_max = max(p[0] for p in box), max(p[1] for p in box)
                    bg_rgb, fg_rgb = get_colors(image_cv_bgr, box)
                    
                    extracted_data.append({
                        "ID": i + 1, "Teks (Edit Disini)": text,
                        "X_inch": x_min / 96, "Y_inch": y_min / 96,
                        "W_inch": (x_max - x_min) / 96, "H_inch": (y_max - y_min) / 96,
                        "BG_R": bg_rgb[0], "BG_G": bg_rgb[1], "BG_B": bg_rgb[2],
                        "FG_R": fg_rgb[0], "FG_G": fg_rgb[1], "FG_B": fg_rgb[2]
                    })
            st.session_state[text_session_key] = extracted_data
        
    if st.session_state[text_session_key]:
        hidden_cols = {"X_inch": None, "Y_inch": None, "W_inch": None, "H_inch": None, 
                       "BG_R": None, "BG_G": None, "BG_B": None, "FG_R": None, "FG_G": None, "FG_B": None}
        
        edited_data = st.data_editor(st.session_state[text_session_key], num_rows="dynamic", column_config=hidden_cols, use_container_width=True)
        
        if st.button("📥 Generate PPTX Relocatable", type="primary", use_container_width=True):
            prs = Presentation()
            prs.slide_width = Inches(img_width / 96)
            prs.slide_height = Inches(img_height / 96)
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            
            bg_cv = image_cv_bgr.copy()
            original_cv = image_cv_bgr.copy()
            
            # 1. Tipex seluruh teks di background
            for item in edited_data:
                x1, y1 = max(0, int(item["X_inch"] * 96) - 2), max(0, int(item["Y_inch"] * 96) - 2)
                x2, y2 = int((item["X_inch"] + item["W_inch"]) * 96) + 2, int((item["Y_inch"] + item["H_inch"]) * 96) + 2
                cv2.rectangle(bg_cv, (x1, y1), (x2, y2), (item["BG_B"], item["BG_G"], item["BG_R"]), -1)
            
            # 2. Proses Potongan Gambar 
            clean_crops = []
            for item in st.session_state[img_session_key]:
                g_box = item['box']
                left, top, width, height = int(g_box['left']), int(g_box['top']), int(g_box['width']), int(g_box['height'])
                
                # Jika Logo -> Ambil aslinya. Jika Tabel -> Ambil yang sudah ditipex.
                if item['type'] == 'logo':
                    c_arr = original_cv[top:top+height, left:left+width]
                else:
                    c_arr = bg_cv[top:top+height, left:left+width]
                    
                c_img = Image.fromarray(cv2.cvtColor(c_arr, cv2.COLOR_BGR2RGB))
                clean_crops.append({'img': c_img, 'l': left, 't': top, 'w': width, 'h': height})
                
                # Lubangi background utama dengan warna PUTIH
                cv2.rectangle(bg_cv, (left, top), (left+width, top+height), (255, 255, 255), -1)
            
            # 3. Pasang Background Utama ke PPT
            bg_pil = Image.fromarray(cv2.cvtColor(bg_cv, cv2.COLOR_BGR2RGB))
            img_buffer = io.BytesIO()
            bg_pil.save(img_buffer, format="PNG")
            slide.shapes.add_picture(img_buffer, 0, 0, prs.slide_width, prs.slide_height)
            
            # 4. Pasang Objek (Logo & Tabel) di Atas Background
            for crop in clean_crops:
                img_buf = io.BytesIO()
                crop['img'].save(img_buf, format="PNG")
                img_buf.seek(0)
                slide.shapes.add_picture(img_buf, Inches(crop['l']/96), Inches(crop['t']/96), Inches(crop['w']/96), Inches(crop['h']/96))
            
            # 5. Pasang Teks Editable (Layer Tertinggi)
            for item in edited_data:
                txBox = slide.shapes.add_textbox(Inches(item["X_inch"]), Inches(item["Y_inch"]), Inches(item["W_inch"]), Inches(item["H_inch"]))
                tf = txBox.text_frame
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.word_wrap = False
                
                p = tf.paragraphs[0]
                p.text = item["Teks (Edit Disini)"]
                p.font.name = 'Poppins'
                p.font.size = Pt(item["H_inch"] * 72 * 0.70) 
                p.font.color.rgb = RGBColor(item["FG_R"], item["FG_G"], item["FG_B"])
            
            ppt_io = io.BytesIO()
            prs.save(ppt_io)
            ppt_io.seek(0)
            
            # Tombol Download sekarang dibuat Full Width
            st.download_button(label="✅ Download File PPTX", data=ppt_io, file_name=f"Mitratel_Relocatable.pptx", mime="application/vnd.openxmlformats-officedocument.presentationml.presentation", use_container_width=True)