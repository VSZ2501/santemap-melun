import streamlit as st
import pandas as pd
import folium
import requests
from streamlit_folium import st_folium

st.set_page_config(page_title="SantéMap – Melun Val de Seine", page_icon="🏥", layout="wide")
st.markdown("""
<style>
    .main-title { font-size:2.2rem; font-weight:800; color:#1a56db; margin-bottom:0; }
    .subtitle   { color:#6b7280; margin-top:0; font-size:1rem; }
</style>
""", unsafe_allow_html=True)

API_BASE = (
    "https://data.melunvaldeseine.fr/api/explore/v2.1/catalog/datasets"
    "/annuaire-sante-liste-localisation-et-tarifs-des-professionnels-de-sante/records"
)

# Noms réels de l'API → noms utilisés dans l'app
RENAME = {
    "nom":                                       "Nom du professionnel",
    "adresse":                                   "Adresse",
    "libelle_profession":                        "Profession",
    "commune":                                   "Commune",
    "coordonnees":                               "Coordonnées",
    "column_10":                                 "Numéro de téléphone",
    "column_14":                                 "Convention et CAS",
    "tarif_1":                                   "Tarif S1",
    "tarif_2":                                   "Tarif S2",
    "tarif_base_de_remboursement_securite_sociale": "Base de remboursement",
    "libelle":                                   "Acte technique réalisé",
    "code":                                      "Code CCAM",
    "type_dacte_realise":                        "Type d'acte",
    "nom_acte":                                  "Famille acte",
}

@st.cache_data(ttl=3600, show_spinner=False)
def load_data_from_api():
    all_records = []
    limit = 100
    offset = 0

    r = requests.get(API_BASE, params={"limit": 1}, timeout=15)
    r.raise_for_status()
    total = r.json().get("total_count", 0)

    bar = st.progress(0, text="⏳ Chargement des données depuis l'API…")
    while offset < total:
        r = requests.get(API_BASE, params={"limit": limit, "offset": offset}, timeout=30)
        r.raise_for_status()
        batch = r.json().get("results", [])
        if not batch:
            break
        all_records.extend(batch)
        offset += limit
        bar.progress(min(offset / total, 1.0), text=f"⏳ {min(offset, total)}/{total}")
    bar.empty()

    df = pd.DataFrame(all_records)
    df = df.rename(columns={k: v for k, v in RENAME.items() if k in df.columns})

    # Coordonnées → lat / lon
    if "Coordonnées" in df.columns:
        df["lat"] = df["Coordonnées"].apply(lambda v: v.get("lat") if isinstance(v, dict) else None)
        df["lon"] = df["Coordonnées"].apply(lambda v: v.get("lon") if isinstance(v, dict) else None)
    else:
        df["lat"] = df["lon"] = None

    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")

    for col in ["Tarif S1", "Tarif S2", "Base de remboursement"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Secteur 1
    if "Convention et CAS" in df.columns:
        df["secteur1"] = df["Convention et CAS"].str.contains("Secteur 1", na=False)
    else:
        df["secteur1"] = False

    # Reste à charge
    if "Tarif S1" in df.columns and "Base de remboursement" in df.columns:
        df["reste_a_charge"] = df["Tarif S1"] - df["Base de remboursement"]
    else:
        df["reste_a_charge"] = float("nan")

    return df

try:
    df = load_data_from_api()
except Exception as e:
    st.error(f"❌ Impossible de joindre l'API : {e}")
    st.stop()

# DataFrame 1 ligne = 1 professionnel à 1 adresse
@st.cache_data
def get_pros(df):
    gcols = [c for c in ["Nom du professionnel", "Adresse", "Profession", "Commune",
                          "Convention et CAS", "Numéro de téléphone", "secteur1", "lat", "lon"]
             if c in df.columns]
    agg = {}
    if "Code CCAM"            in df.columns: agg["nb_actes"]           = ("Code CCAM", "count")
    if "Tarif S1"             in df.columns: agg["tarif_moyen_s1"]     = ("Tarif S1", "mean")
    if "Tarif S2"             in df.columns: agg["tarif_moyen_s2"]     = ("Tarif S2", "mean")
    if "Base de remboursement"in df.columns: agg["base_remb_moy"]      = ("Base de remboursement", "mean")
    if "reste_a_charge"       in df.columns: agg["reste_a_charge_moy"] = ("reste_a_charge", "mean")
    return df.groupby(gcols).agg(**agg).reset_index()

pros = get_pros(df)

# ── Navigation ──────────────────────────────────────────────────────
st.sidebar.image("https://upload.wikimedia.org/wikipedia/commons/thumb/1/17/Emblem-medicine.svg/200px-Emblem-medicine.svg.png", width=60)
st.sidebar.markdown("## 🏥 SantéMap\n*Melun Val de Seine*")
st.sidebar.divider()
page = st.sidebar.radio("Nav",
    ["🗺️ Carte & Recherche", "📊 Statistiques territoriales", "ℹ️ À propos"],
    label_visibility="collapsed")

# ════════════════════════════ PAGE 1 ════════════════════════════════
if page == "🗺️ Carte & Recherche":
    st.markdown('<p class="main-title">🏥 SantéMap – Melun Val de Seine</p>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Trouvez un professionnel de santé près de chez vous au meilleur prix</p>', unsafe_allow_html=True)
    st.divider()

    st.sidebar.markdown("### 🔍 Filtres")
    communes_dispo = sorted(pros["Commune"].dropna().unique()) if "Commune" in pros.columns else []
    commune_sel    = st.sidebar.multiselect("📍 Commune(s)", communes_dispo, default=communes_dispo)
    profs_dispo    = sorted(pros["Profession"].dropna().unique()) if "Profession" in pros.columns else []
    profession_sel = st.sidebar.selectbox("👨‍⚕️ Spécialité", ["Toutes les spécialités"] + profs_dispo)
    st.sidebar.markdown("---")
    secteur1_only = st.sidebar.toggle("✅ Secteur 1 uniquement", value=False)
    tarif_max_val = int(pros["tarif_moyen_s1"].max()) + 10 if "tarif_moyen_s1" in pros.columns and pros["tarif_moyen_s1"].notna().any() else 500
    tarif_max     = st.sidebar.slider("💶 Tarif S1 max (€)", 0, tarif_max_val, tarif_max_val)

    filtered = pros.copy()
    if commune_sel and "Commune" in filtered.columns:
        filtered = filtered[filtered["Commune"].isin(commune_sel)]
    if profession_sel != "Toutes les spécialités" and "Profession" in filtered.columns:
        filtered = filtered[filtered["Profession"] == profession_sel]
    if secteur1_only:
        filtered = filtered[filtered["secteur1"] == True]
    if "tarif_moyen_s1" in filtered.columns:
        filtered = filtered[filtered["tarif_moyen_s1"].isna() | (filtered["tarif_moyen_s1"] <= tarif_max)]
    filtered = filtered.dropna(subset=["lat", "lon"])

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("👨‍⚕️ Professionnels", len(filtered))
    nb_s1 = int(filtered["secteur1"].sum()) if "secteur1" in filtered.columns else 0
    pct   = round(nb_s1 / len(filtered) * 100) if len(filtered) > 0 else 0
    c2.metric("✅ Secteur 1", f"{nb_s1} ({pct}%)")
    tm = filtered["tarif_moyen_s1"].mean() if "tarif_moyen_s1" in filtered.columns else float("nan")
    c3.metric("💶 Tarif moyen S1", f"{tm:.1f} €" if not pd.isna(tm) else "N/A")
    rm = filtered["base_remb_moy"].mean() if "base_remb_moy" in filtered.columns else float("nan")
    c4.metric("💳 Remboursement SS", f"{rm:.1f} €" if not pd.isna(rm) else "N/A")
    st.divider()

    col_map, col_list = st.columns([3, 2])

    with col_map:
        st.markdown("#### 🗺️ Carte interactive")
        clat = filtered["lat"].mean() if len(filtered) > 0 else 48.54
        clon = filtered["lon"].mean() if len(filtered) > 0 else 2.66
        m = folium.Map(location=[clat, clon], zoom_start=12, tiles="CartoDB positron")

        for _, row in filtered.iterrows():
            color  = "green" if row.get("secteur1") else "red"
            t_str  = f"{row['tarif_moyen_s1']:.1f} €"      if "tarif_moyen_s1"     in row.index and pd.notna(row["tarif_moyen_s1"])     else "N/A"
            rb_str = f"{row['base_remb_moy']:.1f} €"       if "base_remb_moy"      in row.index and pd.notna(row["base_remb_moy"])      else "N/A"
            rc_str = f"{row['reste_a_charge_moy']:.1f} €"  if "reste_a_charge_moy" in row.index and pd.notna(row["reste_a_charge_moy"]) else "N/A"
            tel    = str(row.get("Numéro de téléphone", ""))
            if tel in ("nan", "None", "NaN", ""): tel = "Non renseigné"
            slabel  = "✅ Secteur 1" if row.get("secteur1") else "⚠️ Secteur 2"
            rc_color= "green" if "reste_a_charge_moy" in row.index and pd.notna(row["reste_a_charge_moy"]) and row["reste_a_charge_moy"] < 5 else "orange"
            popup = f"""<div style="font-family:sans-serif;width:220px;">
                <b>{row.get('Nom du professionnel','')}</b><br>
                <span style="color:#666">{row.get('Profession','')}</span><br><br>
                📍 {row.get('Adresse','')}<br>📞 {tel}<br><br>
                <span style="background:{'#dcfce7' if row.get('secteur1') else '#fee2e2'};
                    padding:2px 8px;border-radius:8px;font-weight:bold">{slabel}</span><br><br>
                <b>Tarif S1 :</b> {t_str}<br>
                <b>Remboursement SS :</b> {rb_str}<br>
                <b>Reste à charge :</b> <span style="color:{rc_color}">{rc_str}</span>
            </div>"""
            folium.Marker(
                [row["lat"], row["lon"]],
                popup=folium.Popup(popup, max_width=250),
                tooltip=f"{row.get('Nom du professionnel','')} – {row.get('Profession','')}",
                icon=folium.Icon(color=color, icon="plus-sign", prefix="glyphicon"),
            ).add_to(m)

        m.get_root().html.add_child(folium.Element("""
        <style>
          .map-legend {
            position: fixed;
            bottom: 30px;
            left: 30px;
            z-index: 1000;
            padding: 10px 15px;
            border-radius: 8px;
            font-size: .85rem;
            font-family: sans-serif;
            line-height: 1.6;
            background: rgba(255,255,255,0.95);
            color: #111;
            box-shadow: 2px 2px 8px rgba(0,0,0,.25);
            border: 1px solid rgba(0,0,0,.08);
          }
          @media (prefers-color-scheme: dark) {
            .map-legend {
              background: rgba(30,30,30,0.95);
              color: #f0f0f0;
              box-shadow: 2px 2px 8px rgba(0,0,0,.6);
              border: 1px solid rgba(255,255,255,.1);
            }
          }
        </style>
        <div class="map-legend">
          <b>Légende</b><br>
          🟢 Secteur 1 &nbsp;–&nbsp; sans dépassement<br>
          🔴 Secteur 2 &nbsp;–&nbsp; dépassement possible
        </div>"""))
        st_folium(m, width=None, height=500, returned_objects=[])

    with col_list:
        st.markdown("#### 📋 Liste des professionnels")
        if len(filtered) == 0:
            st.warning("Aucun professionnel trouvé avec ces filtres.")
        else:
            col_sort = "Nom du professionnel" if "Nom du professionnel" in filtered.columns else filtered.columns[0]
            for _, row in filtered.sort_values(col_sort).iterrows():
                badge  = "✅ S1" if row.get("secteur1") else "⚠️ S2"
                bcolor = "#16a34a" if row.get("secteur1") else "#dc2626"
                tarif  = f"{row['tarif_moyen_s1']:.1f} €"     if "tarif_moyen_s1"     in row.index and pd.notna(row["tarif_moyen_s1"])     else "N/A"
                rac    = f"{row['reste_a_charge_moy']:.1f} €" if "reste_a_charge_moy" in row.index and pd.notna(row["reste_a_charge_moy"]) else "N/A"
                tel    = str(row.get("Numéro de téléphone", ""))
                if tel in ("nan", "None", "NaN", ""): tel = "Non renseigné"
                nom    = row.get("Nom du professionnel", "?")
                comm   = row.get("Commune", "")
                with st.expander(f"{nom} — {comm}"):
                    st.markdown(f"**Spécialité :** {row.get('Profession','')}")
                    st.markdown(f"**Adresse :** {row.get('Adresse','')}")
                    st.markdown(f"**Téléphone :** {tel}")
                    st.markdown(
                        f"**Convention :** <span style='color:{bcolor};font-weight:bold'>"
                        f"{badge} – {row.get('Convention et CAS','')}</span>",
                        unsafe_allow_html=True)
                    ca, cb = st.columns(2)
                    ca.metric("Tarif S1 moyen", tarif)
                    cb.metric("Reste à charge", rac)

# ════════════════════════════ PAGE 2 ════════════════════════════════
elif page == "📊 Statistiques territoriales":
    st.markdown('<p class="main-title">📊 Analyse territoriale</p>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Répartition des soins sur le territoire Melun Val de Seine</p>', unsafe_allow_html=True)
    st.divider()

    st.subheader("🏘️ Professionnels par commune")
    par_commune = (
        pros.groupby("Commune", dropna=True)
        .agg(
            nb_pros      =("Nom du professionnel", "count"),
            pct_s1       =("secteur1",             lambda x: round(x.mean() * 100)),
            tarif_moy    =("tarif_moyen_s1",       "mean")  if "tarif_moyen_s1" in pros.columns else ("secteur1","count"),
        )
        .reset_index()
        .sort_values("nb_pros", ascending=False)
    )
    ca, cb = st.columns(2)
    with ca:
        st.markdown("**Nombre de professionnels**")
        st.bar_chart(par_commune.set_index("Commune")["nb_pros"])
    with cb:
        st.markdown("**% en Secteur 1**")
        st.bar_chart(par_commune.set_index("Commune")["pct_s1"])
    st.divider()

    st.subheader("👨‍⚕️ Répartition par spécialité")
    agg_spe = {"nb_pros": ("Nom du professionnel","count"), "pct_s1": ("secteur1", lambda x: round(x.mean()*100))}
    if "tarif_moyen_s1"  in pros.columns: agg_spe["tarif_moy"] = ("tarif_moyen_s1","mean")
    if "base_remb_moy"   in pros.columns: agg_spe["remb_moy"]  = ("base_remb_moy","mean")
    par_spe = pros.groupby("Profession", dropna=True).agg(**agg_spe).reset_index().sort_values("nb_pros", ascending=False)

    rename_cols = {"Profession":"Spécialité","nb_pros":"Nb professionnels","pct_s1":"% Secteur 1"}
    fmt_cols    = {"% Secteur 1": "{}%"}
    if "tarif_moy" in par_spe.columns:
        rename_cols["tarif_moy"] = "Tarif S1 moy. (€)"
        fmt_cols["Tarif S1 moy. (€)"] = "{:.1f}"
    if "remb_moy" in par_spe.columns:
        rename_cols["remb_moy"] = "Remboursement SS moy. (€)"
        fmt_cols["Remboursement SS moy. (€)"] = "{:.1f}"

    st.dataframe(
        par_spe.rename(columns=rename_cols)
        .style.format(fmt_cols)
        .background_gradient(subset=["Nb professionnels"], cmap="Blues"),
        use_container_width=True, hide_index=True)
    st.divider()

    st.subheader("⚠️ Zones potentiellement sous-dotées")
    st.info("Communes ayant **moins de 2 médecins généralistes**.")
    gen       = pros[pros["Profession"] == "Médecin généraliste"].groupby("Commune").size().reset_index(name="nb_generalistes")
    all_c     = pd.DataFrame(pros["Commune"].dropna().unique(), columns=["Commune"])
    gen       = all_c.merge(gen, on="Commune", how="left").fillna(0)
    gen["nb_generalistes"] = gen["nb_generalistes"].astype(int)
    gen["Situation"]       = gen["nb_generalistes"].apply(
        lambda x: "🔴 Sous-doté" if x < 2 else ("🟡 Limite" if x < 4 else "🟢 Correct"))
    st.dataframe(gen.sort_values("nb_generalistes").rename(columns={"nb_generalistes":"Nb généralistes"}),
                 use_container_width=True, hide_index=True)
    st.divider()

    st.subheader("💶 Simulateur de reste à charge")
    actes_col = "Acte technique réalisé"
    c1, c2 = st.columns(2)
    with c1:
        prof_sim = st.selectbox("Spécialité", sorted(df["Profession"].dropna().unique()), key="sp")
    with c2:
        actes = df[df["Profession"] == prof_sim][actes_col].dropna().unique() if actes_col in df.columns else []
        acte_sim = st.selectbox("Type d'acte", actes, key="ac")

    if acte_sim and actes_col in df.columns:
        sub  = df[(df["Profession"] == prof_sim) & (df[actes_col] == acte_sim)]
        ts1  = sub["Tarif S1"].mean()             if "Tarif S1"              in sub.columns else float("nan")
        ts2  = sub["Tarif S2"].mean()             if "Tarif S2"              in sub.columns else float("nan")
        brb  = sub["Base de remboursement"].mean()if "Base de remboursement" in sub.columns else float("nan")
        cs1, cs2 = st.columns(2)
        with cs1:
            st.markdown("#### ✅ Secteur 1")
            if not pd.isna(ts1):
                st.metric("Tarif", f"{ts1:.2f} €")
                st.metric("Remboursement SS", f"{brb:.2f} €" if not pd.isna(brb) else "N/A")
                if not pd.isna(brb):
                    st.metric("Reste à charge", f"{ts1-brb:.2f} €", delta=f"{-(ts1-brb):.2f} €", delta_color="inverse")
            else:
                st.info("Pas de tarif S1 pour cet acte.")
        with cs2:
            st.markdown("#### ⚠️ Secteur 2")
            if not pd.isna(ts2):
                st.metric("Tarif", f"{ts2:.2f} €")
                st.metric("Remboursement SS", f"{brb:.2f} €" if not pd.isna(brb) else "N/A")
                if not pd.isna(brb):
                    st.metric("Reste à charge", f"{ts2-brb:.2f} €", delta=f"{-(ts2-brb):.2f} €", delta_color="inverse")
            else:
                st.info("Pas de données Secteur 2 pour cet acte.")

# ════════════════════════════ PAGE 3 ════════════════════════════════
else:
    st.markdown('<p class="main-title">ℹ️ À propos du projet</p>', unsafe_allow_html=True)
    st.divider()
    st.markdown("""
## SantéMap – Melun Val de Seine

**SantéMap** est un outil d'aide à l'orientation des patients sur le territoire de la
**Communauté d'Agglomération Melun Val de Seine**.

### 🎯 Objectif
- Trouver rapidement un professionnel de santé près de chez soi
- Identifier les praticiens en Secteur 1 (sans dépassement d'honoraires)
- Estimer le coût réel d'une consultation
- Visualiser les zones sous-dotées en médecins généralistes

### 📡 Source des données
Données récupérées **en temps réel** via l'**API OpenDataSoft v2.1** :
**[data.melunvaldeseine.fr](https://data.melunvaldeseine.fr)**

> Mises à jour le 1er de chaque mois par l'Assurance Maladie.
> Cache local rafraîchi toutes les **heures**.

### 🛠️ Technologies
| Outil | Rôle |
|---|---|
| **Python** | Langage principal |
| **Requests** | Appels HTTP vers l'API |
| **Pandas** | Traitement des données |
| **Streamlit** | Interface web |
| **Folium** | Carte interactive |

### 👥 Équipe
*Challenge Open Data Étudiant – Agglomération Melun Val de Seine*
Licence Informatique

---
*Projet pédagogique – données à titre indicatif.*
""")
