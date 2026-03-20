from flask import Flask, render_template_string, request, redirect, session, url_for, send_from_directory, send_file
import pandas as pd
import requests
import os
import urllib.parse
import time
import shutil
import pytz
from datetime import datetime
from werkzeug.utils import secure_filename
from PIL import Image, ImageOps # Добавлен ImageOps для корректного поворота фото

app = Flask(__name__)
app.secret_key = 'arkon_final_pro_2026'

# Настройка часового пояса
try:
    tz = pytz.timezone('Asia/Yekaterinburg')
except:
    tz = pytz.utc

TOKEN = "y0__xD4pPpeGJyWPyCS0p3mFh5J8N1Pce3pDS53kRdOZSqyol1O"
REPORTS_ROOT = 'all_reports'
os.makedirs(REPORTS_ROOT, exist_ok=True)

@app.route('/logo.png')
def logo():
    return send_from_directory(os.getcwd(), 'logo.png')

def compress_image(input_path):
    """Сжатие фото до 1600px с сохранением правильной ориентации"""
    try:
        img = Image.open(input_path)
        img = ImageOps.exif_transpose(img) # Исправляет поворот фото с телефона
        
        width, height = img.size
        max_size = 1600
        if width > max_size or height > max_size:
            if width > height:
                new_height = int(max_size * height / width)
                img = img.resize((max_size, new_height), Image.LANCZOS)
            else:
                new_width = int(max_size * width / height)
                img = img.resize((new_width, max_size), Image.LANCZOS)
        
        img.save(input_path, optimize=True, quality=80)
    except Exception as e:
        print(f"Ошибка сжатия: {e}")

def upload_to_yandex(local_path, remote_folder):
    try:
        headers = {"Authorization": f"OAuth {TOKEN}"}
        api_base = "https://cloud-api.yandex.net"
        safe_folder = urllib.parse.quote(remote_folder.replace(" ", "_"))
        filename = urllib.parse.quote(os.path.basename(local_path))
        requests.put(f"{api_base}?path={safe_folder}", headers=headers, timeout=5)
        upload_url = f"{api_base}/upload?path={safe_folder}/{filename}&overwrite=true"
        res = requests.get(upload_url, headers=headers, timeout=5).json()
        if 'href' in res:
            with open(local_path, 'rb') as f:
                requests.put(res['href'], data=f, timeout=60)
    except: pass

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        l_in = str(request.form.get('login')).strip().lower()
        p_in = str(request.form.get('password')).strip()
        try:
            df = pd.read_excel('database.xlsx', sheet_name='Users')
            df.columns = [str(c).strip().lower() for c in df.columns]
            user_match = df[(df['login'].astype(str).str.lower() == l_in) & (df['password'].astype(str) == p_in)]
            if not user_match.empty:
                session['user_full_name'] = str(user_match['name'].values[0])
                session['user_role'] = str(user_match['role'].values[0]).lower().strip() if 'role' in df.columns else 'user'
                return redirect(url_for('admin_panel' if session['user_role'] == 'admin' else 'index'))
            return "<h3>Ошибка входа</h3><a href='/login'>Назад</a>"
        except Exception as e: return f"Ошибка Excel: {e}"
    return '''
        <style>body{font-family:sans-serif; display:flex; justify-content:center; align-items:center; height:100vh; background:#f0f2f5; margin:0;} 
        form{background:white; padding:40px; border-radius:20px; box-shadow:0 10px 25px rgba(0,0,0,0.1); width:320px; text-align:center;}
        input{width:100%; padding:14px; margin:10px 0; border:1px solid #ddd; border-radius:10px; box-sizing:border-box;}
        button{width:100%; padding:14px; background:#007bff; color:white; border:none; border-radius:10px; font-weight:bold; cursor:pointer;}</style>
        <form method="post"><img src="/logo.png" style="width:140px"><br><br><h2>Вход Arkon</h2><input name="login" placeholder="Логин" required><input name="password" type="password" placeholder="Пароль" required><button>Войти</button></form>
    '''

@app.route('/admin')
def admin_panel():
    if session.get('user_role') != 'admin': return redirect(url_for('login'))
    all_folders = [f for f in os.listdir(REPORTS_ROOT) if os.path.isdir(os.path.join(REPORTS_ROOT, f))]
    all_folders.sort(key=lambda x: os.path.getctime(os.path.join(REPORTS_ROOT, x)), reverse=True)
    
    today_str = datetime.now(tz).strftime('%d-%m-%Y')
    stats = {
        'total': len(all_folders),
        'today': len([f for f in all_folders if today_str in f]),
        'workers': sorted(list(set([f.split('_')[0].replace('_', ' ') for f in all_folders])))
    }
    
    sel_w = request.args.get('worker')
    display_folders = [f for f in all_folders if f.startswith(sel_w.replace(' ', '_'))] if sel_w else all_folders

    return render_template_string('''
        <!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            :root { --bg: #f4f7f6; --card: #fff; --text: #333; }
            [data-theme="dark"] { --bg: #121212; --card: #1e1e1e; --text: #e0e0e0; }
            body{font-family:sans-serif; background: var(--bg); color: var(--text); padding:15px; margin:0;}
            .header{background: var(--card); padding:10px; border-bottom:1px solid #ddd; display:flex; justify-content:space-between; align-items:center;}
            .stats-grid{display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:20px;}
            .stat-card{background: #007bff; color: white; padding:15px; border-radius:12px; text-align:center;}
            .tabs{display:flex; gap:10px; overflow-x:auto; padding:10px 0;}
            .tab-btn{background:#e9ecef; border:none; padding:8px 15px; border-radius:20px; text-decoration:none; color:#333; font-size:12px; white-space:nowrap;}
            .tab-btn.active{background:#007bff; color:white;}
            .card{background: var(--card); padding:15px; border-radius:12px; margin-bottom:10px; display:flex; justify-content:space-between; align-items:center; box-shadow:0 2px 4px rgba(0,0,0,0.1);}
        </style></head>
        <body>
        <div class="header"><h3>Админ</h3><div><a href="/">Форма</a> | <a href="/logout" style="color:red">Выход</a></div></div>
        <div class="stats-grid">
            <div class="stat-card">Всего<br><b>{{s.total}}</b></div>
            <div class="stat-card" style="background:#28a745;">Сегодня<br><b>{{s.today}}</b></div>
        </div>
        <div class="tabs">
            <a href="/admin" class="tab-btn {% if not sel_w %}active{% endif %}">Все</a>
            {% for w in s.workers %}<a href="/admin?worker={{ w }}" class="tab-btn {% if sel_w == w %}active{% endif %}">{{ w }}</a>{% endfor %}
        </div>
        {% for f in folders %}<div class="card"><span style="font-size:12px;">{{ f }}</span><a href="/download/{{ f }}" style="background:#28a745; color:white; padding:8px; border-radius:5px; text-decoration:none; font-size:12px;">ZIP</a></div>{% endfor %}
        <script>if(localStorage.getItem("theme") === "dark") document.documentElement.setAttribute("data-theme", "dark");</script>
        </body></html>
    ''', s=stats, folders=display_folders, sel_w=sel_w)

@app.route('/download/<folder_name>')
def download_folder(folder_name):
    if session.get('user_role') != 'admin': return "Доступ"
    f_path = os.path.join(REPORTS_ROOT, folder_name)
    shutil.make_archive(f_path, 'zip', f_path)
    return send_file(f"{f_path}.zip", as_attachment=True)

@app.route('/', methods=['GET', 'POST'])
def index():
    if 'user_full_name' not in session: return redirect(url_for('login'))
    worker_name = session.get('user_full_name')
    is_admin = session.get('user_role') == 'admin'
    
    now_tz = datetime.now(tz)
    today_str = now_tz.strftime('%d-%m-%Y')
    today_prefix = f"{worker_name.replace(' ', '_')}_{today_str}"
    has_report_today = any(f.startswith(today_prefix) for f in os.listdir(REPORTS_ROOT))

    try:
        xls = pd.ExcelFile('database.xlsx')
        df_obj = pd.read_excel(xls, sheet_name=0)
        objects = (df_obj.iloc[:, 0].astype(str) + " д." + df_obj.iloc[:, 1].astype(str)).tolist()
        df_jobs = pd.read_excel(xls, sheet_name=1).dropna(how='all').drop_duplicates()
        job_groups = {}
        for idx, row in df_jobs.iterrows():
            cat = str(row.iloc[0]).strip()
            # Индексы: 0-Класс, 1-Тип, 2-Раскладка, 3-Ед. Изм.
            job_groups.setdefault(cat, []).append({
                'id': f"row_{idx}", 
                'name': str(row.iloc[1]).strip(), 
                'layout': str(row.iloc[2]).strip(),
                'unit': str(row.iloc[3]).strip() if len(row) > 3 else ''
            })
    except Exception as e: return f"Ошибка Excel: {e}"

    if request.method == 'POST':
        worker = session['user_full_name']
        obj_name = request.form.get('obj')
        report_data = []
        df_jobs_raw = pd.read_excel('database.xlsx', sheet_name=1)
        for idx, row in df_jobs_raw.iterrows():
            val = request.form.get(f"val_row_{idx}")
            if val and val.strip() not in ['', '0']:
                report_data.append({
                    'Монтажник': worker, 
                    'Объект': obj_name, 
                    'Тип работ': str(row.iloc[1]), 
                    'Раскладка': str(row.iloc[2]), 
                    'Кол-во': val,
                    'Ед. Изм.': str(row.iloc[3]) if len(row) > 3 else ''
                })
        
        timestamp = datetime.now(tz).strftime('%d-%m-%Y_%H-%M')
        folder_name = f"{worker.replace(' ', '_')}_{timestamp}"
        server_path = os.path.join(REPORTS_ROOT, folder_name)
        os.makedirs(server_path, exist_ok=True)
        
        rep_file = os.path.join(server_path, f"Report_{timestamp}.xlsx")
        pd.DataFrame(report_data).to_excel(rep_file, index=False)
        upload_to_yandex(rep_file, folder_name)
        
        for p in request.files.getlist('photos'):
            if p.filename:
                p_path = os.path.join(server_path, secure_filename(p.filename))
                p.save(p_path)
                compress_image(p_path)
                upload_to_yandex(p_path, folder_name)
        return "<h2>Отчет сохранен!</h2><a href='/'>Назад</a>"

    return render_template_string('''
        <!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            :root { --bg: #f4f7f6; --card: #fff; --text: #333; --border: #ddd; --acc: #007bff; }
            [data-theme="dark"] { --bg: #1a1a1a; --card: #2d2d2d; --text: #e0e0e0; --border: #444; --acc: #3391ff; }
            body{font-family:sans-serif;background: var(--bg); color: var(--text); padding:0; margin:0; transition: 0.3s;}
            .header{position: sticky; top: 0; z-index: 1000; display:flex; justify-content:space-between; padding:10px; background: var(--card); border-bottom:1px solid var(--border); align-items:center; box-shadow: 0 2px 5px rgba(0,0,0,0.1);}
            .search-box{padding: 10px; width: 100%; box-sizing: border-box;}
            .search-input{width: 100%; padding: 12px; border-radius: 25px; border: 1px solid var(--border); background: var(--card); color: var(--text); outline: none;}
            .status-bar{padding: 8px; text-align: center; font-size: 13px; font-weight: bold; color: white;}
            .card{background: var(--card); padding:15px; border-radius:12px; margin:10px; box-shadow:0 2px 4px rgba(0,0,0,0.2)}
            .accordion{background: var(--acc); color:white; cursor:pointer; padding:15px; width:100%; border:none; text-align:left; border-radius:10px; margin-bottom:5px; font-weight:bold}
            .panel{padding:0 15px; background: var(--card); display:none; border-radius:10px; margin-bottom:15px; border:1px solid var(--border)}
            input,select{width:100%;padding:12px;margin:5px 0;box-sizing:border-box;border-radius:8px;border:1px solid var(--border); background: var(--card); color: var(--text); font-size:16px;}
            .submit-btn{width:100%;padding:18px;background:#28a745;color:#fff;border:none;border-radius:12px;font-weight:bold;font-size:18px;cursor:pointer;margin-top:20px}
            .unit-text{font-size: 12px; color: #888; margin-left: 5px;}
            #confirmModal{display:none; position:fixed; z-index:2000; left:0; top:0; width:100%; height:100%; background:rgba(0,0,0,0.5); justify-content:center; align-items:center;}
            .modal-content{background:var(--card); padding:20px; border-radius:15px; width:280px; text-align:center;}
        </style></head>
        <body>
            <div class="header">
                <img src="/logo.png" style="height:30px">
                <div style="display:flex; gap:10px; align-items:center;">
                    <button onclick="closeAll()" style="background:none; border:none; font-size:18px; cursor:pointer;">📁</button>
                    <button onclick="toggleTheme()" style="background:none; border:none; font-size:18px; cursor:pointer;">🌓</button>
                    <span style="font-size:13px; max-width:80px; overflow:hidden;"><b>{{worker}}</b></span>
                </div>
                <div>{% if is_admin %}<a href="/admin" style="font-size:10px; border:1px solid var(--border); padding:2px; border-radius:4px; text-decoration:none; color: var(--text);">АДМИН</a>{% endif %}
                <a href="/logout" style="color:red; text-decoration:none; font-size:12px;">Выйти</a></div>
            </div>
            <div class="status-bar" style="background: {% if has_report %}#28a745{% else %}#6c757d{% endif %};">
                {% if has_report %} ✅ Отчет за сегодня отправлен {% else %} ℹ️ Вы еще не отчитались сегодня {% endif %}
            </div>
            <div class="search-box">
                <input type="text" id="searchInput" class="search-input" placeholder="🔍 Поиск по работам..." onkeyup="filterJobs()">
            </div>
            <form id="reportForm" method="post" enctype="multipart/form-data" style="padding:10px;">
                <div class="card"><label>Объект:</label><select name="obj">{% for o in objects %}<option>{{o}}</option>{% endfor %}</select></div>
                {% for cat, jobs in job_groups.items() %}
                <div class="category-block">
                    <button type="button" class="accordion">📁 {{cat}}</button>
                    <div class="panel">
                        {% for j in jobs %}
                        <div class="job-item" style="display:flex;justify-content:space-between;padding:12px 0;border-bottom:1px solid var(--border);align-items:center">
                            <div style="flex:1; padding-right:10px;"><span class="job-title" style="font-size:14px;">{{j.name}}</span><br><span style="font-size:11px; color:#d9534f; font-style:italic;">➔ {{j.layout}}</span></div>
                            <div style="display:flex; align-items:center;">
                                <input type="number" name="val_{{j.id}}" style="width:75px" placeholder="0">
                                <span class="unit-text">{{j.unit}}</span>
                            </div>
                        </div>
                        {% endfor %}
                    </div>
                </div>
                {% endfor %}
                <div class="card"><label>Фото:</label><input type="file" name="photos" multiple accept="image/*"><button type="button" class="submit-btn" onclick="showModal()">ОТПРАВИТЬ</button></div>
            </form>
            <div id="confirmModal"><div class="modal-content"><h3>Вы уверены?</h3><br>
            <button onclick="submitForm()" style="background:#28a745; color:white; padding:10px 20px; border:none; border-radius:8px; margin-right:10px;">ДА</button>
            <button onclick="hideModal()" style="background:#dc3545; color:white; padding:10px 20px; border:none; border-radius:8px;">НЕТ</button></div></div>
            <script>
                var acc = document.getElementsByClassName("accordion");
                for (var i = 0; i < acc.length; i++) { acc[i].onclick = function() { var p = this.nextElementSibling; p.style.display = (p.style.display === "block") ? "none" : "block"; }; }
                function filterJobs() {
                    let input = document.getElementById('searchInput').value.toLowerCase();
                    let categories = document.getElementsByClassName('category-block');
                    for (let cat of categories) {
                        let jobs = cat.getElementsByClassName('job-item');
                        let catVisible = false;
                        for (let job of jobs) {
                            let title = job.querySelector('.job-title').innerText.toLowerCase();
                            if (title.includes(input)) { job.style.display = "flex"; catVisible = true; } else { job.style.display = "none"; }
                        }
                        cat.style.display = catVisible ? "block" : "none";
                        let panel = cat.querySelector('.panel');
                        if (input.length > 1 && catVisible) panel.style.display = "block";
                        else if (input.length <= 1) panel.style.display = "none";
                    }
                }
                function showModal() { document.getElementById('confirmModal').style.display = 'flex'; }
                function hideModal() { document.getElementById('confirmModal').style.display = 'none'; }
                function submitForm() { document.getElementById('reportForm').submit(); }
                function closeAll() { var ps = document.getElementsByClassName("panel"); for (var i=0; i<ps.length; i++) ps[i].style.display = "none"; }
                function toggleTheme() {
                    const doc = document.documentElement;
                    const theme = doc.getAttribute("data-theme") === "dark" ? "light" : "dark";
                    doc.setAttribute("data-theme", theme);
                    localStorage.setItem("theme", theme);
                }
                if(localStorage.getItem("theme") === "dark") document.documentElement.setAttribute("data-theme", "dark");
            </script>
        </body></html>
    ''', objects=objects, job_groups=job_groups, worker=worker_name, is_admin=is_admin, has_report=has_report_today)

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
