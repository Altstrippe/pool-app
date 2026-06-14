import streamlit as st
import psycopg2
import psycopg2.extras
import pandas as pd
from datetime import datetime

# --- NAVIGATION & PREMIUM-DESIGN (NUR BRANDING AUSBLENDEN) ---
st.set_page_config(page_title="Bio-Pool Manager", layout="wide")

hide_style = """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    [data-testid="stAppDeployButton"] {display: none;}
    [data-testid="stHeaderDecoration"] {display: none;}
    </style>
"""
st.markdown(hide_style, unsafe_allow_html=True)

# --- DATENBANK INITIALISIERUNG (NEON CLOUD) ---
def get_db_connection():
    return psycopg2.connect(st.secrets["DATABASE_URL"])

@st.cache_resource
def init_db_once():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS devices (
                    id SERIAL PRIMARY KEY,
                    type TEXT, 
                    name TEXT,
                    start_date TEXT,
                    initial_value REAL,
                    is_active INTEGER DEFAULT 1)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS readings (
                    id SERIAL PRIMARY KEY,
                    date TEXT,
                    device_id INTEGER,
                    value REAL, 
                    FOREIGN KEY(device_id) REFERENCES devices(id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS activities (
                    id SERIAL PRIMARY KEY,
                    date TEXT,
                    category TEXT,
                    activity TEXT,
                    details TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS water_values (
                    id SERIAL PRIMARY KEY,
                    date TEXT,
                    device TEXT,
                    ph REAL,
                    phosphate REAL,
                    alkalinity REAL,
                    tds REAL,
                    ec REAL,
                    salt REAL,
                    temp REAL)''')
    
    # AUTOMATISCHE MIGRATION: Fügt die Härte-Spalte hinzu, falls sie noch fehlt
    try:
        c.execute("ALTER TABLE water_values ADD COLUMN IF NOT EXISTS hardness REAL DEFAULT 0.0;")
    except:
        pass
        
    conn.commit()
    
    c.execute("SELECT COUNT(*) FROM devices")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO devices (type, name, start_date, initial_value, is_active) VALUES ('robby', 'Robby Standard', %s, 0, 1)", (datetime.now().strftime("%Y-%m-%d"),))
        c.execute("INSERT INTO devices (type, name, start_date, initial_value, is_active) VALUES ('water_meter', 'Wasseruhr Haupt', %s, 0, 1)", (datetime.now().strftime("%Y-%m-%d"),))
        conn.commit()
    c.close()
    conn.close()
    return True

try:
    init_db_once()
except Exception as e:
    st.error(f"Fehler bei der Datenbank-Verbindung. Details: {e}")

# --- HILFSFUNKTIONEN ---
def str_to_seconds(t_str):
    try:
        parts = list(map(int, t_str.split(':')))
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
    except:
        return 0
    return 0

def seconds_to_str(secs):
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def calculate_days_ago(date_str):
    try:
        clean_date = pd.to_datetime(date_str).date()
        return (datetime.now().date() - clean_date).days
    except:
        return "Unbekannt"

def get_latest_water_value(column, conn):
    query = f"SELECT {column} FROM water_values WHERE {column} > 0 ORDER BY date DESC LIMIT 1"
    df = pd.read_sql_query(query, conn)
    return df[column].values[0] if not df.empty else 0.0

# --- SEITENMENÜ ---
st.sidebar.title("🏊 Bio-Pool Manager")
page = st.sidebar.radio("Navigation", ["📊 Dashboard", "📝 Eingabe Tätigkeiten", "🧪 Wasserwerte", "⚙️ Geräte-Manager"])

# --- SEITE 1: DASHBOARD ---
if page == "📊 Dashboard":
    st.title("📊 Pool-Dashboard")
    st.subheader(f"Heute ist der {datetime.now().strftime('%d.%m.%Y')}")
    st.markdown("---")
    
    conn = get_db_connection()
    
    # 1. Globale Robby & Wasser Berechnungen für die Kacheln
    df_robby_devices = pd.read_sql_query("SELECT * FROM devices WHERE type='robby'", conn)
    df_robby_readings = pd.read_sql_query("SELECT r.*, d.initial_value FROM readings r JOIN devices d ON r.device_id = d.id WHERE d.type='robby'", conn)
    
    total_robby_secs = 0
    year_robby_secs = 0
    month_robby_secs = 0
    current_year = str(datetime.now().year)
    current_month = datetime.now().strftime("%Y-%m")
    
    for dev_id in df_robby_devices['id']:
        dev_readings = df_robby_readings[df_robby_readings['device_id'] == dev_id]
        if not dev_readings.empty:
            max_val = dev_readings['value'].max()
            init_val = df_robby_devices[df_robby_devices['id'] == dev_id]['initial_value'].values[0]
            total_robby_secs += (max_val - init_val)
            
            dev_readings['date'] = pd.to_datetime(dev_readings['date'])
            year_readings = dev_readings[dev_readings['date'].dt.strftime('%Y') == current_year]
            month_readings = dev_readings[dev_readings['date'].dt.strftime('%Y-%m') == current_month]
            
            if not year_readings.empty:
                year_robby_secs += (year_readings['value'].max() - year_readings['value'].min())
            if not month_readings.empty:
                month_robby_secs += (month_readings['value'].max() - month_readings['value'].min())

    df_water_devices = pd.read_sql_query("SELECT * FROM devices WHERE type='water_meter'", conn)
    df_water_readings = pd.read_sql_query("SELECT r.*, d.initial_value FROM readings r JOIN devices d ON r.device_id = d.id WHERE d.type='water_meter'", conn)
    
    total_water = 0
    year_water = 0
    month_water = 0
    
    for dev_id in df_water_devices['id']:
        dev_readings = df_water_readings[df_water_readings['device_id'] == dev_id]
        if not dev_readings.empty:
            max_val = dev_readings['value'].max()
            init_val = df_water_devices[df_water_devices['id'] == dev_id]['initial_value'].values[0]
            total_water += (max_val - init_val)
            
            dev_readings['date'] = pd.to_datetime(dev_readings['date'])
            year_readings = dev_readings[dev_readings['date'].dt.strftime('%Y') == current_year]
            month_readings = dev_readings[dev_readings['date'].dt.strftime('%Y-%m') == current_month]
            
            if not year_readings.empty:
                year_water += (year_readings['value'].max() - year_readings['value'].min())
            if not month_readings.empty:
                month_water += (month_readings['value'].max() - month_readings['value'].min())

    # KACHELN ANZEIGEN
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 🤖 Robby Laufzeiten")
        st.metric("Gesamt (alle Geräte)", seconds_to_str(total_robby_secs))
        st.metric("Aktuelles Jahr", seconds_to_str(year_robby_secs))
        st.metric("Aktueller Monat", seconds_to_str(month_robby_secs))
    with col2:
        st.markdown("### 💧 Wasserverbrauch")
        st.metric("Gesamt (alle Uhren)", f"{total_water:.2f} m³")
        st.metric("Aktuelles Jahr", f"{year_water:.2f} m³")
        st.metric("Aktueller Monat", f"{month_water:.2f} m³")

    st.markdown("---")
    
    # --- DETAIL-BLÖCKE MIT KLICK-EXPANDER ---
    st.markdown("### 🔍 Letzte Ereignisse & Historie")
    
    # 1. Letzte Wartungsarbeit am Robby
    df_maint_all = pd.read_sql_query("SELECT date, activity, details FROM activities WHERE category='Robby Wartung' ORDER BY date DESC", conn)
    if not df_maint_all.empty:
        last_maint_date = df_maint_all['date'].values[0]
        
        # Laufzeit seit letzter Wartung berechnen
        active_robby_id = pd.read_sql_query("SELECT id FROM devices WHERE type='robby' AND is_active=1", conn)
        runtime_since = "Keine Daten"
        if not active_robby_id.empty:
            r_id = int(active_robby_id['id'].values[0])
            max_read = pd.read_sql_query(f"SELECT max(value) as val FROM readings WHERE device_id={r_id}", conn)['val'].values[0]
            maint_read = pd.read_sql_query(f"SELECT value FROM readings WHERE device_id={r_id} AND date='{last_maint_date}' LIMIT 1", conn)
            if max_read is not None and not maint_read.empty and maint_read['value'].values[0] is not None:
                runtime_since = seconds_to_str(max_read - maint_read['value'].values[0])
        
        with st.expander(f"🛠️ **Letzte Robby-Wartung:** {df_maint_all['activity'].values[0]} am {last_maint_date[:10]} (Seitdem gelaufen: {runtime_since})"):
            st.dataframe(df_maint_all, use_container_width=True)
    else:
        st.info("Noch keine Robby-Wartungen dokumentiert.")

    # 2. Letzter Robby-Einsatz (Tätigkeit)
    df_ops_all = pd.read_sql_query("SELECT date, activity, details FROM activities WHERE category='Pool' AND activity LIKE 'Robby:%' ORDER BY date DESC", conn)
    if not df_ops_all.empty:
        last_op_date = df_ops_all['date'].values[0]
        days_ago = calculate_days_ago(last_op_date[:10])
        with st.expander(f"🤖 **Letzter Robby-Einsatz:** {df_ops_all['activity'].values[0]} (Vor {days_ago} Tagen)"):
            st.dataframe(df_ops_all, use_container_width=True)
    else:
        st.info("Noch keine Robby-Einsätze dokumentiert.")

    # 3. Letzte Filterspülung
    df_filter_all = pd.read_sql_query("SELECT date, details FROM activities WHERE activity='Filterspülung' ORDER BY date DESC", conn)
    if not df_filter_all.empty:
        last_f_date = df_filter_all['date'].values[0]
        f_days = calculate_days_ago(last_f_date[:10])
        with st.expander(f"🧼 **Letzte Filterspülung:** Am {last_f_date[:10]} (Vor {f_days} Tagen)"):
            st.dataframe(df_filter_all, use_container_width=True)
    else:
        st.info("Noch keine Filterspülung dokumentiert.")

    # 4. Letzter Phosless-Wechsel
    df_phos_all = pd.read_sql_query("SELECT date, details FROM activities WHERE activity='Wechsel Oase AquaActiv PhosLess' ORDER BY date DESC", conn)
    if not df_phos_all.empty:
        last_p_date = df_phos_all['date'].values[0]
        p_days = calculate_days_ago(last_p_date[:10])
        with st.expander(f"🍂 **Letzter PhosLess-Wechsel:** Am {last_p_date[:10]} (Vor {p_days} Tagen)"):
            st.dataframe(df_phos_all, use_container_width=True)
    else:
        st.info("Noch keine PhosLess-Wechsel dokumentiert.")

    st.markdown("---")
    
    # ZULETZT AUSGEFÜHRTE ARBEITEN (ALLGEMEIN)
    st.markdown("### 🗓️ Zuletzt ausgeführte Arbeiten (Allgemein)")
    df_acts = pd.read_sql_query("SELECT date, category, activity, details FROM activities ORDER BY date DESC LIMIT 5", conn)
    if not df_acts.empty:
        df_acts['Tage her'] = (pd.to_datetime(datetime.now().date()) - pd.to_datetime(df_acts['date'].str[:10])).dt.days
        st.dataframe(df_acts, use_container_width=True)
    else:
        st.info("Noch keine Tätigkeiten erfasst.")

    st.markdown("---")
    
    # FUSIONIERTE WASSERWERTE ANZEIGEN
    st.markdown("### 🧪 Letzte gemessene Wasserwerte (Geräteübergreifend)")
    df_any_water = pd.read_sql_query("SELECT date FROM water_values ORDER BY date DESC LIMIT 1", conn)
    if not df_any_water.empty:
        st.write(f"Letzte Aktivität am Messbecken: **{df_any_water['date'].values[0]}**")
        w_cols = st.columns(6)
        w_cols[0].metric("pH-Wert", get_latest_water_value("ph", conn))
        w_cols[1].metric("Phosphat (PO4)", f"{get_latest_water_value('phosphate', conn)} mg/l")
        w_cols[2].metric("Leitwert (EC)", f"{get_latest_water_value('ec', conn)} µS/cm")
        w_cols[3].metric("TDS (Filterwert)", f"{get_latest_water_value('tds', conn)} ppm")
        w_cols[4].metric("Wasserhärte", f"{get_latest_water_value('hardness', conn)} °dH")
        w_cols[5].metric("Temperatur", f"{get_latest_water_value('temp', conn)} °C")
    else:
        st.info("Noch keine Wasserwerte erfasst.")
        
    # --- CSV EXPORT BEREICH ---
    st.markdown("---")
    st.markdown("### 📥 Daten-Export (CSV)")
    exp_col1, exp_col2, exp_col3 = st.columns(3)
    
    df_exp_act = pd.read_sql_query("SELECT * FROM activities ORDER BY date DESC", conn)
    df_exp_read = pd.read_sql_query("SELECT * FROM readings ORDER BY date DESC", conn)
    df_exp_wat = pd.read_sql_query("SELECT * FROM water_values ORDER BY date DESC", conn)
    
    with exp_col1:
        st.download_button("📋 Alle Tätigkeiten herunterladen", data=df_exp_act.to_csv(index=False).encode('utf-8'), file_name='pool_taetigkeiten.csv', mime='text/csv', use_container_width=True)
    with exp_col2:
        st.download_button("🔢 Alle Zählerstände herunterladen", data=df_exp_read.to_csv(index=False).encode('utf-8'), file_name='pool_zaehlerstaende.csv', mime='text/csv', use_container_width=True)
    with exp_col3:
        st.download_button("🧪 Alle Wasserwerte herunterladen", data=df_exp_wat.to_csv(index=False).encode('utf-8'), file_name='pool_wasserwerte.csv', mime='text/csv', use_container_width=True)

    conn.close()

# --- SEITE 2: EINGABE TÄTIGKEITEN ---
elif page == "📝 Eingabe Tätigkeiten":
    st.title("📝 Tätigkeiten & Zählerstände erfassen")
    
    date_part = st.date_input("Datum", datetime.now().date())
    time_part = st.time_input("Uhrzeit", datetime.now().time())
    datetime_input = f"{date_part.strftime('%Y-%m-%d')} {time_part.strftime('%H:%M:%S')}"
    
    category = st.selectbox("Bereich", ["Technikraum", "Pool", "🤖 Robby Wartung", "Sonstiges"])
    
    conn = get_db_connection()
    
    if category == "Technikraum":
        act_type = st.selectbox("Tätigkeit", ["Filterspülung", "Ablesung Wasseruhr", "Sichtkontrolle", "Sonstige Wartung"])
        if act_type == "Ablesung Wasseruhr":
            active_meter = pd.read_sql_query("SELECT id, name FROM devices WHERE type='water_meter' AND is_active=1", conn)
            if not active_meter.empty:
                st.info(f"Aktive Wasseruhr: {active_meter['name'].values[0]}")
                meter_val = st.number_input("Aktueller Zählerstand (m³)", min_value=0.0, step=0.1)
                if st.button("Zählerstand speichern"):
                    c = conn.cursor()
                    c.execute("INSERT INTO readings (date, device_id, value) VALUES (%s, %s, %s)", (datetime_input, int(active_meter['id'].values[0]), meter_val))
                    c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", (datetime_input, category, act_type, f"Zählerstand: {meter_val} m³"))
                    conn.commit()
                    st.success("Erfolgreich gespeichert!")
            else:
                st.error("Keine aktive Wasseruhr im System definiert!")
        else:
            details = st.text_input("Bemerkung / Details")
            if st.button("Aktivität speichern"):
                c = conn.cursor()
                c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", (datetime_input, category, act_type, details))
                conn.commit()
                st.success("Aktivität gespeichert!")

    elif category == "Pool":
        act_type = st.selectbox("Tätigkeit", ["Einsatz Robby", "Überlauf manuell", "Wechsel Oase AquaActiv PhosLess"])
        if act_type == "Einsatz Robby":
            active_robby = pd.read_sql_query("SELECT id, name FROM devices WHERE type='robby' AND is_active=1", conn)
            if not active_robby.empty:
                st.info(f"Aktiver Roboter: {active_robby['name'].values[0]}")
                modus = st.radio("Reinigungsprogramm / Aktion", ["Wand", "Boden", "Wand und Boden", "Treppe", "Inbetriebnahme / Saisonstart"])
                
                if modus != "Inbetriebnahme / Saisonstart":
                    anzahl = st.number_input("Anzahl der Durchgänge", min_value=1, value=1)
                
                robby_time_str = st.text_input("Robby-Zählerstand (Format hhh:mm:ss)", "000:00:00")
                
                if st.button("Robby-Daten speichern"):
                    secs = str_to_seconds(robby_time_str)
                    c = conn.cursor()
                    c.execute("INSERT INTO readings (date, device_id, value) VALUES (%s, %s, %s)", (datetime_input, int(active_robby['id'].values[0]), secs))
                    
                    if modus == "Inbetriebnahme / Saisonstart":
                        details_text = f"Inbetriebnahme-Zählerstand gesetzt auf: {robby_time_str}"
                    else:
                        details_text = f"{anzahl}x durchgeführt. Interner Stand: {robby_time_str}"
                        
                    c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", (datetime_input, category, f"Robby: {modus}", details_text))
                    conn.commit()
                    st.success("Robby-Daten erfolgreich gespeichert!")
            else:
                st.error("Kein aktiver Robby im System definiert!")
        elif act_type == "Wechsel Oase AquaActiv PhosLess":
            anzahl_phos = st.number_input("Anzahl gewechselt", min_value=1, value=1)
            if st.button("Wechsel speichern"):
                c = conn.cursor()
                c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", (datetime_input, category, act_type, f"{anzahl_phos} Stück getauscht"))
                conn.commit()
                st.success("Wechsel dokumentiert!")
        else:
            details = st.text_input("Details (z.B. Dauer in Minuten)")
            if st.button("Speichern"):
                c = conn.cursor()
                c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", (datetime_input, category, act_type, details))
                conn.commit()
                st.success("Gespeichert!")

    elif category == "🤖 Robby Wartung":
        active_robby = pd.read_sql_query("SELECT id, name FROM devices WHERE type='robby' AND is_active=1", conn)
        if not active_robby.empty:
            st.info(f"Aktiver Roboter: {active_robby['name'].values[0]}")
            
            wartung_typ = st.selectbox("Art der Wartungsarbeit", [
                "Wechsel Ansaugteller mit neuer Bürste",
                "Wechsel Filterscheibe 110 µm",
                "Wechsel Filterscheibe 45 µm",
                "Einschicken zum Kundendienst",
                "Freie Eingabe"
            ])
            
            if wartung_typ == "Freie Eingabe":
                wartung_typ = st.text_input("Eigene Beschreibung der Wartung")
                
            robby_maint_time_str = st.text_input("Aktueller Robby-Zählerstand bei Wartung (Format hhh:mm:ss)", "000:00:00")
            
            if st.button("Wartungsarbeit speichern"):
                secs = str_to_seconds(robby_maint_time_str)
                c = conn.cursor()
                c.execute("INSERT INTO readings (date, device_id, value) VALUES (%s, %s, %s)", (datetime_input, int(active_robby['id'].values[0]), secs))
                c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, %s, %s)", 
                          (datetime_input, "Robby Wartung", wartung_typ, f"Bei Zählerstand: {robby_maint_time_str}"))
                conn.commit()
                st.success(f"Wartung '{wartung_typ}' erfolgreich dokumentiert!")
        else:
            st.error("Kein aktiver Robby im System definiert!")

    elif category == "Sonstiges":
        free_text = st.text_area("Freie Eingabe / Notiz")
        if st.button("Notiz speichern"):
            c = conn.cursor()
            c.execute("INSERT INTO activities (date, category, activity, details) VALUES (%s, %s, 'Freie Eingabe', %s)", (datetime_input, "Sonstiges", free_text))
            conn.commit()
            st.success("Notiz gespeichert!")
            
    conn.close()

# --- SEITE 3: WASSERWERTE ---
elif page == "🧪 Wasserwerte":
    st.title("🧪 Wasserwerte erfassen")
    date_input = st.date_input("Messdatum", datetime.now().date()).strftime("%Y-%m-%d")
    device = st.radio("Messgerät", ["PoolLab 2.0", "Homcoice PH Messgerät 5 in 1"])
    ph = st.number_input("pH-Wert", min_value=0.0, max_value=14.0, value=7.4, step=0.1)
    
    phosphate, alkalinity, tds, ec, salt, temp, hardness = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    if device == "PoolLab 2.0":
        phosphate = st.number_input("Phosphat (PO4) in mg/l", min_value=0.0, max_value=10.0, step=0.01)
        alkalinity = st.number_input("Alkalinität (TA) in mg/l", min_value=0.0, max_value=300.0, step=1.0)
        hardness = st.number_input("Wasserhärte (Gesamthärte °dH)", min_value=0.0, max_value=50.0, step=0.1)
    elif device == "Homcoice PH Messgerät 5 in 1":
        tds = st.number_input("TDS (ppm)", min_value=0.0, step=10.0)
        ec = st.number_input("EC (Leitwert in µS/cm)", min_value=0.0, step=10.0)
        salt = st.number_input("SALT (Salzgehalt %)", min_value=0.0, max_value=5.0, step=0.01)
        temp = st.number_input("Temperatur (°C)", min_value=0.0, max_value=40.0, value=22.0, step=0.1)

    if st.button("Wasserwerte speichern"):
        conn = get_db_connection()
        c = conn.cursor()
        c.execute('''INSERT INTO water_values (date, device, ph, phosphate, alkalinity, tds, ec, salt, temp, hardness) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)''', 
                  (date_input, device, ph, phosphate, alkalinity, tds, ec, salt, temp, hardness))
        conn.commit()
        conn.close()
        st.success("Wasserwerte erfolgreich eingetragen!")

# --- SEITE 4: GERÄTE-MANAGER ---
elif page == "⚙️ Geräte-Manager":
    st.title("⚙️ Geräte-Verwaltung")
    conn = get_db_connection()
    
    st.subheader("Neues Gerät hinzufügen")
    dev_type = st.selectbox("Gerätetyp", [("Robby", "robby"), ("Wasseruhr", "water_meter")], format_func=lambda x: x[0])
    dev_name = st.text_input("Name/Modell des Geräts")
    init_val = st.number_input("Start-Zählerstand", min_value=0.0, value=0.0)
    
    if st.button("Gerät aktivieren"):
        if dev_name:
            c = conn.cursor()
            c.execute("UPDATE devices SET is_active=0 WHERE type=%s", (dev_type[1],))
            c.execute("INSERT INTO devices (type, name, start_date, initial_value, is_active) VALUES (%s, %s, %s, %s, 1)",
                      (dev_type[1], dev_name, datetime.now().strftime("%Y-%m-%d"), init_val))
            conn.commit()
            st.success(f"Das Gerät '{dev_name}' wurde registriert.")
        else:
            st.error("Bitte gib einen Namen ein.")
            
    st.markdown("---")
    df_all_devices = pd.read_sql_query("SELECT id, type, name, start_date, initial_value, is_active FROM devices", conn)
    st.dataframe(df_all_devices, use_container_width=True)
    conn.close()
