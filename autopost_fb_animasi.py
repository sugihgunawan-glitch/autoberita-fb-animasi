import feedparser
from google import genai
from PIL import Image, ImageDraw, ImageFont
import textwrap
import random
import requests
import os
import glob
import json
import time
import re
import base64
import subprocess
import urllib.parse
from io import BytesIO
from datetime import datetime, timezone, timedelta

# --- KONFIGURASI SECRETS DARI GITHUB ---
GEMINI_KEY = os.environ.get("GEMINI_KEY", "").strip()
CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID", "").strip()
CF_API_TOKEN = os.environ.get("CF_API_TOKEN", "").strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip()

# Kredensial Meta (Facebook Page, Instagram, Threads)
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
META_TOKEN = os.environ.get("META_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
THREADS_USER_ID = os.environ.get("THREADS_USER_ID", "").strip()
THREADS_TOKEN = os.environ.get("THREADS_TOKEN", "").strip()
IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY", "").strip()

GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "sugihgunawan-glitch/autoberita-fb-animasi").strip()

HISTORY_FILE = "riwayat_post.json"
WIB = timezone(timedelta(hours=7))

# Filter kata terlarang (Aman UU ITE & Kebijakan Monetisasi Meta)
BLACKLIST_KATA = [
    "penipu", "koruptor", "maling", "bangsat", "anjing", "babi", "kafir",
    "pki", "komunis", "teroris", "bodoh", "tolol", "goblok", "pelacur",
    "cabul", "perkosa", "bunuh diri", "tewas mengenaskan", "darah berceceran",
    "judi", "slot", "gacor", "bokep", "porno", "cebong", "kadrun", "makar",
    "tapol", "terpidana mati", "eksekusi mati", "pembunuhan berencana"
]

STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "pada", "dengan",
    "viral", "heboh", "warganet", "netizen", "sosmed", "media", "sosial", "video",
    "detik", "kompas", "tribun", "cnn", "idn", "times", "okezone", "sindonews",
    "liputan6", "suara", "merdeka", "antara", "terbaru", "hari", "bikin", "soal",
    "kata", "ungkap", "sebut", "artis", "seleb", "politik", "gosip", "berita"
}

# Soft-selling iklan berselang-seling untuk komentar pertama FB & IG
IKLAN_ROTASI = [
    (
        "🎁 Lagi cari souvenir custom unik untuk acara spesial?\n"
        "Toko Kadospesial siap bantu pembuatan souvenir ulang tahun, aqiqah, kantor, komunitas, hingga acara resmi.\n"
        "📲 Info & Pemesanan WA: 0878 7844 6644"
    ),
    (
        "💻 Ingin usaha atau organisasi Anda punya aplikasi sendiri?\n"
        "SG Digital Solutions melayani pembuatan aplikasi Android, iOS, & Windows custom sesuai kebutuhan.\n"
        "📲 Konsultasi WA: 0813 1773 249"
    ),
    (
        "✨ Info Layanan Rekomendasi:\n"
        "🎁 Souvenir Custom Acara & Kantor (Toko Kadospesial) — WA: 0878 7844 6644\n"
        "📱 Jasa Pembuatan Aplikasi Android/iOS/Windows (SG Digital Solutions) — WA: 0813 1773 249"
    )
]

# Promo singkat khusus balasan utas (reply) Threads
IKLAN_THREADS_REPLY = [
    "🎁 Lagi cari souvenir custom untuk ultah, aqiqah, atau kantor? Cek Toko Kadospesial — Info & Order WA: 0878 7844 6644",
    "💻 Butuh aplikasi Android, iOS, atau Windows custom untuk usaha Anda? Konsultasi gratis di SG Digital Solutions — WA: 0813 1773 249",
    "✨ Rekomendasi Layanan:\n🎁 Souvenir Custom (Toko Kadospesial) — WA: 0878 7844 6644\n📱 Jasa Aplikasi Android/Windows (SG Digital Solutions) — WA: 0813 1773 249"
]

SUMBER_BERITA_HARIAN = [
    {
        "kategori": "POLITIK & KEBIJAKAN",
        "rss": "https://news.google.com/rss/search?q=politik+nasional+pemerintah&hl=id&gl=ID&ceid=ID:id",
        "fallback_rss": "https://news.google.com/rss/headlines/section/topic/NATION.id_id/Indonesia?hl=id&gl=ID&ceid=ID:id",
        "warna_aksen": (220, 38, 38)
    },
    {
        "kategori": "GOSIP & SELEB VIRAL",
        "rss": "https://news.google.com/rss/search?q=artis+selebriti+viral&hl=id&gl=ID&ceid=ID:id",
        "fallback_rss": "https://news.google.com/rss/headlines/section/topic/ENTERTAINMENT.id_id/Hiburan?hl=id&gl=ID&ceid=ID:id",
        "warna_aksen": (219, 39, 119)
    },
    {
        "kategori": "HEBOH WARGANET",
        "rss": "https://news.google.com/rss/search?q=viral+media+sosial+netizen&hl=id&gl=ID&ceid=ID:id",
        "fallback_rss": "https://news.google.com/rss?hl=id&gl=ID&ceid=ID:id",
        "warna_aksen": (234, 88, 12)
    },
    {
        "kategori": "SOROTAN PUBLIK",
        "rss": "https://news.google.com/rss/search?q=sorotan+publik+trending&hl=id&gl=ID&ceid=ID:id",
        "fallback_rss": "https://news.google.com/rss?hl=id&gl=ID&ceid=ID:id",
        "warna_aksen": (37, 99, 235)
    },
    {
        "kategori": "TRENDING HIBURAN & TOKOH",
        "rss": "https://news.google.com/rss/search?q=hiburan+tokoh+publik&hl=id&gl=ID&ceid=ID:id",
        "fallback_rss": "https://news.google.com/rss/headlines/section/topic/ENTERTAINMENT.id_id/Hiburan?hl=id&gl=ID&ceid=ID:id",
        "warna_aksen": (13, 148, 136)
    }
]

GAYA_BAHASA_HARI = [
    "Gaya bercerita santai seperti obrolan hangat di warung kopi, ringan namun tetap sopan.",
    "Gaya jurnalisme populer yang lugas, runtut, dan membuat pembaca penasaran dengan fakta di baliknya.",
    "Gaya bertutur analitis ringan yang mengajak pembaca melihat dua sisi sudut pandang secara bijak.",
    "Gaya storytelling dramatis namun elegan, fokus pada kronologi peristiwa dan reaksi publik."
]

GAYA_ANIMASI_HARI = [
    "vibrant 3D stylized animation, Pixar and modern anime inspired, expressive dramatic lighting, vivid colors",
    "semi-realistic digital comic book art, bold clean lines, dynamic cinematic angle, rich glowing highlights",
    "modern editorial 2D vector animation style, dramatic chiaroscuro lighting, rich expressive atmosphere",
    "stylized 3D clay and cel-shaded animation render, eye-catching composition, vibrant contrast"
]


def waktu_wib_sekarang():
    return datetime.now(WIB)


def ekstrak_kata_kunci(teks):
    if not isinstance(teks, str):
        return set()
    teks_bersih = teks.split(" - ")[0].lower()
    kata_list = re.findall(r'\b[a-z0-9]{3,}\b', teks_bersih)
    return {k for k in kata_list if k not in STOPWORDS}


def muat_riwayat():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            pass
    return []


def simpan_riwayat(judul_asli, judul_ai, kategori, tanggal_str, gaya_index):
    riwayat = muat_riwayat()
    riwayat.append({
        "judul_asli": str(judul_asli),
        "judul_ai": str(judul_ai),
        "kategori": str(kategori),
        "tanggal": str(tanggal_str),
        "gaya_index": int(gaya_index)
    })
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(riwayat[-150:], f, indent=4, ensure_ascii=False)


def cek_status_topik(judul_kandidat, riwayat, hari_ini_str):
    kata_baru = ekstrak_kata_kunci(judul_kandidat)
    if not kata_baru:
        return "BARU", 0

    status_ditemukan = "BARU"
    gaya_sebelumnya = -1

    for item in riwayat:
        if not isinstance(item, dict):
            continue
        judul_lama = item.get("judul_asli", "")
        judul_ai_lama = item.get("judul_ai", "")
        tgl_lama = item.get("tanggal", "")

        sama = False
        if judul_kandidat.strip().lower() == judul_lama.strip().lower():
            sama = True
        else:
            for pembanding in [judul_lama, judul_ai_lama]:
                kata_lama = ekstrak_kata_kunci(pembanding)
                if kata_lama:
                    irisan = kata_baru.intersection(kata_lama)
                    if len(irisan) / min(len(kata_baru), len(kata_lama)) >= 0.45:
                        sama = True
                        break

        if sama:
            if tgl_lama == hari_ini_str:
                return "SKIP_HARI_INI", -1
            else:
                status_ditemukan = "ULANG_BEDA_HARI"
                gaya_sebelumnya = item.get("gaya_index", 0)

    return status_ditemukan, gaya_sebelumnya


def ambil_berita(url_rss, fallback_rss=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    daftar_url = [url_rss]
    if fallback_rss:
        daftar_url.append(fallback_rss)
    daftar_url.append("https://news.google.com/rss?hl=id&gl=ID&ceid=ID:id")

    for u in daftar_url:
        try:
            res = requests.get(u, headers=headers, timeout=15)
            feed = feedparser.parse(res.content)
            if feed.entries:
                return [{"judul": str(e.title), "ringkasan": str(e.get("summary", e.title))} for e in feed.entries[:30]]
        except Exception as e:
            print(f"Gagal ambil RSS ({u[:45]}...): {e}")
    return []


def olah_konten_monetisasi(api_key, judul_asli, isi_asli, kategori, gaya_bahasa, is_sudut_pandang_baru=False):
    client = genai.Client(api_key=api_key)
    instruksi_ulang = ""
    if is_sudut_pandang_baru:
        instruksi_ulang = (
            "CATATAN KHUSUS: Topik ini masih hangat dibicarakan dari kemarin. "
            "WAJIB tulis dengan sudut pandang lanjutan / reaksi terbaru warganet dan kalimat yang 100% berbeda dari sebelumnya!"
        )

    prompt = f"""
    Anda adalah kreator konten viral media sosial yang ahli membuat konten scroll-stopping (membuat orang berhenti scrolling), aman dari pelanggaran kebijakan monetisasi Meta (Partner Monetization Policies), serta 100% aman dari jerat UU ITE.

    Kategori: {kategori}
    Judul Sumber: {judul_asli}
    Ringkasan: {isi_asli}
    Gaya Bahasa Wajib: {gaya_bahasa}
    {instruksi_ulang}

    ATURAN KETAT (WAJIB DIPATUHI):
    1. HEADLINE GAMBAR (maksimal 7 kata): Buat kalimat hook/clickbait penasaran yang kuat agar orang berhenti scroll. Dilarang mengandung fitnah, kata kasar, atau tuduhan tanpa bukti.
    2. CAPTION FB & IG (100 - 130 kata):
       - Gunakan bahasa Indonesia yang mengalir, menarik, dan memancing rasa ingin tahu.
       - WAJIB gunakan kata atribusi aman seperti "diduga", "menurut kabar yang beredar", "disebutkan", atau "dalam sorotan publik".
       - DILARANG keras menggunakan kata ajakan spam seperti "Like, Comment, Share sekarang!". Ganti dengan pertanyaan diskusi natural di akhir paragraf.
    3. CAPTION KHUSUS THREADS (MAKSIMAL 360 KARAKTER, 2-3 kalimat padat):
       - Tulis versi ringkas namun tuntas dari berita di atas (jangan menggantung), diakhiri 1 pertanyaan pancingan diskusi santai.
       - WAJIB di bawah 360 karakter agar tidak terpotong batas 500 karakter Threads!
       - Jangan sertakan hashtag di bagian ini.
    4. PROMPT GAMBAR ANIMASI (Bahasa Inggris, maksimal 35 kata):
       - Deskripsikan adegan visual animasi dramatis dan ekspresif yang mewakili inti berita.
       - JANGAN menggambar wajah tokoh nyata secara spesifik (gunakan siluet dramatis atau karakter animasi simbolis).
       - JANGAN sertakan tulisan/teks di dalam prompt gambar.
    5. HASHTAG DINAMIS (4 hingga 5 hashtag):
       - Buat 4 sampai 5 hashtag berbahasa Indonesia yang relevan dengan topik spesifik berita di atas.
       - Tulis sejajar dipisahkan spasi dalam satu baris.
    6. Pisahkan kelima hasil dengan tanda ===

    Format Output:
    HEADLINE GAMBAR
    ===
    CAPTION FB & IG
    ===
    CAPTION KHUSUS THREADS
    ===
    ENGLISH ANIMATION PROMPT
    ===
    HASHTAG DINAMIS
    """

    model_daftar = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    error_terakhir = ""

    for nama_model in model_daftar:
        for percobaan in range(1, 3):
            try:
                response = client.models.generate_content(model=nama_model, contents=prompt)
                if not response or not response.text:
                    print(f"[{nama_model} #{percobaan}] Respons kosong (kemungkinan terkena filter keamanan Gemini).")
                    break

                bagian = response.text.strip().split("===")
                if len(bagian) >= 5:
                    headline = bagian[0].strip()
                    caption_fb_ig = bagian[1].strip()
                    caption_threads = bagian[2].strip()
                    prompt_img = bagian[3].strip()
                    hashtag_list = re.findall(r'#[A-Za-z0-9_]+', bagian[4].strip())
                    hashtag_final = " ".join(hashtag_list[:5]) if hashtag_list else "#BeritaTerkini #ViralIndonesia #KabarHariIni #TrendingIndonesia"
                    return headline, caption_fb_ig, caption_threads, prompt_img, hashtag_final
                else:
                    print(f"[{nama_model} #{percobaan}] Format output tidak sesuai 5 bagian '==='.")
            except Exception as e:
                error_terakhir = str(e)
                print(f"[{nama_model} #{percobaan}] Error API Gemini: {error_terakhir}")
                if "429" in error_terakhir or "503" in error_terakhir or "RESOURCE_EXHAUSTED" in error_terakhir:
                    time.sleep(12)
                elif "API_KEY_INVALID" in error_terakhir or "400" in error_terakhir:
                    raise Exception(f"API Key Gemini tidak valid atau bermasalah: {error_terakhir}")
                elif "404" in error_terakhir:
                    break
                else:
                    time.sleep(5)

    print(f"Melewati berita ini karena gagal diolah Gemini ({error_terakhir}).")
    return None, None, None, None, None


def generate_gambar_animasi(prompt_inggris, gaya_animasi):
    prompt_final = (
        f"{prompt_inggris}, {gaya_animasi}, eye-catching viral social media thumbnail art, "
        "dramatic spotlight, high contrast, rich colors, no text, no letters, no watermark"
    )

    if CF_ACCOUNT_ID and CF_API_TOKEN:
        try:
            url_cf = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell"
            res = requests.post(
                url_cf,
                headers={"Authorization": f"Bearer {CF_API_TOKEN}"},
                json={"prompt": prompt_final},
                timeout=35
            )
            if res.status_code == 200:
                img_b64 = res.json().get("result", {}).get("image")
                if img_b64:
                    print("✅ Gambar animasi berhasil dibuat via Cloudflare Flux!")
                    return Image.open(BytesIO(base64.b64decode(img_b64))).convert("RGB")
            else:
                print(f"⚠️ Cloudflare AI gagal ({res.status_code}): {res.text[:200]}")
        except Exception as e:
            print(f"⚠️ Cloudflare AI error: {e}")

    try:
        prompt_encoded = urllib.parse.quote(prompt_final)
        seed_acak = random.randint(1, 999999)
        url_pollinations = f"https://image.pollinations.ai/prompt/{prompt_encoded}?width=1080&height=1350&seed={seed_acak}&nologo=true&model=flux"
        res = requests.get(url_pollinations, timeout=45)
        if res.status_code == 200 and len(res.content) > 5000:
            print("✅ Gambar animasi berhasil dibuat via Pollinations AI!")
            return Image.open(BytesIO(res.content)).convert("RGB")
        else:
            print(f"⚠️ Pollinations gagal ({res.status_code})")
    except Exception as e:
        print(f"⚠️ Pollinations error: {e}")

    print("⚠️ Menggunakan latar gradien cadangan.")
    return Image.new("RGB", (1080, 1350), color=(24, 34, 56))


def buat_poster_scroll_stopping(headline_teks, kategori, warna_aksen, prompt_animasi, gaya_animasi):
    for old_file in glob.glob("poster_*.jpg") + ["hasil_fb.jpg"]:
        if os.path.exists(old_file):
            try:
                os.remove(old_file)
            except Exception:
                pass

    output_file = f"poster_{int(time.time())}.jpg"
    LEBAR, TINGGI = 1080, 1350
    img = generate_gambar_animasi(prompt_animasi, gaya_animasi).resize((LEBAR, TINGGI))

    gradasi = Image.new("RGBA", (LEBAR, TINGGI), (0, 0, 0, 0))
    draw_grad = ImageDraw.Draw(gradasi)
    mulai_y = int(TINGGI * 0.42)
    for y in range(mulai_y, TINGGI):
        rasio = (y - mulai_y) / (TINGGI - mulai_y)
        alpha = int(235 * (rasio ** 1.3))
        draw_grad.line([(0, y), (LEBAR, y)], fill=(10, 14, 24, alpha))

    img = Image.alpha_composite(img.convert("RGBA"), gradasi).convert("RGB")
    draw = ImageDraw.Draw(img)

    try:
        font_badge = ImageFont.truetype("font.ttf", 28)
        font_judul = ImageFont.truetype("font.ttf", 60)
        font_wm = ImageFont.truetype("font.ttf", 26)
    except Exception:
        font_badge = ImageFont.load_default()
        font_judul = ImageFont.load_default()
        font_wm = ImageFont.load_default()

    badge_teks = f"🔥 {kategori}"
    bbox_b = draw.textbbox((0, 0), badge_teks, font=font_badge)
    w_b = bbox_b[2] - bbox_b[0]
    draw.rectangle([60, 60, 60 + w_b + 40, 118], fill=warna_aksen)
    draw.text((80, 72), badge_teks, font=font_badge, fill=(255, 255, 255))

    baris_teks = textwrap.wrap(headline_teks.upper(), width=20)
    tinggi_baris = 76
    total_tinggi = len(baris_teks) * tinggi_baris
    y_teks = TINGGI - total_tinggi - 140

    for idx, baris in enumerate(baris_teks):
        bbox = draw.textbbox((0, 0), baris, font=font_judul)
        lebar_baris = bbox[2] - bbox[0]
        x_tengah = (LEBAR - lebar_baris) // 2
        warna_teks = (255, 215, 0) if idx == len(baris_teks) - 1 and len(baris_teks) > 1 else (255, 255, 255)
        draw.text((x_tengah + 4, y_teks + 4), baris, font=font_judul, fill=(0, 0, 0))
        draw.text((x_tengah, y_teks), baris, font=font_judul, fill=warna_teks)
        y_teks += tinggi_baris

    x_garis = (LEBAR - 200) // 2
    draw.rectangle([x_garis, TINGGI - 105, x_garis + 200, TINGGI - 98], fill=warna_aksen)
    wm_teks = "OBROLAN NETIZEN • SOROTAN HARI INI"
    bbox_wm = draw.textbbox((0, 0), wm_teks, font=font_wm)
    x_wm = (LEBAR - (bbox_wm[2] - bbox_wm[0])) // 2
    draw.text((x_wm, TINGGI - 80), wm_teks, font=font_wm, fill=(220, 220, 220))

    img.save(output_file, format="JPEG", quality=92, optimize=True)
    return output_file


def upload_gambar_publik(file_path):
    try:
        subprocess.run(["git", "config", "--local", "user.email", "action@github.com"], check=True)
        subprocess.run(["git", "config", "--local", "user.name", "GitHub Action"], check=True)
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-m", "Update poster terbaru"], check=False)
        push_res = subprocess.run(["git", "push"], capture_output=True, text=True)
        if push_res.returncode == 0:
            raw_url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/{file_path}"
            time.sleep(3)
            cek = requests.head(raw_url, timeout=15)
            if cek.status_code == 200:
                print(f"✅ URL gambar publik GitHub siap: {raw_url}")
                return raw_url
    except Exception as e:
        print(f"⚠️ Gagal hosting gambar via GitHub: {e}")

    if IMGBB_API_KEY:
        try:
            with open(file_path, "rb") as f:
                b64_img = base64.b64encode(f.read()).decode("utf-8")
            res = requests.post(
                "https://api.imgbb.com/1/upload",
                data={"key": IMGBB_API_KEY, "image": b64_img, "expiration": 600},
                timeout=30
            )
            if res.status_code == 200:
                url = res.json().get("data", {}).get("url")
                if url:
                    return url
        except Exception as e:
            print(f"⚠️ Upload ImgBB gagal: {e}")

    return None


def posting_ke_facebook(file_gambar, caption_bersih, url_gambar_publik=None):
    post_id = None
    photo_id = None
    err_terakhir = ""

    if url_gambar_publik:
        for percobaan in range(1, 3):
            try:
                res_url = requests.post(
                    f"https://graph.facebook.com/v21.0/{FB_PAGE_ID}/photos",
                    data={"url": url_gambar_publik, "message": caption_bersih, "access_token": META_TOKEN},
                    timeout=35
                )
                if res_url.status_code == 200:
                    data_fb = res_url.json()
                    post_id = data_fb.get("post_id")
                    photo_id = data_fb.get("id")
                    break
                err_terakhir = res_url.text
                print(f"⚠️ Percobaan FB URL #{percobaan} gagal ({res_url.status_code}): {err_terakhir}")
                time.sleep(8)
            except Exception as e:
                err_terakhir = str(e)
                time.sleep(8)

    if not post_id and not photo_id:
        try:
            with open(file_gambar, "rb") as img_file:
                res_fb = requests.post(
                    f"https://graph.facebook.com/v21.0/{FB_PAGE_ID}/photos",
                    data={"message": caption_bersih, "access_token": META_TOKEN},
                    files={"source": img_file},
                    timeout=35
                )
            if res_fb.status_code == 200:
                data_fb = res_fb.json()
                post_id = data_fb.get("post_id")
                photo_id = data_fb.get("id")
            else:
                err_terakhir = res_fb.text
        except Exception as e:
            err_terakhir = str(e)

    target_komen_id = post_id or photo_id
    if target_komen_id:
        time.sleep(6)
        teks_komen = random.choice(IKLAN_ROTASI).strip()
        berhasil_komen_fb = False

        # Coba kirim komentar ke post_id lalu fallback ke photo_id jika perlu
        for objek_id in [i for i in [post_id, photo_id] if i]:
            try:
                res_komen = requests.post(
                    f"https://graph.facebook.com/v21.0/{objek_id}/comments",
                    data={"message": teks_komen, "access_token": META_TOKEN},
                    timeout=30
                )
                if res_komen.status_code == 200:
                    print("✅ Berhasil menambahkan komentar promo di Facebook Page!")
                    berhasil_komen_fb = True
                    break
                else:
                    print(f"⚠️ Gagal komentar FB pada {objek_id}: {res_komen.text}")
            except Exception as e:
                print(f"⚠️ Error komentar FB: {e}")

        if not berhasil_komen_fb:
            print("ℹ️ Tip: Pastikan izin 'pages_manage_engagement' tercentang di META_TOKEN agar komentar otomatis FB aktif.")
        return True, ""

    return False, err_terakhir


def posting_ke_instagram(image_url, caption):
    if not IG_USER_ID or not META_TOKEN or not image_url:
        return False
    for percobaan in range(1, 3):
        try:
            res_container = requests.post(
                f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media",
                data={
                    "image_url": image_url,
                    "caption": caption[:2200],
                    "access_token": META_TOKEN
                },
                timeout=35
            )
            data_c = res_container.json()
            creation_id = data_c.get("id")
            if not creation_id:
                print(f"❌ Gagal buat container Instagram (#{percobaan}): {data_c}")
                time.sleep(10)
                continue

            time.sleep(10)

            res_pub = requests.post(
                f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish",
                data={
                    "creation_id": creation_id,
                    "access_token": META_TOKEN
                },
                timeout=35
            )
            if res_pub.status_code == 200:
                ig_media_id = res_pub.json().get("id")
                print("✅ Berhasil posting ke Instagram!")

                # Tambahkan komentar pertama berisi promo soft-selling di Instagram
                if ig_media_id:
                    time.sleep(5)
                    teks_komen = random.choice(IKLAN_ROTASI).strip()
                    try:
                        res_komen_ig = requests.post(
                            f"https://graph.facebook.com/v21.0/{ig_media_id}/comments",
                            data={
                                "message": teks_komen,
                                "access_token": META_TOKEN
                            },
                            timeout=30
                        )
                        if res_komen_ig.status_code == 200:
                            print("✅ Berhasil menambahkan komentar promo di Instagram!")
                        else:
                            print(f"⚠️ Gagal komentar Instagram (pastikan izin 'instagram_manage_comments' aktif): {res_komen_ig.text}")
                    except Exception as e:
                        print(f"⚠️ Error komentar Instagram: {e}")

                return True
            else:
                print(f"❌ Gagal publish Instagram (#{percobaan}): {res_pub.text}")
                time.sleep(10)
        except Exception as e:
            print(f"❌ Error Instagram API (#{percobaan}): {e}")
            time.sleep(10)
    return False


def posting_ke_threads(image_url, caption_threads_ringkas, hashtag_dinamis):
    if not THREADS_USER_ID or not THREADS_TOKEN or not image_url:
        return False
    try:
        try:
            requests.get(
                "https://graph.threads.net/refresh_access_token",
                params={"grant_type": "th_refresh_token", "access_token": THREADS_TOKEN},
                timeout=15
            )
        except Exception:
            pass

        tag_pertama = hashtag_dinamis.split()[0] if hashtag_dinamis else "#BeritaTerkini"
        teks_threads = f"{caption_threads_ringkas}\n\n{tag_pertama}"

        if len(teks_threads) > 495:
            batas = teks_threads[:470]
            titik_terakhir = max(batas.rfind("."), batas.rfind("?"), batas.rfind("!"))
            if titik_terakhir > 200:
                teks_threads = f"{batas[:titik_terakhir + 1]}\n\n{tag_pertama}"
            else:
                teks_threads = f"{batas.rsplit(' ', 1)[0]}\n\n{tag_pertama}"

        res_container = requests.post(
            f"https://graph.threads.net/v1.0/{THREADS_USER_ID}/threads",
            data={
                "media_type": "IMAGE",
                "image_url": image_url,
                "text": teks_threads,
                "access_token": THREADS_TOKEN
            },
            timeout=45
        )
        creation_id = res_container.json().get("id")
        if not creation_id:
            print(f"❌ Gagal buat container Threads: {res_container.text}")
            return False

        time.sleep(8)

        res_pub = requests.post(
            f"https://graph.threads.net/v1.0/{THREADS_USER_ID}/threads_publish",
            data={
                "creation_id": creation_id,
                "access_token": THREADS_TOKEN
            },
            timeout=45
        )
        if res_pub.status_code != 200:
            print(f"❌ Gagal publish Threads: {res_pub.text}")
            return False

        thread_post_id = res_pub.json().get("id")
        print("✅ Berhasil posting utama ke Threads (teks utuh tanpa terpotong)!")

        if thread_post_id:
            time.sleep(4)
            teks_reply = random.choice(IKLAN_THREADS_REPLY)
            res_reply_c = requests.post(
                f"https://graph.threads.net/v1.0/{THREADS_USER_ID}/threads",
                data={
                    "media_type": "TEXT",
                    "text": teks_reply,
                    "reply_to_id": thread_post_id,
                    "access_token": THREADS_TOKEN
                },
                timeout=45
            )
            reply_cid = res_reply_c.json().get("id")
            if reply_cid:
                time.sleep(4)
                res_reply_pub = requests.post(
                    f"https://graph.threads.net/v1.0/{THREADS_USER_ID}/threads_publish",
                    data={
                        "creation_id": reply_cid,
                        "access_token": THREADS_TOKEN
                    },
                    timeout=45
                )
                if res_reply_pub.status_code == 200:
                    print("✅ Berhasil menambahkan balasan promo di utas Threads!")

        return True
    except Exception as e:
        print(f"❌ Error Threads API: {e}")
        return False


if __name__ == "__main__":
    if not GEMINI_KEY or not FB_PAGE_ID or not META_TOKEN:
        print("Error: GEMINI_KEY, FB_PAGE_ID, atau META_TOKEN belum diisi di GitHub Secrets.")
        exit(1)

    sekarang = waktu_wib_sekarang()
    hari_ini_str = sekarang.strftime("%Y-%m-%d")
    riwayat = muat_riwayat()

    kategori_terpakai_hari_ini = [
        r.get("kategori") for r in riwayat if isinstance(r, dict) and r.get("tanggal") == hari_ini_str
    ]
    kandidat_sumber = [s for s in SUMBER_BERITA_HARIAN if s["kategori"] not in kategori_terpakai_hari_ini]
    if not kandidat_sumber:
        kandidat_sumber = SUMBER_BERITA_HARIAN.copy()

    random.shuffle(kandidat_sumber)

    kandidat_berita = []
    daftar_sumber_cek = kandidat_sumber + [s for s in SUMBER_BERITA_HARIAN if s not in kandidat_sumber]

    for sumber in daftar_sumber_cek:
        daftar = ambil_berita(sumber["rss"], sumber.get("fallback_rss"))
        for b in daftar:
            if any(k in b["judul"].lower() for k in BLACKLIST_KATA):
                continue
            status, g_lama = cek_status_topik(b["judul"], riwayat, hari_ini_str)
            if status == "BARU":
                kandidat_berita.append((b, sumber, "BARU", -1))
            elif status == "ULANG_BEDA_HARI":
                kandidat_berita.append((b, sumber, "ULANG_BEDA_HARI", g_lama))
        if len(kandidat_berita) >= 8:
            break

    kandidat_berita.sort(key=lambda x: 0 if x[2] == "BARU" else 1)

    if not kandidat_berita:
        print("Tidak ada kandidat berita yang memenuhi syarat saat ini.")
        exit(0)

    berhasil_olah = False
    for b, sumber_terpilih, status_topik, gaya_lama in kandidat_berita[:6]:
        pilihan_indeks = [i for i in range(len(GAYA_BAHASA_HARI)) if i != gaya_lama]
        gaya_index = random.choice(pilihan_indeks)
        gaya_bahasa_pilih = GAYA_BAHASA_HARI[gaya_index]
        gaya_animasi_pilih = GAYA_ANIMASI_HARI[gaya_index]

        print(f"[{hari_ini_str}] Kategori: {sumber_terpilih['kategori']} | Status: {status_topik} | Gaya #{gaya_index}")
        print(f"Mengolah berita: {b['judul']}")

        headline_cb, caption_fb_ig, caption_threads, prompt_animasi, hashtag_dinamis = olah_konten_monetisasi(
            GEMINI_KEY,
            b["judul"],
            b["ringkasan"],
            sumber_terpilih["kategori"],
            gaya_bahasa_pilih,
            is_sudut_pandang_baru=(status_topik == "ULANG_BEDA_HARI")
        )

        if not headline_cb or not caption_fb_ig:
            continue

        caption_bersih_utama = (
            f"{caption_fb_ig}\n\n"
            f"Sumber informasi: Media Nasional\n\n"
            f"{hashtag_dinamis}"
        )

        if any(k in (headline_cb + " " + caption_bersih_utama + " " + caption_threads).lower() for k in BLACKLIST_KATA):
            print("Konten diblokir filter keamanan UU ITE & Monetisasi, mencari berita lain...")
            simpan_riwayat(b["judul"], headline_cb, sumber_terpilih["kategori"], hari_ini_str, gaya_index)
            continue

        file_gambar = buat_poster_scroll_stopping(
            headline_cb,
            sumber_terpilih["kategori"],
            sumber_terpilih["warna_aksen"],
            prompt_animasi,
            gaya_animasi_pilih
        )

        url_gambar_publik = upload_gambar_publik(file_gambar)

        # 1. Posting ke Facebook Page
        sukses_fb, err_fb = posting_ke_facebook(file_gambar, caption_bersih_utama, url_gambar_publik)
        if sukses_fb:
            print(f"✅ Berhasil posting ke Facebook Page! Headline: {headline_cb}")
        else:
            print(f"⚠️ Facebook Page gagal dilewati sementara: {err_fb}")

        # 2. Posting ke Instagram & Threads
        sukses_ig = False
        sukses_threads = False
        if url_gambar_publik:
            if IG_USER_ID:
                sukses_ig = posting_ke_instagram(url_gambar_publik, caption_bersih_utama)
            if THREADS_USER_ID:
                sukses_threads = posting_ke_threads(url_gambar_publik, caption_threads, hashtag_dinamis)

        if sukses_fb or sukses_ig or sukses_threads:
            print(f"🏷️ Hashtag dinamis: {hashtag_dinamis}")
            simpan_riwayat(b["judul"], headline_cb, sumber_terpilih["kategori"], hari_ini_str, gaya_index)
            berhasil_olah = True
            break
        else:
            print("❌ Ketiga platform gagal pada kandidat berita ini, mencoba kandidat berita berikutnya...")
            continue

    if not berhasil_olah:
        print("❌ Gagal mengolah berita setelah mencoba beberapa kandidat. Cek log error Gemini di atas.")
        exit(1)
