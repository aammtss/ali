import telebot
import PyPDF2
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os
import requests, json, uuid
import time
import math

API_TOKEN = "8385827961:AAFvXosunPmGSog7vn0zZJl3RyINV7LLuS0"
bot = telebot.TeleBot(API_TOKEN)
iid = uuid.uuid4().hex.upper()

# تسجيل الخط المخصص oop
pdfmetrics.registerFont(TTFont("oop", "oop.ttf"))

def gett():
    url = "https://api.vulcanlabs.co/smith-auth/api/v1/token"
    payload = {"device_id": iid,"order_id": "","product_id": "","purchase_token": "","subscription_id": ""}
    headers = {
        'User-Agent': "Chat Smith Android, Version 4.0.5(1032)",
        'Accept': "application/json",
        'Content-Type': "application/json",
        'x-vulcan-application-id': "com.smartwidgetlabs.chatgpt"
    }
    res = requests.post(url, data=json.dumps(payload), headers=headers, timeout=60).json()
    return res.get("AccessToken")

def sse(token, mes):
    try:
        url = "https://api.vulcanlabs.co/smith-v2/api/v7/chat_android"
        payload = {
            "model": "gpt-4o-mini",
            "user": iid,
            "messages": [{"role": "user","content": f"ترجم هذا النص للعربية:\n{mes}"}],
            "max_tokens": 2000,
            "nsfw_check": True
        }
        headers = {
            'User-Agent': "Chat Smith Android, Version 4.0.5(1032)",
            'Accept': "application/json",
            'Content-Type': "application/json",
            'x-vulcan-application-id': "com.smartwidgetlabs.chatgpt",
            'authorization': f"Bearer {token}"
        }
        res = requests.post(url, data=json.dumps(payload), headers=headers, timeout=60).json()
        return res["choices"][0]["Message"]["content"]
    except Exception as e:
        return f"[خطأ بالترجمة: {str(e)}]"

token = gett()

@bot.message_handler(commands=['start'])
def welcome(message):
    bot.send_message(message.chat.id, "👋 مرحباً! أرسل ملف PDF أو TXT كبير جدًا (>200 صفحة) لأقوم بترجمته.\n💡 سيتم حفظ نسخة جزئية لكل جزء أثناء الترجمة وسيتم دمجها بعد اكتمال كل الأجزاء.")

def visual_progress(percent):
    total_blocks = 20
    filled = int(total_blocks * percent / 100)
    empty = total_blocks - filled
    return "▰"*filled + "▱"*empty + f" {percent}%"

def split_text(text, max_length=500):
    words = text.split()
    chunks, chunk, length = [], [], 0
    for w in words:
        length += len(w)+1
        if length > max_length:
            chunks.append(" ".join(chunk))
            chunk = [w]
            length = len(w)+1
        else:
            chunk.append(w)
    if chunk: chunks.append(" ".join(chunk))
    return chunks

def save_pdf(translated_text, output_pdf):
    c = canvas.Canvas(output_pdf, pagesize=A4)
    width, height = A4
    y = height - 50
    line_height = 15
    margin = 50
    max_width = width - 2*margin

    # استخدام الخط oop
    c.setFont("oop", 12)

    for eng, ar in translated_text:
        for l in simpleSplit(eng, "oop", 12, max_width):
            if y < 50:
                c.showPage()
                y = height - 50
                c.setFont("oop", 12)
            c.drawString(margin, y, l)
            y -= line_height

        for l in simpleSplit(ar, "oop", 12, max_width):
            if y < 50:
                c.showPage()
                y = height - 50
                c.setFont("oop", 12)
            c.drawString(margin, y, l)
            y -= line_height

        y -= 5
    c.save()

def save_txt(translated_text, output_txt):
    with open(output_txt,"w",encoding="utf-8") as f:
        for eng, ar in translated_text:
            f.write(eng+"\n"+ar+"\n\n")

@bot.message_handler(content_types=['document'])
def handle_docs(message):
    filename, progress_msg = None, None
    all_final_translations = []
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        filename = message.document.file_name
        ext = os.path.splitext(filename)[1].lower()
        with open(filename, 'wb') as f: f.write(downloaded_file)
        bot.reply_to(message, "📖 جاري قراءة الملف وترجمته عبر NERO...")

        # قراءة النصوص
        lines = []
        if ext == ".pdf":
            pdf_reader = PyPDF2.PdfReader(open(filename,'rb'))
            for page in pdf_reader.pages:
                text = page.extract_text()
                if text:
                    for line in text.split("\n"):
                        if line.strip(): lines.append(line)
        elif ext == ".txt":
            with open(filename,"r",encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip()]
        else:
            bot.reply_to(message, "❌ صيغة الملف غير مدعومة. فقط PDF و TXT.")
            return

        chunk_size = 50 if ext==".pdf" else 500
        total_chunks = math.ceil(len(lines)/chunk_size)

        for part_num in range(total_chunks):
            start_idx = part_num*chunk_size
            end_idx = min((part_num+1)*chunk_size,len(lines))
            chunk_lines = lines[start_idx:end_idx]

            translated_text = []
            processed_lines = 0
            total_lines = len(chunk_lines)
            progress_msg = bot.send_message(message.chat.id,f"📝 ترجمة الجزء {part_num+1}/{total_chunks}:\n{visual_progress(0)}")

            for line in chunk_lines:
                chunks = split_text(line)
                translated_line = ""
                for sub_chunk in chunks:
                    translated_line += sse(token, sub_chunk)+" "
                translated_text.append((line, translated_line.strip()))
                processed_lines += 1
                percent = int((processed_lines/total_lines)*100)
                bot.edit_message_text(chat_id=message.chat.id,message_id=progress_msg.message_id,text=f"📝 ترجمة الجزء {part_num+1}/{total_chunks}:\n{visual_progress(percent)}")
                time.sleep(0.05)

            # حفظ النسخة الجزئية لكل جزء
            part_pdf = f"translated_part{part_num+1}.pdf"
            part_txt = f"translated_part{part_num+1}.txt"
            save_pdf(translated_text, part_pdf)
            save_txt(translated_text, part_txt)

            # إرسال النسخة الجزئية فور الانتهاء
            for fpath in [part_pdf, part_txt]:
                with open(fpath,"rb") as f:
                    bot.send_document(message.chat.id,f)

            all_final_translations.extend(translated_text)
            bot.delete_message(chat_id=message.chat.id,message_id=progress_msg.message_id)
            # حذف الملفات الجزئية بعد إرسالها
            for f in [part_pdf, part_txt]:
                if os.path.exists(f): os.remove(f)

        # ==== حفظ الملف النهائي بعد دمج كل الأجزاء ====
        final_pdf = "translated_final_" + os.path.splitext(filename)[0] + ".pdf"
        final_txt = "translated_final_" + os.path.splitext(filename)[0] + ".txt"
        save_pdf(all_final_translations, final_pdf)
        save_txt(all_final_translations, final_txt)

        # إرسال الملفات النهائية
        for fpath in [final_pdf, final_txt]:
            with open(fpath,"rb") as f:
                bot.send_document(message.chat.id,f)

    except Exception as e:
        if progress_msg:
            try:
                bot.edit_message_text(chat_id=message.chat.id,message_id=progress_msg.message_id,text=f"❌ حدث خطأ أثناء الترجمة: {e}")
            except: pass
        else:
            bot.reply_to(message, f"❌ حدث خطأ: {e}")
    finally:
        for f in [filename if filename else None, final_pdf if 'final_pdf' in locals() else None, final_txt if 'final_txt' in locals() else None]:
            if f and os.path.exists(f): os.remove(f)

print("✅ البوت جاهز للعمل على الملفات الضخمة جدًا جدًا (>200 صفحة) مع النسخ الجزئية والدمج النهائي PDF + TXT...")
bot.infinity_polling()