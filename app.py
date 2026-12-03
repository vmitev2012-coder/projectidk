
import os
from datetime import date

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Дневник за оценки", page_icon="📒", layout="wide")

DATA_DIR = "data"
STUDENTS_FILE = os.path.join(DATA_DIR, "students.csv")
GRADES_FILE = os.path.join(DATA_DIR, "grades.csv")
os.makedirs(DATA_DIR, exist_ok=True)

TYPES = ["Тест", "Проект", "Класна работа", "Контролна", "Домашна", "Устно изпитване", "Участие"]
DEFAULT_WEIGHTS = {"Тест": 2.0, "Проект": 2.0, "Класна работа": 3.0, "Контролна": 3.0,
                   "Домашна": 1.0, "Устно изпитване": 2.0, "Участие": 1.0}
GRADE_COLS = ["Ученик", "Предмет", "Тип", "Оценка", "Дата", "Бележка"]
STUDENT_COLS = ["Ученик", "Клас"]


# ---------- Данни ----------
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


if "students" not in st.session_state:
    st.session_state.students = load(STUDENTS_FILE, STUDENT_COLS)
if "grades" not in st.session_state:
    st.session_state.grades = load(GRADES_FILE, GRADE_COLS)
if "chat" not in st.session_state:
    st.session_state.chat = [{"role": "assistant",
                              "content": "Здравейте! Питайте ме за средния успех на ученик или клас, "
                                         "слаби оценки, проекти, тестове и др."}]


# ---------- Изчисления ----------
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


# ---------- Чатбот (локален, без външен API) ----------
def find_student(q, students):
    q = q.lower()
    for name in students["Ученик"].astype(str):
        if name.lower() in q:
            return name
    for name in students["Ученик"].astype(str):  # само по малко име
        if name.split()[0].lower() in q:
            return name
    return None


def local_answer(q, grades, students, weighted, weights):
    ql = q.lower()
    if grades.empty:
        return "Все още няма въведени оценки."
    student = find_student(q, students)
    gtype = next((t for t in TYPES if t.lower()[:-1] in ql), None)  # "проект", "тест", ...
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

    if any(k in ql for k in ["клас", "всички", "общ"]) and not gtype:
        pass  # пада към общата справка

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


# ---------- Странична лента ----------
with st.sidebar:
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

st.title("📒 Дневник за оценки")
tab1, tab2, tab3, tab4, tab5 = st.tabs(["➕ Нова оценка", "📋 Дневник", "📊 Успех", "👩‍🎓 Ученици", "🤖 Чатбот"])

# ---------- Нова оценка ----------
with tab1:
    students = st.session_state.students
    if students.empty:
        st.info("Първо добавете ученици в раздел „Ученици“.")
    else:
        classes = sorted(students["Клас"].astype(str).unique())
        cls = st.selectbox("Клас", classes)
        names = students[students["Клас"].astype(str) == cls]["Ученик"].tolist()
        with st.form("add_grade", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            student = c1.selectbox("Ученик", names)
            subject = c2.text_input("Предмет", value=st.session_state.get("last_subject", ""))
            gtype = c3.selectbox("Вид оценка", TYPES)
            c4, c5 = st.columns(2)
            grade = c4.number_input("Оценка", 2.0, 6.0, 5.0, 0.5)
            gdate = c5.date_input("Дата", date.today())
            note = st.text_input("Бележка (по желание)", placeholder="напр. Проект „Растения“")
            if st.form_submit_button("Запиши оценката", type="primary"):
                if not subject.strip():
                    st.error("Въведете предмет.")
                else:
                    st.session_state.last_subject = subject.strip()
                    new = pd.DataFrame([[student, subject.strip(), gtype, grade, str(gdate), note]],
                                       columns=GRADE_COLS)
                    st.session_state.grades = pd.concat([st.session_state.grades, new], ignore_index=True)
                    save(st.session_state.grades, GRADES_FILE)
                    st.success(f"Записана оценка {grade:g} ({gtype}) за {student}.")

# ---------- Дневник ----------
with st.expander("", expanded=False):
    pass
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
            save(st.session_state.grades, GRADES_FILE)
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
        st.dataframe(res, use_container_width=True, hide_index=True)
        if mode == "Общо по ученик":
            st.bar_chart(res.set_index("Ученик")["Среден успех"])
        st.download_button("⬇️ Изтегли като CSV", res.to_csv(index=False).encode("utf-8-sig"),
                           "uspeh.csv", "text/csv")

# ---------- Ученици ----------
with tab4:
    st.caption("Добавяйте, редактирайте или изтривайте ученици.")
    ed = st.data_editor(st.session_state.students, num_rows="dynamic", use_container_width=True,
                        key="students_editor")
    if st.button("💾 Запази учениците"):
        st.session_state.students = ed.dropna(subset=["Ученик"]).reset_index(drop=True)
        save(st.session_state.students, STUDENTS_FILE)
        st.success("Запазено.")
        st.rerun()

# ---------- Чатбот ----------
with tab5:
    st.caption("Примери: „Среден успех на Иван Петров“ · „Кои са слабите ученици?“ · "
               "„Най-добрите по математика“ · „Как се справя Мария с проектите?“")
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    if q := st.chat_input("Задайте въпрос за оценките..."):
        st.session_state.chat.append({"role": "user", "content": q})
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            try:
                if use_claude and api_key:
                    ans = claude_answer(q, st.session_state.grades, weighted, weights, api_key)
                else:
                    ans = local_answer(q, st.session_state.grades, st.session_state.students,
                                       weighted, weights)
            except Exception as e:
                ans = f"Грешка: {e}"
            st.markdown(ans)
        st.session_state.chat.append({"role": "assistant", "content": ans})
