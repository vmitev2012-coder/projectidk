import hashlib
import hmac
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

DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
os.makedirs(DATA_DIR, exist_ok=True)

TYPES = ["Тест", "Проект", "Класна работа", "Контролна", "Домашна", "Устно изпитване", "Участие"]
DEFAULT_WEIGHTS = {"Тест": 2.0, "Проект": 2.0, "Класна работа": 3.0, "Контролна": 3.0,
                   "Домашна": 1.0, "Устно изпитване": 2.0, "Участие": 1.0}
GRADE_COLS = ["Ученик", "Предмет", "Тип", "Оценка", "Дата", "Бележка"]
STUDENT_COLS = ["Ученик", "Клас"]
GREETING = ("Здравейте! Питайте ме за средния успех на ученик или клас, "
            "или ми кажете да запиша оценка: „Добави 6 на Иван Петров по математика тест“.")

# ======================= Стилове =======================
st.markdown("""
<style>
.stApp {background: linear-gradient(135deg,#fff0f6 0%,#f3f0ff 45%,#e7f5ff 100%);}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#7048e8 0%,#4263eb 50%,#1c7ed6 100%);}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] span {color:#ffffff !important;}
[data-testid="stSidebar"] input {color:#262730 !important;}
.stButton > button, .stDownloadButton > button {border-radius: 12px; border: 2px solid #7950f2; font-weight: 600;}
.stButton > button[kind="primary"], [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(90deg,#ff6b6b,#ff922b); border: none; color: #fff;}
.stTabs [data-baseweb="tab-list"] {gap: 8px;}
.stTabs [data-baseweb="tab"] {background: #ffffffaa; border-radius: 12px 12px 0 0; padding: 8px 16px; font-weight: 600;}
.stTabs [data-baseweb="tab"]:nth-child(1) {border-top: 4px solid #ff6b6b;}
.stTabs [data-baseweb="tab"]:nth-child(2) {border-top: 4px solid #fcc419;}
.stTabs [data-baseweb="tab"]:nth-child(3) {border-top: 4px solid #51cf66;}
.stTabs [data-baseweb="tab"]:nth-child(4) {border-top: 4px solid #339af0;}
.stTabs [aria-selected="true"] {background: #ffffff;}
.banner {background: linear-gradient(90deg,#f03e3e,#f76707,#fab005,#40c057,#228be6,#7048e8);
    color: #fff; padding: 18px 26px; border-radius: 18px; font-size: 2rem; font-weight: 800;
    box-shadow: 0 6px 18px rgba(0,0,0,.18); margin-bottom: 14px;}
.cards {display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 18px;}
.card {flex: 1; min-width: 160px; color: #fff; padding: 14px 18px; border-radius: 16px; box-shadow: 0 4px 12px rgba(0,0,0,.15);}
.card .n {font-size: 2rem; font-weight: 800;} .card .t {opacity: .95;}
.st-key-chat_panel {position: fixed; bottom: 100px; right: 20px; width: 380px; max-width: 92vw;
    z-index: 999999; background: #ffffff; color: #262730; border: 3px solid #7950f2; border-radius: 18px;
    box-shadow: 0 8px 30px rgba(112,72,232,.45); padding: 12px 14px;}
.st-key-chat_panel::after {content: ""; position: absolute; bottom: -14px; right: 26px;
    border: 14px solid transparent; border-top-color: #7950f2; border-bottom: 0;}
.st-key-chat_fab {position: fixed; bottom: 20px; right: 20px; z-index: 1000000; width: 68px;}
.st-key-chat_fab button {width: 68px; height: 68px; border-radius: 50%; font-size: 2.2rem; padding: 0;
    background: linear-gradient(135deg,#7048e8,#339af0); border: 3px solid #fff;
    box-shadow: 0 6px 20px rgba(112,72,232,.6); animation: fabpulse 2.4s infinite;}
.st-key-chat_fab button:hover {transform: scale(1.1);}
@keyframes fabpulse {0% {box-shadow: 0 0 0 0 rgba(112,72,232,.55);}
    70% {box-shadow: 0 0 0 16px rgba(112,72,232,0);} 100% {box-shadow: 0 0 0 0 rgba(112,72,232,0);}}
</style>
""", unsafe_allow_html=True)

# ======================= Светла / тъмна тема =======================
LIGHT = {"theme.base": "light", "theme.backgroundColor": "#ffffff",
         "theme.secondaryBackgroundColor": "#f3f0ff", "theme.textColor": "#262730"}
DARK = {"theme.base": "dark", "theme.backgroundColor": "#0e1117",
        "theme.secondaryBackgroundColor": "#262730", "theme.textColor": "#fafafa"}

dark = st.session_state.get("dark_pref", False)
if st.session_state.get("_applied_dark", False) != dark:
    try:
        from streamlit import config as _cfg
        for _k, _v in (DARK if dark else LIGHT).items():
            _cfg.set_option(_k, _v)
    except Exception:
        pass
    st.session_state["_applied_dark"] = dark
    st.rerun()

if dark:
    st.markdown("""
<style>
.stApp {background: linear-gradient(135deg,#12121c 0%,#1a1630 50%,#0f1b2d 100%) !important;}
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp .stMarkdown, .stApp [data-testid="stCaptionContainer"] {color: #fafafa !important;}
.stTabs [data-baseweb="tab"] {background: #2a2a3d !important; color: #fafafa !important;}
.stTabs [aria-selected="true"] {background: #3d3d5c !important;}
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div,
.stApp [data-baseweb="input"] {background: #2a2a3d !important; color: #fafafa !important;}
.st-key-chat_panel {background: #1e1e2e !important; color: #fafafa !important;}
[data-testid="stExpander"] {background: #1e1e2e; border-radius: 10px;}
</style>
""", unsafe_allow_html=True)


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
    return f"✅ Записах **{grade:g}** на **{student}** по {subject} ({gtype}) за днес."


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
            lines.append(f"⚠️ Слаби оценки: {len(weak)} ({', '.join(weak['Тип'].astype(str) + ' ' + weak['Оценка'].astype(str))})")
        return "\n".join(lines)

    avg_df = averages(data, weighted, weights)
    if avg_df.empty:
        return f"Няма данни {scope}."

    if any(k in ql for k in ["слаб", "двойк", "рискъ", "проблем", "под 3"]):
        weak = avg_df[avg_df["Среден успех"] < 3.5].sort_values("Среден успех")
        if weak.empty:
            return "Няма ученици със среден успех под 3.50 👍"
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
.block-container {padding-top: 2.2rem !important; max-width: 1100px;}
.login-hero {text-align: center; margin: 0 auto 18px auto;}
.login-logo {width: 92px; height: 92px; margin: 0 auto 10px; border-radius: 26px;
    display: flex; align-items: center; justify-content: center; font-size: 3rem;
    background: linear-gradient(135deg,#f03e3e,#f76707,#fab005,#40c057,#228be6,#7048e8);
    box-shadow: 0 10px 28px rgba(112,72,232,.4);}
.login-title {font-size: 2.2rem; font-weight: 800; line-height: 1.2;
    background: linear-gradient(90deg,#7048e8,#228be6,#40c057);
    -webkit-background-clip: text; background-clip: text; color: transparent;}
.login-sub {opacity: .75; margin-top: 2px;}
.chips {display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; margin-top: 12px;}
.chip {padding: 5px 12px; border-radius: 999px; font-size: .85rem; font-weight: 600; color: #fff;}
.st-key-login_card {background: #ffffff; border-radius: 24px; padding: 24px 26px 12px;
    box-shadow: 0 14px 40px rgba(112,72,232,.22); border: 1px solid rgba(112,72,232,.18);}
.st-key-login_card [data-baseweb="tab-list"] {gap: 0; background: #f3f0ff; border-radius: 14px; padding: 4px;}
.st-key-login_card [data-baseweb="tab"] {flex: 1; justify-content: center; margin: 0;
    border-radius: 10px !important; border-top: none !important; background: transparent !important;}
.st-key-login_card [data-baseweb="tab"][aria-selected="true"] {
    background: #ffffff !important; box-shadow: 0 2px 8px rgba(0,0,0,.14);}
.st-key-login_card [data-baseweb="tab-highlight"], .st-key-login_card [data-baseweb="tab-border"] {display: none;}
.st-key-login_card [data-testid="stForm"] {border: none; padding: 8px 0 0;}
.st-key-login_card input {border-radius: 10px;}
.st-key-login_card .stButton > button, .st-key-login_card [data-testid="stFormSubmitButton"] button {
    height: 3rem; font-size: 1.05rem;}
</style>
"""
LOGIN_CSS_DARK = """
<style>
.st-key-login_card {background: #1e1e2e !important; border-color: rgba(151,117,250,.35) !important;}
.st-key-login_card [data-baseweb="tab-list"] {background: #2a2a3d !important;}
.st-key-login_card [data-baseweb="tab"][aria-selected="true"] {background: #3d3d5c !important;}
</style>
"""


def login_page():
    st.markdown(LOGIN_CSS + (LOGIN_CSS_DARK if dark else ""), unsafe_allow_html=True)
    st.markdown("""
<div class="login-hero">
  <div class="login-logo">📒</div>
  <div class="login-title">Дневник за оценки</div>
  <div class="login-sub">Влезте в профила си или създайте нов</div>
  <div class="chips">
    <span class="chip" style="background:#f03e3e">📝 Оценки</span>
    <span class="chip" style="background:#f08c00">📊 Успех</span>
    <span class="chip" style="background:#2f9e44">🎓 Класове</span>
    <span class="chip" style="background:#7048e8">🤖 Чатбот</span>
  </div>
</div>
""", unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 1.5, 1])
    with mid:
        with st.container(key="login_card"):
            t_in, t_up = st.tabs(["🔑 Вход", "📝 Регистрация"])
            with t_in:
                with st.form("login_form"):
                    u = st.text_input("Потребителско име", placeholder="напр. maria_i")
                    p = st.text_input("Парола", type="password", placeholder="Вашата парола")
                    if st.form_submit_button("Вход", type="primary", use_container_width=True):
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
                    if st.form_submit_button("Създай профил", type="primary", use_container_width=True):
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
    st.markdown('<div class="banner">🎓 Изберете клас</div>', unsafe_allow_html=True)
    st.markdown(f"### 👋 Здравейте, {st.session_state.user['name']}!")
    classes = all_classes()
    if classes:
        st.write("С кой клас ще работите сега?")
        cols = st.columns(min(len(classes), 4))
        for i, c in enumerate(classes):
            if cols[i % len(cols)].button(f"🎓 {c}", key=f"cls_{c}", use_container_width=True, type="primary"):
                st.session_state.active_class = c
                st.rerun()
    else:
        st.info("Все още нямате класове. Създайте първия си клас по-долу.")
    with st.form("new_class"):
        st.write("➕ **Нов клас**")
        new = st.text_input("Име на класа", placeholder="напр. 8 Б")
        if st.form_submit_button("Създай и влез"):
            if new.strip():
                st.session_state.active_class = new.strip()
                st.rerun()
            else:
                st.error("Въведете име на класа.")
    if st.button("🚪 Изход"):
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
    st.markdown(f"👤 **{st.session_state.user['name']}**  \n🎓 Клас: **{cls}**")
    c1, c2 = st.columns(2)
    if c1.button("🔄 Клас", use_container_width=True, help="Смени класа"):
        st.session_state.active_class = None
        st.session_state.pop("loaded_class", None)
        st.rerun()
    if c2.button("🚪 Изход", use_container_width=True):
        logout()
        st.rerun()
    st.divider()
    if st.button("💬 Чатбот" if not st.session_state.get("chat_open") else "✖ Затвори чатбота",
                 use_container_width=True, type="primary"):
        st.session_state.chat_open = not st.session_state.get("chat_open", False)
        st.rerun()
    st.toggle("🌙 Тъмна тема  /  ☀️ Светла", key="dark_w",
              value=st.session_state.get("dark_pref", False), on_change=_set_dark)
    st.divider()
    st.header("⚙️ Настройки")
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
    with st.expander("🎲 Демо данни"):
        st.caption(f"Заменя учениците и оценките на клас {cls} с 27 случайни ученика с добри оценки.")
        if st.button("Генерирай демо данни", use_container_width=True):
            _s, _g = make_demo(cls)
            st.session_state.students, st.session_state.grades = _s, _g
            persist()
            st.rerun()

# ======================= Заглавие и карти =======================
st.markdown(f'<div class="banner">📒 Дневник за оценки · клас {cls}</div>', unsafe_allow_html=True)
st.caption("💡 Преместете мишката до левия или десния ръб на екрана, за да се покаже менюто.")

_g = st.session_state.grades
_avg = averages(_g, weighted, weights)
_all = round(with_weights(_g, weights)["Оценка"].mean(), 2) if not _avg.empty else 0
_risk = int((_avg["Среден успех"] < 3.5).sum()) if not _avg.empty else 0
_top = int((_avg["Среден успех"] >= 5.5).sum()) if not _avg.empty else 0
st.markdown(f"""
<div class="cards">
  <div class="card" style="background:linear-gradient(135deg,#7048e8,#9775fa)"><div class="n">{len(st.session_state.students)}</div><div class="t">👩‍🎓 Ученици</div></div>
  <div class="card" style="background:linear-gradient(135deg,#1c7ed6,#4dabf7)"><div class="n">{len(_g)}</div><div class="t">📝 Оценки</div></div>
  <div class="card" style="background:linear-gradient(135deg,#2f9e44,#69db7c)"><div class="n">{_all:.2f}</div><div class="t">📊 Среден успех</div></div>
  <div class="card" style="background:linear-gradient(135deg,#f08c00,#ffd43b)"><div class="n">{_top}</div><div class="t">🌟 Отличници</div></div>
  <div class="card" style="background:linear-gradient(135deg,#e03131,#ff8787)"><div class="n">{_risk}</div><div class="t">⚠️ В риск (&lt;3.50)</div></div>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["➕ Нова оценка", "📋 Дневник", "📊 Успех", "👩‍🎓 Ученици"])

# ---------- Нова оценка ----------
with tab1:
    names = st.session_state.students["Ученик"].tolist()
    if not names:
        st.info("В този клас още няма ученици. Добавете ги в раздел „Ученици“.")
    else:
        mode_in = st.radio("Как да въведете?", ["✍️ Една оценка", "📝 Целия клас наведнъж"], horizontal=True)
        if mode_in == "✍️ Една оценка":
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
                    table, hide_index=True, use_container_width=True, disabled=["Ученик"],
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
            g[mask], num_rows="dynamic", use_container_width=True, key="grade_editor",
            column_config={
                "Тип": st.column_config.SelectboxColumn(options=TYPES),
                "Оценка": st.column_config.NumberColumn(min_value=2, max_value=6, step=0.5),
            })
        if st.button("💾 Запази промените"):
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
            if v < 3: c = "#ff8787"
            elif v < 3.5: c = "#ffa94d"
            elif v < 4.5: c = "#ffe066"
            elif v < 5.5: c = "#a9e34b"
            else: c = "#51cf66"
            return f"background-color: {c}; color: #1b1b1b; font-weight: 700"

        styler = res.style.format({"Среден успех": "{:.2f}"})
        styler = (styler.map if hasattr(styler, "map") else styler.applymap)(_color, subset=["Среден успех"])
        st.dataframe(styler, use_container_width=True, hide_index=True)
        if mode == "Общо по ученик":
            st.bar_chart(res.set_index("Ученик")["Среден успех"], color="#7950f2")
        st.download_button("⬇️ Изтегли като CSV", res.to_csv(index=False).encode("utf-8-sig"),
                           "uspeh.csv", "text/csv")

# ---------- Ученици ----------
with tab4:
    st.caption(f"Ученици в клас {cls}. Добавяйте, редактирайте или изтривайте.")
    ed = st.data_editor(st.session_state.students, num_rows="dynamic", use_container_width=True,
                        key="students_editor",
                        column_config={"Клас": st.column_config.TextColumn("Клас", default=cls)})
    if st.button("💾 Запази учениците"):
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
        h1.markdown("**🤖 Асистент за оценки**")
        if h2.button("✖", key="close_chat"):
            st.session_state.chat_open = False
            st.rerun()
        msgs = st.container(height=320)
        q = st.chat_input("Попитайте за оценките...", key="chat_q")
        with msgs:
            for m in st.session_state.chat:
                with st.chat_message(m["role"], avatar="🤖" if m["role"] == "assistant" else "🧑‍🏫"):
                    st.markdown(m["content"])
            if q:
                st.session_state.chat.append({"role": "user", "content": q})
                with st.chat_message("user", avatar="🧑‍🏫"):
                    st.markdown(q)
                with st.chat_message("assistant", avatar="🤖"):
                    try:
                        ans = try_add_grade(q, st.session_state.students, st.session_state.grades)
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
    content: ""; position: fixed; top: 0; bottom: 0; width: 5px; z-index: 1000000;
    pointer-events: none; opacity: .6;
    background: linear-gradient(180deg,#7048e8,#339af0,#51cf66);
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
