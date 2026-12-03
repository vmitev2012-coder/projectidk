import base64
import hashlib
import hmac
import inspect
import json
import os
import random
import re
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Дневник за оценки", page_icon="📒", layout="wide",
                   initial_sidebar_state="expanded")

# по-новите версии на Streamlit заменят use_container_width с width="stretch"
STRETCH = ({"width": "stretch"} if "width" in inspect.signature(st.button).parameters
           else {"use_container_width": True})

DATA_DIR = "data"
BG_IMG = os.path.join(DATA_DIR, "login_bg.jpg")
BG_META = os.path.join(DATA_DIR, "login_bg.json")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
os.makedirs(DATA_DIR, exist_ok=True)

TYPES = ["Тест", "Проект", "Класна работа", "Контролна", "Домашна", "Устно изпитване", "Участие"]
DEFAULT_WEIGHTS = {"Тест": 2.0, "Проект": 2.0, "Класна работа": 3.0, "Контролна": 3.0,
                   "Домашна": 1.0, "Устно изпитване": 2.0, "Участие": 1.0}
GRADE_COLS = ["Ученик", "Предмет", "Тип", "Оценка", "Дата", "Бележка"]
STUDENT_COLS = ["Ученик", "Клас"]
GREETING = ("Здравейте! Питайте ме за средния успех на ученик или клас. Мога и да записвам: "
            "„Добави 6 на Иван Петров по математика тест“, "
            "„Добави 10 случайни ученика с оценки“ или „Напиши случайни оценки на всички по история“.")

# ======================= Тема (тъмна по подразбиране) =======================
LIGHT = {"theme.base": "light", "theme.primaryColor": "#4f46e5", "theme.backgroundColor": "#f4f6fb",
         "theme.secondaryBackgroundColor": "#ffffff", "theme.textColor": "#1b2130"}
DARK = {"theme.base": "dark", "theme.primaryColor": "#6366f1", "theme.backgroundColor": "#0b0f19",
        "theme.secondaryBackgroundColor": "#131a2a", "theme.textColor": "#e6e9f0"}

dark = st.session_state.get("dark_pref", True)
if st.session_state.get("_applied_dark", True) != dark:
    try:
        from streamlit import config as _cfg
        for _k, _v in (DARK if dark else LIGHT).items():
            _cfg.set_option(_k, _v)
    except Exception:
        pass
    st.session_state["_applied_dark"] = dark
    st.rerun()

BASE_CSS = """
.stApp {background-image: radial-gradient(1100px 520px at 50% -12%, var(--glow), transparent) !important;
    background-color: var(--bg) !important; font-family: Inter, "Segoe UI", system-ui, -apple-system, sans-serif;}
[data-testid="stHeader"] {background: transparent !important;}
.block-container {padding-top: 2rem !important; max-width: 1280px;}
.stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {color: var(--tx) !important;}
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p {color: var(--mu) !important;}
h1, h2, h3 {font-weight: 650 !important; letter-spacing: -.01em;}
[data-testid="stSidebar"] {background: var(--s1) !important; border-right: 1px solid var(--bd);}
.stButton > button, .stDownloadButton > button {border-radius: 10px; border: 1px solid var(--bd);
    background: var(--s2); color: var(--tx); font-weight: 500; transition: all .15s ease;}
.stButton > button:hover, .stDownloadButton > button:hover {border-color: var(--ac); color: var(--ac);}
.stButton > button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
    background: var(--ac) !important; border: 1px solid var(--ac) !important; color: #fff !important;}
.stButton > button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover {background: var(--ach) !important; border-color: var(--ach) !important;}
.stApp button[kind="primary"] p, .stApp [data-testid="stBaseButton-primary"] p,
.stApp [data-testid="stBaseButton-primaryFormSubmit"] p {color: #fff !important;}
.stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid var(--bd);}
.stTabs [data-baseweb="tab"] {background: transparent !important; border: none; padding: 10px 16px; font-weight: 500;}
.stTabs [data-baseweb="tab"] p {color: var(--mu) !important;}
.stTabs [aria-selected="true"] p {color: var(--tx) !important;}
.stTabs [data-baseweb="tab-highlight"] {background: var(--ac) !important; height: 2px;}
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"] {
    background: var(--s2) !important; color: var(--tx) !important; border-color: var(--bd) !important; border-radius: 10px;}
[data-testid="stExpander"] {background: var(--s1); border: 1px solid var(--bd) !important; border-radius: 12px;}
[data-testid="stForm"] {border-color: var(--bd) !important; border-radius: 14px;}

.app-header {display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 4px 0 18px; border-bottom: 1px solid var(--bd); margin-bottom: 22px;}
.app-title {font-size: 1.5rem; font-weight: 650; letter-spacing: -.01em; color: var(--tx);}
.app-sub {color: var(--mu); font-size: .9rem; margin-top: 2px;}
.pill {padding: 5px 14px; border-radius: 999px; background: var(--acs); color: var(--ac);
    font-weight: 600; font-size: .85rem; border: 1px solid var(--ac); white-space: nowrap;}
.cards {display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; margin-bottom: 24px;}
.card {background: var(--s1); border: 1px solid var(--bd); border-left: 3px solid var(--c);
    border-radius: 14px; padding: 16px 18px;}
.card .t {color: var(--mu); font-size: .74rem; text-transform: uppercase; letter-spacing: .07em; font-weight: 600;}
.card .n {font-size: 1.9rem; font-weight: 650; margin-top: 4px; color: var(--tx);}

.st-key-chat_panel {position: fixed; bottom: 100px; right: 24px; width: 380px; max-width: 92vw;
    z-index: 999999; background: var(--s1); color: var(--tx); border: 1px solid var(--bd);
    border-radius: 16px; box-shadow: 0 18px 50px rgba(0,0,0,.45); padding: 12px 14px;}
.st-key-chat_panel::after {content: ""; position: absolute; bottom: -9px; right: 30px; width: 16px; height: 16px;
    background: var(--s1); border-right: 1px solid var(--bd); border-bottom: 1px solid var(--bd); transform: rotate(45deg);}
.st-key-chat_fab {position: fixed; bottom: 24px; right: 24px; z-index: 1000000; width: 60px;}
.st-key-chat_fab button {width: 60px; height: 60px; border-radius: 50%; font-size: 1.7rem; padding: 0;
    background: var(--ac) !important; border: none !important; box-shadow: 0 8px 24px rgba(99,102,241,.45);}
.st-key-chat_fab button:hover {transform: translateY(-2px); background: var(--ach) !important;}
"""


def theme_css(is_dark):
    if is_dark:
        v = dict(bg="#0b0f19", s1="#131a2a", s2="#1a2236", bd="#26314a", tx="#e6e9f0", mu="#8b95a9",
                 ac="#6366f1", ach="#7c7ff5", acs="rgba(99,102,241,.14)", glow="rgba(99,102,241,.16)")
    else:
        v = dict(bg="#f4f6fb", s1="#ffffff", s2="#eef1f8", bd="#dfe4ee", tx="#1b2130", mu="#667085",
                 ac="#4f46e5", ach="#4338ca", acs="rgba(79,70,229,.10)", glow="rgba(79,70,229,.10)")
    head = ":root {" + "".join(f"--{k}: {x};" for k, x in v.items()) + "}"
    return "<style>" + head + BASE_CSS + "</style>"


st.markdown(theme_css(dark), unsafe_allow_html=True)


# ======================= Файлове и потребители =======================
def load(path, cols):
    if os.path.exists(path):
        df = pd.read_csv(path)
        for c in cols:
            if c not in df.columns:
                df[c] = ""
        return df[cols]
    return pd.DataFrame(columns=cols)


def save(df, path):
    df.to_csv(path, index=False)


def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200_000)
    return salt.hex(), h.hex()


def check_pw(pw, rec):
    _, h = hash_pw(pw, bytes.fromhex(rec["salt"]))
    return hmac.compare_digest(h, rec["hash"])


def user_dir(username=None):
    username = username or st.session_state.user["username"]
    d = os.path.join(DATA_DIR, "users", username)
    os.makedirs(d, exist_ok=True)
    return d


def sfile(username=None):
    return os.path.join(user_dir(username), "students.csv")


def gfile(username=None):
    return os.path.join(user_dir(username), "grades.csv")


# ======================= Фон на страницата за вход =======================
BG_DEFAULT = {"overlay": 55, "blur": 4}


def bg_settings():
    meta = dict(BG_DEFAULT)
    try:
        with open(BG_META, encoding="utf-8") as f:
            meta.update(json.load(f))
    except Exception:
        pass
    return meta


@st.cache_data(show_spinner=False)
def _bg_b64(path, mtime):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def save_bg(file, overlay, blur):
    """Записва снимката (смалена, като JPEG) и настройките."""
    if file is not None:
        from PIL import Image
        img = Image.open(file).convert("RGB")
        img.thumbnail((1600, 1600))
        img.save(BG_IMG, "JPEG", quality=82, optimize=True)
    with open(BG_META, "w", encoding="utf-8") as f:
        json.dump({"overlay": int(overlay), "blur": int(blur)}, f)


def remove_bg():
    for p in (BG_IMG, BG_META):
        if os.path.exists(p):
            os.remove(p)


def bg_css(is_dark):
    if not os.path.exists(BG_IMG):
        return ""
    m = bg_settings()
    b64 = _bg_b64(BG_IMG, os.path.getmtime(BG_IMG))
    a = max(0, min(90, int(m["overlay"]))) / 100
    rgb = "11,15,25" if is_dark else "244,246,251"
    card = "rgba(19,26,42,.74)" if is_dark else "rgba(255,255,255,.80)"
    return f"""<style>
.stApp::before {{content: ""; position: fixed; inset: -24px; z-index: 0; pointer-events: none;
    background: linear-gradient(rgba({rgb},{a}), rgba({rgb},{a})), url(data:image/jpeg;base64,{b64}) center / cover no-repeat;
    filter: blur({int(m["blur"])}px);}}
.block-container, [data-testid="stHeader"] {{position: relative; z-index: 1;}}
.st-key-login_card {{background: {card} !important; -webkit-backdrop-filter: blur(16px); backdrop-filter: blur(16px);}}
.login-title {{text-shadow: 0 2px 14px rgba(0,0,0,.35);}}
</style>"""


# ======================= Демо данни =======================
NAMES = ["Иван Петров", "Мария Георгиева", "Георги Димитров", "Елица Стоянова", "Николай Иванов",
         "Виктория Николова", "Александър Тодоров", "Габриела Христова", "Борис Колев",
         "Симона Атанасова", "Димитър Василев", "Йоана Петкова", "Стефан Йорданов",
         "Радостина Маринова", "Мартин Попов", "Никол Дончева", "Калоян Ангелов",
         "Теодора Златева", "Данаил Костов", "Криста Митева", "Преслав Симеонов",
         "Ивана Върбанова", "Любомир Филипов", "Анастасия Генчева", "Теодор Борисов",
         "Дария Тодорова", "Явор Ненов"]
SUBJECTS = ["Математика", "Български език", "Английски език", "История", "Биология"]
PROJECTS = ["Проект по темата", "Групов проект", "Презентация", "Реферат", "Изследователски проект"]


def make_demo(cls="7 А"):
    """27 ученика със случайни, предимно добри оценки (3–6)."""
    rnd = random.Random()
    students = pd.DataFrame({"Ученик": NAMES, "Клас": cls})
    rows = []
    for name in NAMES:
        base = rnd.uniform(4.6, 5.9)
        for subj in SUBJECTS:
            sb = base + rnd.uniform(-0.3, 0.3)
            for _ in range(4):
                t = rnd.choice(TYPES)
                g = min(6, max(3, round(rnd.gauss(sb, 0.55))))
                d = date(2026, 9, 15) + timedelta(days=rnd.randint(0, 75))
                note = rnd.choice(PROJECTS) if t == "Проект" else ""
                rows.append([name, subj, t, float(g), str(d), note])
    grades = pd.DataFrame(rows, columns=GRADE_COLS).sort_values("Дата").reset_index(drop=True)
    return students, grades


# ======================= Данни за избрания клас =======================
def all_classes():
    stu = load(sfile(), STUDENT_COLS)
    return sorted(stu["Клас"].dropna().astype(str).unique())


def load_class(cls):
    stu = load(sfile(), STUDENT_COLS)
    gr = load(gfile(), GRADE_COLS)
    stu["Клас"] = stu["Клас"].astype(str)
    in_cls = stu["Клас"] == cls
    names = set(stu.loc[in_cls, "Ученик"])
    g_in = gr["Ученик"].isin(names)
    st.session_state.students = stu[in_cls].reset_index(drop=True)
    st.session_state.other_students = stu[~in_cls].reset_index(drop=True)
    st.session_state.grades = gr[g_in].reset_index(drop=True)
    st.session_state.other_grades = gr[~g_in].reset_index(drop=True)
    st.session_state.loaded_class = cls
    st.session_state.chat = [{"role": "assistant", "content": GREETING}]


def persist():
    """Записва избрания клас обратно при останалите класове."""
    ss = st.session_state
    save(pd.concat([ss.other_students, ss.students], ignore_index=True), sfile())
    save(pd.concat([ss.other_grades, ss.grades], ignore_index=True), gfile())


# ======================= Изчисления =======================
def with_weights(df, weights):
    df = df.copy()
    df["Оценка"] = pd.to_numeric(df["Оценка"], errors="coerce")
    df = df.dropna(subset=["Оценка"])
    df["Тегло"] = df["Тип"].map(weights).fillna(1.0)
    return df


def averages(df, weighted, weights, by=("Ученик",)):
    df = with_weights(df, weights)
    if df.empty:
        return pd.DataFrame(columns=list(by) + ["Среден успех", "Брой оценки"])
    rows = []
    for key, g in df.groupby(list(by)):
        key = key if isinstance(key, tuple) else (key,)
        avg = (g["Оценка"] * g["Тегло"]).sum() / g["Тегло"].sum() if weighted else g["Оценка"].mean()
        rows.append({**dict(zip(by, key)), "Среден успех": round(avg, 2), "Брой оценки": len(g)})
    return pd.DataFrame(rows)


def word(avg):
    if avg >= 5.5: return "Отличен (6)"
    if avg >= 4.5: return "Много добър (5)"
    if avg >= 3.5: return "Добър (4)"
    if avg >= 3.0: return "Среден (3)"
    return "Слаб (2)"


def parse_grade(txt):
    """Приема 5, 5.5, 5,5 ... и връща число 2–6 или None."""
    try:
        v = float(str(txt).replace(",", ".").strip())
    except ValueError:
        return None
    return v if 2 <= v <= 6 else None


def add_grades(rows):
    new = pd.DataFrame(rows, columns=GRADE_COLS)
    st.session_state.grades = pd.concat([st.session_state.grades, new], ignore_index=True)
    persist()


# ======================= Чатбот =======================
def find_student(q, students):
    q = q.lower()
    for name in students["Ученик"].astype(str):
        if name.lower() in q:
            return name
    for name in students["Ученик"].astype(str):
        if name.split()[0].lower() in q:
            return name
    return None


def try_add_grade(q, students, grades):
    """Чатбот команда: „Добави 6 на Иван Петров по математика тест“."""
    ql = q.lower()
    if not any(k in ql for k in ["добави", "запиши", "постави", "сложи"]):
        return None
    m = re.search(r"(?<![\d.,])([2-6](?:[.,]\d+)?)(?![\d])", q)
    student = find_student(q, students)
    if not m or not student:
        return "За да запиша оценка, напишете оценка и ученик, напр.: „Добави 6 на Иван Петров по математика тест“."
    grade = parse_grade(m.group(1))
    if grade is None:
        return "Оценката трябва да е между 2 и 6."
    known = set(grades["Предмет"].dropna().astype(str)) | set(SUBJECTS)
    subject = next((x for x in known if x.lower()[:6] in ql), None)
    if not subject:
        return "Кажете по кой предмет е оценката, напр.: „… по математика“."
    gtype = next((t for t in TYPES if t.lower()[:-1] in ql), "Класна работа")
    add_grades([[student, subject, gtype, grade, str(date.today()), ""]])
    return f"Записах **{grade:g}** на **{student}** по {subject} ({gtype}) за днес."


# ---------- Чатбот: случайни ученици и оценки ----------
MALE = ["Александър", "Борис", "Виктор", "Георги", "Даниел", "Димитър", "Емил", "Живко", "Иван", "Кирил",
        "Красимир", "Любен", "Михаил", "Никола", "Николай", "Огнян", "Павел", "Петър", "Радослав", "Румен",
        "Самуил", "Стоян", "Тодор", "Филип", "Христо", "Цветан", "Ясен", "Атанас", "Благой", "Владимир"]
FEMALE = ["Александра", "Биляна", "Валентина", "Венера", "Гергана", "Диана", "Десислава", "Елена", "Жасмин",
          "Ива", "Калина", "Лилия", "Мила", "Невена", "Никол", "Ралица", "Румяна", "Силвия", "Стела", "Татяна",
          "Цветелина", "Христина", "Яна", "Албена", "Боряна", "Весела", "Деница", "Златина", "Лора", "Мартина"]
STEMS = ["Петров", "Иванов", "Георгиев", "Димитров", "Стоянов", "Николов", "Тодоров", "Христов", "Колев",
         "Атанасов", "Василев", "Петков", "Йорданов", "Маринов", "Попов", "Дончев", "Ангелов", "Златев",
         "Костов", "Митев", "Симеонов", "Върбанов", "Филипов", "Генчев", "Борисов", "Ненов", "Славов",
         "Радев", "Желязков", "Станчев"]
NUMW = {"един": 1, "една": 1, "два": 2, "две": 2, "три": 3, "четири": 4, "пет": 5, "шест": 6, "седем": 7,
        "осем": 8, "девет": 9, "десет": 10, "петнайсет": 15, "петнадесет": 15, "двайсет": 20,
        "двадесет": 20, "трийсет": 30, "тридесет": 30}
LEVELS = {"слаб": (2.6, 4.0, 2), "средн": (3.5, 4.8, 3), "отлич": (5.4, 6.0, 5), "добр": (4.4, 5.9, 3)}
LEVEL_NAMES = {"слаб": "слаби", "средн": "средни", "отлич": "отлични", "добр": "добри"}
MAX_NEW = 40


def random_names(n, taken):
    rnd = random.Random()
    taken, out, tries = set(taken), [], 0
    while len(out) < n and tries < 20000:
        tries += 1
        nm = (f"{rnd.choice(MALE)} {rnd.choice(STEMS)}" if rnd.random() < 0.5
              else f"{rnd.choice(FEMALE)} {rnd.choice(STEMS)}а")
        if nm not in taken:
            taken.add(nm)
            out.append(nm)
    return out


def level_from(ql):
    return next((k for k in ("слаб", "средн", "отлич", "добр") if k in ql), "добр")


def gen_grades(names, subjects, n_each, level):
    lo, hi, mn = LEVELS[level]
    rnd, rows = random.Random(), []
    for name in names:
        base = rnd.uniform(lo, hi)
        for subj in subjects:
            sb = base + rnd.uniform(-0.3, 0.3)
            for _ in range(n_each):
                t = rnd.choice(TYPES)
                g = min(6, max(mn, round(rnd.gauss(sb, 0.55))))
                d = date.today() - timedelta(days=rnd.randint(0, 60))
                note = rnd.choice(PROJECTS) if t == "Проект" else ""
                rows.append([name, subj, t, float(g), str(d), note])
    return rows


def known_subject(ql, grades):
    known = set(grades["Предмет"].dropna().astype(str)) | set(SUBJECTS)
    return next((x for x in known if x.lower()[:6] in ql), None)


def _list_names(names, k=6):
    return ", ".join(names[:k]) + (f" и още {len(names) - k}" if len(names) > k else "")


def try_add_students(q):
    """„Добави 10 случайни ученика с оценки“ / „Добави ученик Иван Петров“."""
    ql = q.lower()
    if not re.search(r"ученик|ученици|ученичк|деца", ql):
        return None
    if not any(v in ql for v in ["добави", "създай", "генерирай", "направи", "сложи", "запиши"]):
        return None
    ss = st.session_state
    taken = set(ss.students["Ученик"]) | set(ss.other_students["Ученик"])
    cls = ss.active_class
    want_grades = "без оценки" not in ql
    subj = known_subject(ql, ss.grades)
    subjects = [subj] if subj else SUBJECTS
    level = level_from(ql)

    # конкретен ученик по име
    nm = re.search(r"ученик(?:а|ът)?\s+([А-Я][а-я]+(?:\s+[А-Я][а-я]+)?)", q)
    random_req = "случайн" in ql or re.search(r"\d", ql) or any(re.search(rf"\b{w}\b", ql) for w in NUMW)
    if nm and not random_req:
        name = nm.group(1)
        if name in taken:
            return f"Ученик {name} вече съществува."
        ss.students = pd.concat([ss.students, pd.DataFrame({"Ученик": [name], "Клас": [cls]})], ignore_index=True)
        rows = gen_grades([name], subjects, 3, level) if "оценк" in ql else []
        if rows:
            ss.grades = pd.concat([ss.grades, pd.DataFrame(rows, columns=GRADE_COLS)], ignore_index=True)
        persist()
        return f"Добавих ученика **{name}** в клас {cls}" + (f" и записах {len(rows)} оценки." if rows else ".")

    n = None
    m = re.search(r"\b(\d{1,3})\b", ql)
    if m:
        n = int(m.group(1))
    else:
        n = next((v for w, v in NUMW.items() if re.search(rf"\b{w}\b", ql)), None)
    n = max(1, min(MAX_NEW, n or 5))
    names = random_names(n, taken)
    if not names:
        return "Не успях да измисля нови имена."
    ss.students = pd.concat([ss.students, pd.DataFrame({"Ученик": names, "Клас": cls})], ignore_index=True)
    rows = gen_grades(names, subjects, 3 if subj else 2, level) if want_grades else []
    if rows:
        ss.grades = pd.concat([ss.grades, pd.DataFrame(rows, columns=GRADE_COLS)], ignore_index=True)
    persist()
    msg = f"Добавих **{len(names)}** нови ученика в клас {cls}: {_list_names(names)}."
    if rows:
        msg += (f" Записах им {len(rows)} случайни оценки ({LEVEL_NAMES[level]} резултати"
                f"{', по ' + subj if subj else ''}).")
    return msg


def try_random_grades(q, students, grades):
    """„Напиши случайни оценки на всички по математика“ / „… на Иван Петров“."""
    ql = q.lower()
    if "случайн" not in ql or "оценк" not in ql:
        return None
    if not any(v in ql for v in ["напиши", "постави", "сложи", "добави", "запиши", "генерирай", "дай"]):
        return None
    student = find_student(q, students)
    if not student and not any(k in ql for k in ["всички", "класа", "целия", "всеки"]):
        return None  # вероятно е „добави N случайни ученика с оценки“
    names = [student] if student else students["Ученик"].astype(str).tolist()
    if not names:
        return "В този клас няма ученици."
    subj = known_subject(ql, grades)
    subjects = [subj] if subj else SUBJECTS
    m = re.search(r"(\d{1,2})\s*(?:случайни\s+)?оценк", ql)
    n_each = max(1, min(10, int(m.group(1)))) if m else (2 if subj else 1)
    level = level_from(ql)
    rows = gen_grades(names, subjects, n_each, level)
    add_grades(rows)
    who = student if student else f"всички {len(names)} ученика"
    return (f"Записах **{len(rows)}** случайни оценки на {who} "
            f"({LEVEL_NAMES[level]} резултати{', по ' + subj if subj else ', по всички предмети'}).")


def local_answer(q, grades, students, weighted, weights):
    ql = q.lower()
    if grades.empty:
        return "Все още няма въведени оценки."
    student = find_student(q, students)
    gtype = next((t for t in TYPES if t.lower()[:-1] in ql), None)
    subj = next((s for s in grades["Предмет"].dropna().unique() if str(s).lower() in ql), None)

    data = grades.copy()
    if gtype: data = data[data["Тип"] == gtype]
    if subj: data = data[data["Предмет"] == subj]
    scope = " ".join(filter(None, [f"по {subj}" if subj else "", f"({gtype})" if gtype else ""]))

    if student:
        d = data[data["Ученик"] == student]
        if d.empty:
            return f"Няма оценки за {student} {scope}."
        avg = averages(d, weighted, weights).iloc[0]["Среден успех"]
        lines = [f"**{student}** {scope}: среден успех **{avg:.2f}** – {word(avg)}, {len(d)} оценки."]
        by_type = averages(d, weighted, weights, by=("Тип",))
        lines += [f"- {r['Тип']}: {r['Среден успех']:.2f} ({r['Брой оценки']})" for _, r in by_type.iterrows()]
        weak = d[pd.to_numeric(d["Оценка"], errors="coerce") < 3]
        if not weak.empty:
            lines.append(f"Слаби оценки: {len(weak)} ({', '.join(weak['Тип'].astype(str) + ' ' + weak['Оценка'].astype(str))})")
        return "\n".join(lines)

    avg_df = averages(data, weighted, weights)
    if avg_df.empty:
        return f"Няма данни {scope}."

    if any(k in ql for k in ["слаб", "двойк", "рискъ", "проблем", "под 3"]):
        weak = avg_df[avg_df["Среден успех"] < 3.5].sort_values("Среден успех")
        if weak.empty:
            return "Няма ученици със среден успех под 3.50."
        return "Ученици в риск (успех под 3.50):\n" + "\n".join(
            f"- {r['Ученик']}: {r['Среден успех']:.2f}" for _, r in weak.iterrows())

    if any(k in ql for k in ["най-добр", "отличн", "топ", "първи", "най-висок"]):
        top = avg_df.sort_values("Среден успех", ascending=False).head(5)
        return f"Топ ученици {scope}:\n" + "\n".join(
            f"{i}. {r['Ученик']}: {r['Среден успех']:.2f}" for i, (_, r) in enumerate(top.iterrows(), 1))

    class_avg = round(with_weights(data, weights)["Оценка"].mean(), 2)
    best = avg_df.sort_values("Среден успех", ascending=False).iloc[0]
    worst = avg_df.sort_values("Среден успех").iloc[0]
    return (f"Обща справка {scope}:\n"
            f"- Средна оценка на всички: **{class_avg:.2f}**\n"
            f"- Най-висок успех: {best['Ученик']} ({best['Среден успех']:.2f})\n"
            f"- Най-нисък успех: {worst['Ученик']} ({worst['Среден успех']:.2f})\n"
            f"- Ученици с данни: {len(avg_df)}")


def claude_answer(q, grades, weighted, weights, api_key):
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    table = grades.to_csv(index=False)
    avg = averages(grades, weighted, weights).to_csv(index=False)
    prompt = (f"Ти си асистент на учител. Отговаряй на български, кратко и точно, САМО по данните.\n\n"
              f"ОЦЕНКИ (CSV):\n{table}\n\nСРЕДЕН УСПЕХ ПО УЧЕНИК:\n{avg}\n\nВъпрос: {q}")
    r = client.messages.create(model="claude-sonnet-4-6", max_tokens=800,
                               messages=[{"role": "user", "content": prompt}])
    return r.content[0].text


# ======================= Вход и регистрация =======================
def logout():
    keep = {"dark_pref", "_applied_dark"}
    for k in list(st.session_state.keys()):
        if k not in keep:
            del st.session_state[k]


LOGIN_CSS = """
<style>
.block-container {padding-top: 3.5rem !important; max-width: 1100px;}
.login-hero {text-align: center; margin: 0 auto 24px auto;}
.login-logo {width: 56px; height: 56px; margin: 0 auto 16px; border-radius: 14px; background: var(--ac);
    color: #fff; font-weight: 700; font-size: 1.6rem; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 10px 28px rgba(99,102,241,.4);}
.login-title {font-size: 1.7rem; font-weight: 650; letter-spacing: -.01em; color: var(--tx);}
.login-sub {color: var(--mu); margin-top: 4px;}
.st-key-login_card {background: var(--s1); border: 1px solid var(--bd); border-radius: 18px;
    padding: 26px 28px 14px; box-shadow: 0 24px 60px rgba(0,0,0,.35);}
.st-key-login_card [data-baseweb="tab-list"] {gap: 0; background: var(--s2); border-radius: 12px; padding: 4px; border-bottom: none;}
.st-key-login_card [data-baseweb="tab"] {flex: 1; justify-content: center; margin: 0; padding: 8px 12px; border-radius: 9px !important;}
.st-key-login_card [data-baseweb="tab"][aria-selected="true"] {background: var(--s1) !important; box-shadow: 0 1px 4px rgba(0,0,0,.3);}
.st-key-login_card [data-baseweb="tab-highlight"], .st-key-login_card [data-baseweb="tab-border"] {display: none !important;}
.st-key-login_card [data-testid="stForm"] {border: none; padding: 8px 0 0;}
.st-key-login_card [data-testid="stFormSubmitButton"] button {height: 2.9rem; font-size: 1rem;}
</style>
"""


def login_page():
    st.markdown(LOGIN_CSS + bg_css(dark), unsafe_allow_html=True)
    st.markdown("""
<div class="login-hero">
  <div class="login-logo">Д</div>
  <div class="login-title">Дневник за оценки</div>
  <div class="login-sub">Влезте в профила си или създайте нов</div>
</div>
""", unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 1.5, 1])
    with mid:
        with st.container(key="login_card"):
            t_in, t_up = st.tabs(["Вход", "Регистрация"])
            with t_in:
                with st.form("login_form"):
                    u = st.text_input("Потребителско име", placeholder="напр. maria_i")
                    p = st.text_input("Парола", type="password", placeholder="Вашата парола")
                    if st.form_submit_button("Вход", type="primary", **STRETCH):
                        users = load_users()
                        rec = users.get(u.strip().lower())
                        if rec and check_pw(p, rec):
                            st.session_state.user = {"username": u.strip().lower(), "name": rec["name"]}
                            st.rerun()
                        else:
                            st.error("Грешно потребителско име или парола.")
                st.caption("Нямате профил? Отворете раздела „Регистрация“.")
            with t_up:
                with st.form("signup_form"):
                    name = st.text_input("Име и фамилия", placeholder="напр. Мария Иванова")
                    u = st.text_input("Потребителско име", placeholder="напр. maria_i",
                                      help="3–30 символа: малки латински букви, цифри, _ и -")
                    c1, c2 = st.columns(2)
                    p1 = c1.text_input("Парола", type="password", placeholder="поне 6 символа")
                    p2 = c2.text_input("Повторете паролата", type="password")
                    demo = st.checkbox("Започни с демо данни (27 ученика)", value=True)
                    if st.form_submit_button("Създай профил", type="primary", **STRETCH):
                        uname = u.strip().lower()
                        users = load_users()
                        if not name.strip():
                            st.error("Въведете име.")
                        elif not re.fullmatch(r"[a-z0-9_-]{3,30}", uname):
                            st.error("Потребителското име трябва да е 3–30 символа: латински букви, цифри, _ или -.")
                        elif uname in users:
                            st.error("Това потребителско име вече е заето.")
                        elif len(p1) < 6:
                            st.error("Паролата трябва да е поне 6 символа.")
                        elif p1 != p2:
                            st.error("Паролите не съвпадат.")
                        else:
                            salt, h = hash_pw(p1)
                            users[uname] = {"name": name.strip(), "salt": salt, "hash": h}
                            save_users(users)
                            if demo:
                                _s, _g = make_demo()
                                save(_s, sfile(uname))
                                save(_g, gfile(uname))
                            st.session_state.user = {"username": uname, "name": name.strip()}
                            st.rerun()


def class_page():
    st.markdown(f"""
<div class="app-header"><div>
  <div class="app-title">Здравейте, {st.session_state.user['name']}</div>
  <div class="app-sub">Изберете клас, с който искате да работите</div>
</div></div>
""", unsafe_allow_html=True)
    classes = all_classes()
    if classes:
        st.markdown("**Вашите класове**")
        cols = st.columns(min(len(classes), 4))
        for i, c in enumerate(classes):
            if cols[i % len(cols)].button(f"{c}", key=f"cls_{c}", **STRETCH, type="primary"):
                st.session_state.active_class = c
                st.rerun()
    else:
        st.info("Все още нямате класове. Създайте първия си клас по-долу.")
    with st.form("new_class"):
        st.markdown("**Нов клас**")
        new = st.text_input("Име на класа", placeholder="напр. 8 Б")
        if st.form_submit_button("Създай и влез"):
            if new.strip():
                st.session_state.active_class = new.strip()
                st.rerun()
            else:
                st.error("Въведете име на класа.")
    if st.button("Изход"):
        logout()
        st.rerun()


if "user" not in st.session_state:
    login_page()
    st.stop()
if not st.session_state.get("active_class"):
    class_page()
    st.stop()

cls = st.session_state.active_class
if st.session_state.get("loaded_class") != cls:
    load_class(cls)

# ======================= Странична лента =======================
def _set_dark():
    st.session_state.dark_pref = st.session_state.dark_w


with st.sidebar:
    st.markdown(f"**{st.session_state.user['name']}**  \nКлас {cls}")
    c1, c2 = st.columns(2)
    if c1.button("Смени клас", **STRETCH):
        st.session_state.active_class = None
        st.session_state.pop("loaded_class", None)
        st.rerun()
    if c2.button("Изход", **STRETCH):
        logout()
        st.rerun()
    st.divider()
    if st.button("Отвори чатбота" if not st.session_state.get("chat_open") else "Затвори чатбота",
                 **STRETCH, type="primary"):
        st.session_state.chat_open = not st.session_state.get("chat_open", False)
        st.rerun()
    st.toggle("Тъмна тема", key="dark_w",
              value=st.session_state.get("dark_pref", True), on_change=_set_dark)
    st.divider()
    st.subheader("Настройки")
    weighted = st.toggle("Среден успех с тегла", value=False,
                         help="Ако е изключено – обикновена средна аритметична.")
    weights = DEFAULT_WEIGHTS.copy()
    if weighted:
        for t in TYPES:
            weights[t] = st.slider(t, 0.5, 5.0, DEFAULT_WEIGHTS[t], 0.5)
    st.divider()
    use_claude = st.toggle("Използвай Claude в чатбота", value=False)
    api_key = ""
    if use_claude:
        api_key = st.text_input("Anthropic API ключ", type="password",
                                value=os.getenv("ANTHROPIC_API_KEY", ""))
    st.divider()
    with st.expander("Демо данни"):
        st.caption(f"Заменя учениците и оценките на клас {cls} с 27 случайни ученика с добри оценки.")
        if st.button("Генерирай демо данни", **STRETCH):
            _s, _g = make_demo(cls)
            st.session_state.students, st.session_state.grades = _s, _g
            persist()
            st.rerun()
    with st.expander("Фон на входа"):
        st.caption("Снимка зад страницата за вход. Променя се за всички потребители.")
        _bm = bg_settings()
        _up = st.file_uploader("Качете снимка", type=["png", "jpg", "jpeg", "webp"], key="bg_up")
        _ov = st.slider("Затъмняване (%)", 0, 90, int(_bm["overlay"]), 5, key="bg_ov")
        _bl = st.slider("Размазване", 0, 16, int(_bm["blur"]), 1, key="bg_bl")
        b1, b2 = st.columns(2)
        if b1.button("Запази", key="bg_save", **STRETCH, type="primary"):
            if _up is not None and _up.size > 8 * 1024 * 1024:
                st.error("Снимката е над 8 MB.")
            elif _up is None and not os.path.exists(BG_IMG):
                st.warning("Първо изберете снимка.")
            else:
                try:
                    save_bg(_up, _ov, _bl)
                    st.success("Фонът е запазен.")
                except Exception as e:
                    st.error(f"Файлът не е валидна снимка: {e}")
        if b2.button("Премахни", key="bg_del", **STRETCH):
            remove_bg()
            st.rerun()
        if os.path.exists(BG_IMG):
            st.image(BG_IMG, caption="Текущ фон", **STRETCH)

# ======================= Заглавие и карти =======================
st.markdown(f"""
<div class="app-header">
  <div>
    <div class="app-title">Дневник за оценки</div>
    <div class="app-sub">Преместете мишката до левия или десния ръб на екрана, за да отворите менюто</div>
  </div>
  <div class="pill">Клас {cls}</div>
</div>
""", unsafe_allow_html=True)

_g = st.session_state.grades
_avg = averages(_g, weighted, weights)
_all = round(with_weights(_g, weights)["Оценка"].mean(), 2) if not _avg.empty else 0
_risk = int((_avg["Среден успех"] < 3.5).sum()) if not _avg.empty else 0
_top = int((_avg["Среден успех"] >= 5.5).sum()) if not _avg.empty else 0
st.markdown(f"""
<div class="cards">
  <div class="card" style="--c:#6366f1"><div class="t">Ученици</div><div class="n">{len(st.session_state.students)}</div></div>
  <div class="card" style="--c:#38bdf8"><div class="t">Оценки</div><div class="n">{len(_g)}</div></div>
  <div class="card" style="--c:#22c55e"><div class="t">Среден успех</div><div class="n">{_all:.2f}</div></div>
  <div class="card" style="--c:#f59e0b"><div class="t">Отличници</div><div class="n">{_top}</div></div>
  <div class="card" style="--c:#ef4444"><div class="t">В риск (под 3.50)</div><div class="n">{_risk}</div></div>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["Нова оценка", "Дневник", "Успех", "Ученици"])

# ---------- Нова оценка ----------
with tab1:
    names = st.session_state.students["Ученик"].tolist()
    if not names:
        st.info("В този клас още няма ученици. Добавете ги в раздел „Ученици“.")
    else:
        mode_in = st.radio("Как да въведете?", ["Една оценка", "Целия клас наведнъж"], horizontal=True)
        if mode_in == "Една оценка":
            with st.form("add_grade", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                student = c1.selectbox("Ученик", names)
                subject = c2.text_input("Предмет", value=st.session_state.get("last_subject", ""))
                gtype = c3.selectbox("Вид оценка", TYPES)
                c4, c5 = st.columns(2)
                grade_txt = c4.text_input("Оценка (напишете 2–6)", placeholder="напр. 5 или 5.5")
                gdate = c5.date_input("Дата", date.today())
                note = st.text_input("Бележка (по желание)", placeholder="напр. Проект „Растения“")
                if st.form_submit_button("Запиши оценката", type="primary"):
                    grade = parse_grade(grade_txt)
                    if not subject.strip():
                        st.error("Въведете предмет.")
                    elif grade is None:
                        st.error("Оценката трябва да е число от 2 до 6 (напр. 5 или 5.5).")
                    else:
                        st.session_state.last_subject = subject.strip()
                        add_grades([[student, subject.strip(), gtype, grade, str(gdate), note]])
                        st.success(f"Записана оценка {grade:g} ({gtype}) за {student}.")
        else:
            st.caption("Напишете оценка до всеки ученик. Празните редове се пропускат.")
            with st.form("bulk_grades"):
                c1, c2, c3 = st.columns(3)
                subject = c1.text_input("Предмет", value=st.session_state.get("last_subject", ""))
                gtype = c2.selectbox("Вид оценка", TYPES)
                gdate = c3.date_input("Дата", date.today())
                note = st.text_input("Бележка (по желание)", placeholder="напр. Контролна по дроби")
                table = pd.DataFrame({"Ученик": names, "Оценка": [""] * len(names)})
                edited = st.data_editor(
                    table, hide_index=True, **STRETCH, disabled=["Ученик"],
                    key=f"bulk_{cls}",
                    column_config={"Оценка": st.column_config.TextColumn("Оценка (2–6)", max_chars=4)})
                if st.form_submit_button("Запиши всички оценки", type="primary"):
                    rows, bad = [], []
                    for _, r in edited.iterrows():
                        txt = str(r["Оценка"] or "").strip()
                        if not txt:
                            continue
                        g = parse_grade(txt)
                        if g is None:
                            bad.append(f"{r['Ученик']} („{txt}“)")
                        else:
                            rows.append([r["Ученик"], subject.strip(), gtype, g, str(gdate), note])
                    if not subject.strip():
                        st.error("Въведете предмет.")
                    elif not rows and not bad:
                        st.warning("Не сте въвели нито една оценка.")
                    else:
                        if rows:
                            st.session_state.last_subject = subject.strip()
                            add_grades(rows)
                            st.success(f"Записани са {len(rows)} оценки ({gtype}, {subject.strip()}).")
                        if bad:
                            st.error("Невалидни оценки (пропуснати): " + ", ".join(bad))

# ---------- Дневник ----------
with tab2:
    g = st.session_state.grades
    if g.empty:
        st.info("Няма въведени оценки.")
    else:
        f1, f2, f3 = st.columns(3)
        fs = f1.multiselect("Ученик", sorted(g["Ученик"].unique()))
        fsub = f2.multiselect("Предмет", sorted(g["Предмет"].astype(str).unique()))
        ft = f3.multiselect("Вид", TYPES)
        mask = pd.Series(True, index=g.index)
        if fs: mask &= g["Ученик"].isin(fs)
        if fsub: mask &= g["Предмет"].isin(fsub)
        if ft: mask &= g["Тип"].isin(ft)
        st.caption("Можете да редактирате или изтривате редове директно в таблицата.")
        edited = st.data_editor(
            g[mask], num_rows="dynamic", **STRETCH, key="grade_editor",
            column_config={
                "Тип": st.column_config.SelectboxColumn(options=TYPES),
                "Оценка": st.column_config.NumberColumn(min_value=2, max_value=6, step=0.5),
            })
        if st.button("Запази промените"):
            rest = g[~mask]
            st.session_state.grades = pd.concat([rest, edited], ignore_index=True)
            persist()
            st.success("Запазено.")
            st.rerun()

# ---------- Успех ----------
with tab3:
    g = st.session_state.grades
    if g.empty:
        st.info("Няма данни.")
    else:
        mode = st.radio("Покажи", ["Общо по ученик", "По ученик и предмет", "По ученик и вид оценка"],
                        horizontal=True)
        by = {"Общо по ученик": ("Ученик",),
              "По ученик и предмет": ("Ученик", "Предмет"),
              "По ученик и вид оценка": ("Ученик", "Тип")}[mode]
        res = averages(g, weighted, weights, by=by)
        if mode == "Общо по ученик":
            res["Оценка словом"] = res["Среден успех"].apply(word)
            res = res.sort_values("Среден успех", ascending=False)

        def _color(v):
            if dark:
                bg, fg = ("rgba(239,68,68,.22)", "#f87171") if v < 3 else \
                         ("rgba(245,158,11,.22)", "#fbbf24") if v < 3.5 else \
                         ("rgba(234,179,8,.18)", "#facc15") if v < 4.5 else \
                         ("rgba(34,197,94,.16)", "#4ade80") if v < 5.5 else \
                         ("rgba(16,185,129,.24)", "#34d399")
            else:
                bg, fg = ("#fee2e2", "#b91c1c") if v < 3 else \
                         ("#ffedd5", "#b45309") if v < 3.5 else \
                         ("#fef9c3", "#a16207") if v < 4.5 else \
                         ("#dcfce7", "#15803d") if v < 5.5 else \
                         ("#d1fae5", "#047857")
            return f"background-color: {bg}; color: {fg}; font-weight: 600"

        styler = res.style.format({"Среден успех": "{:.2f}"})
        styler = (styler.map if hasattr(styler, "map") else styler.applymap)(_color, subset=["Среден успех"])
        st.dataframe(styler, **STRETCH, hide_index=True)
        if mode == "Общо по ученик":
            st.bar_chart(res.set_index("Ученик")["Среден успех"], color="#6366f1")
        st.download_button("Изтегли като CSV", res.to_csv(index=False).encode("utf-8-sig"),
                           "uspeh.csv", "text/csv")

# ---------- Ученици ----------
with tab4:
    st.caption(f"Ученици в клас {cls}. Добавяйте, редактирайте или изтривайте.")
    ed = st.data_editor(st.session_state.students, num_rows="dynamic", **STRETCH,
                        key="students_editor",
                        column_config={"Клас": st.column_config.TextColumn("Клас", default=cls)})
    if st.button("Запази учениците"):
        ed = ed.dropna(subset=["Ученик"]).copy()
        ed["Клас"] = ed["Клас"].fillna(cls).replace("", cls)
        st.session_state.students = ed.reset_index(drop=True)
        persist()
        load_class(cls)  # презарежда, ако някой ученик е преместен в друг клас
        st.success("Запазено.")
        st.rerun()

# ======================= Плаващ чатбот =======================
with st.container(key="chat_fab"):
    if st.button("🤖", key="fab_btn", help="Отвори/затвори чатбота"):
        st.session_state.chat_open = not st.session_state.get("chat_open", False)
        st.rerun()

if st.session_state.get("chat_open"):
    with st.container(key="chat_panel"):
        h1, h2 = st.columns([5, 1])
        h1.markdown("**Асистент за оценки**")
        if h2.button("✕", key="close_chat"):
            st.session_state.chat_open = False
            st.rerun()
        msgs = st.container(height=320)
        q = st.chat_input("Попитайте за оценките...", key="chat_q")
        with msgs:
            for m in st.session_state.chat:
                with st.chat_message(m["role"], avatar="🤖" if m["role"] == "assistant" else "user"):
                    st.markdown(m["content"])
            if q:
                st.session_state.chat.append({"role": "user", "content": q})
                with st.chat_message("user"):
                    st.markdown(q)
                with st.chat_message("assistant", avatar="🤖"):
                    try:
                        ans = (try_random_grades(q, st.session_state.students, st.session_state.grades)
                               or try_add_students(q)
                               or try_add_grade(q, st.session_state.students, st.session_state.grades))
                        if ans:
                            pass
                        elif use_claude and api_key:
                            ans = claude_answer(q, st.session_state.grades, weighted, weights, api_key)
                        else:
                            ans = local_answer(q, st.session_state.grades, st.session_state.students,
                                               weighted, weights)
                    except Exception as e:
                        ans = f"Грешка: {e}"
                    st.markdown(ans)
                st.session_state.chat.append({"role": "assistant", "content": ans})

# ======================= Менюто се крие и излиза от ръба на екрана =======================
st.markdown("""
<style>
@media (hover: hover) {
  [data-testid="stSidebar"] {
    position: fixed !important; top: 0; bottom: 0; left: 0; right: auto;
    height: 100vh !important; width: 340px !important; min-width: 340px !important;
    z-index: 1000001; opacity: 0; box-shadow: none;
    transform: translateX(-104%) !important;
    transition: transform .45s cubic-bezier(.22,1,.36,1), opacity .35s ease, box-shadow .45s ease;
  }
  body.sb-right [data-testid="stSidebar"] {
    left: auto !important; right: 0 !important; transform: translateX(104%) !important;
  }
  body.sb-open [data-testid="stSidebar"] {
    transform: translateX(0) !important; opacity: 1; box-shadow: 0 0 45px rgba(0,0,0,.5);
  }
  [data-testid="stSidebarCollapseButton"], [data-testid="stExpandSidebarButton"],
  [data-testid="stSidebarCollapsedControl"] {display: none !important;}
  body::before, body::after {
    content: ""; position: fixed; top: 0; bottom: 0; width: 3px; z-index: 1000000;
    pointer-events: none; opacity: .4;
    background: var(--ac);
  }
  body::before {left: 0;} body::after {right: 0;}
}
</style>
""", unsafe_allow_html=True)

components.html("""
<script>
(function () {
  const win = window.parent, doc = win.document;
  if (win.__sbHoverInit) return;
  win.__sbHoverInit = true;
  const body = doc.body, EDGE = 18;
  let cur = null, hideT = null;

  function show(side) {
    if (cur === side) return;
    clearTimeout(hideT);
    if (cur && cur !== side) {            // от едната страна към другата
      hide();
      setTimeout(() => show(side), 420);
      return;
    }
    body.classList.remove('sb-left', 'sb-right');
    body.classList.add('sb-' + side);
    requestAnimationFrame(() => body.classList.add('sb-open'));
    cur = side;
  }
  function hide() { body.classList.remove('sb-open'); cur = null; }

  doc.addEventListener('mousemove', function (e) {
    const sb = doc.querySelector('[data-testid="stSidebar"]');
    const r = sb ? sb.getBoundingClientRect() : null;
    const overSb = cur && r && e.clientX >= r.left && e.clientX <= r.right &&
                   e.clientY >= r.top && e.clientY <= r.bottom;
    const overPopup = e.target && e.target.closest && e.target.closest('[data-baseweb="popover"]');
    if (e.clientX <= EDGE) { clearTimeout(hideT); show('left'); }
    else if (e.clientX >= win.innerWidth - EDGE) { clearTimeout(hideT); show('right'); }
    else if (overSb || overPopup) { clearTimeout(hideT); }
    else if (cur) { clearTimeout(hideT); hideT = setTimeout(hide, 250); }
  });
  doc.documentElement.addEventListener('mouseleave', hide);
})();
</script>
""", height=0)
