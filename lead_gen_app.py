"""
Digital Ghost Hunter — Lead Generation App
==========================================
Grid-based city search — pulls 500+ candidates instead of 60.

Requirements:
    pip install streamlit googlemaps pandas

Run:
    python -m streamlit run lead_gen_app.py
"""

import streamlit as st
import googlemaps
import pandas as pd
import time
import math

st.set_page_config(
    page_title="Digital Ghost Hunter",
    page_icon="👻",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    .ghost-header {
        background: linear-gradient(135deg, #0f0f1a 0%, #1a1a3e 50%, #0d2137 100%);
        border-radius: 16px; padding: 36px 40px; margin-bottom: 28px;
        border: 1px solid rgba(99,179,237,0.15);
        box-shadow: 0 8px 32px rgba(0,0,0,0.4);
    }
    .ghost-header h1 {
        font-family: 'Space Mono', monospace; font-size: 2.1rem;
        font-weight: 700; color: #e2e8f0; margin: 0 0 6px 0;
    }
    .ghost-header h1 span { color: #63b3ed; }
    .ghost-header p { color: #718096; font-size: 0.95rem; margin: 0; }

    .cost-box {
        background: linear-gradient(135deg, #1a1205, #1a1a00);
        border: 1px solid rgba(236,201,75,0.25);
        border-radius: 10px; padding: 14px 18px; margin-top: 12px;
    }
    .cost-box p { color: #ecc94b; font-size: 0.80rem; margin: 0; line-height: 1.7; }

    .info-box {
        background: #0d1b2a;
        border: 1px solid rgba(99,179,237,0.2);
        border-radius: 10px; padding: 14px 18px; margin-top: 12px;
    }
    .info-box p { color: #90cdf4; font-size: 0.80rem; margin: 0; line-height: 1.7; }

    [data-testid="stSidebar"] { background: #0a0a14; border-right: 1px solid rgba(99,179,237,0.1); }
    [data-testid="stSidebar"] label {
        color: #a0aec0 !important; font-size: 0.80rem !important;
        text-transform: uppercase; letter-spacing: 0.8px; font-weight: 500 !important;
    }

    .stButton > button {
        background: linear-gradient(135deg, #2b6cb0, #1a4a7a) !important;
        color: white !important; border: none !important; border-radius: 8px !important;
        font-family: 'DM Sans', sans-serif !important; font-weight: 600 !important;
        font-size: 0.9rem !important; padding: 0.55rem 1.8rem !important;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #3182ce, #2b6cb0) !important;
        box-shadow: 0 4px 15px rgba(99,179,237,0.3) !important;
    }
    .stDownloadButton > button {
        background: linear-gradient(135deg, #276749, #1a4731) !important;
        color: white !important; border: none !important; border-radius: 8px !important;
        font-family: 'DM Sans', sans-serif !important; font-weight: 600 !important;
    }
</style>
""", unsafe_allow_html=True)


# ── Constants ──────────────────────────────────────────────────────────────────
NICHES = {
    "🍽️  Restaurant":        "restaurant",
    "🚗  Auto Shop":          "car_repair",
    "🦷  Dentist":            "dentist",
    "💇  Hair Salon":         "hair_care",
    "🐾  Veterinarian":       "veterinary_care",
    "🏋️  Gym / Fitness":      "gym",
    "💅  Nail Salon":         "beauty_salon",
    "🔧  Plumber":            "plumber",
    "⚡  Electrician":        "electrician",
    "🏠  Real Estate Agent":  "real_estate_agency",
    "👓  Optometrist":        "optometrist",
    "🧹  Cleaning Service":   "laundry",
    "📸  Photographer":       "photographer",
    "🌿  Landscaping":        "landscaping",
}

# Grid sizes: each level multiplies candidate count significantly
GRID_CONFIGS = {
    "Quick  (~100 candidates, ~$2)":    {"grid": 2, "radius": 8000,  "pages": 2},
    "Normal (~250 candidates, ~$4)":    {"grid": 3, "radius": 5000,  "pages": 2},
    "Deep   (~500 candidates, ~$8)":    {"grid": 4, "radius": 4000,  "pages": 3},
    "Max    (~800 candidates, ~$13)":   {"grid": 5, "radius": 3000,  "pages": 3},
}


# ── Helpers ────────────────────────────────────────────────────────────────────
def score_lead(rating: float, review_count: int) -> tuple:
    score = 0
    if rating >= 4.0:  score += 50
    elif rating >= 3.0: score += 25
    if review_count >= 100:  score += 50
    elif review_count >= 25: score += 30
    elif review_count >= 5:  score += 10
    if score >= 80:   return "⭐ Professional", score
    elif score >= 40: return "✅ Solid",        score
    else:             return "📋 Basic",        score


def offset_latlon(lat: float, lng: float, dx_m: float, dy_m: float) -> tuple:
    """Offset a lat/lng by dx_m metres east and dy_m metres north."""
    new_lat = lat  + (dy_m / 111_320)
    new_lng = lng  + (dx_m / (111_320 * math.cos(math.radians(lat))))
    return new_lat, new_lng


def build_grid(center_lat: float, center_lng: float, grid_n: int, radius_m: float) -> list:
    """
    Returns a list of (lat, lng) search points arranged in a grid_n × grid_n
    pattern centred on (center_lat, center_lng).
    Grid spacing = radius_m * 1.5 so adjacent circles overlap slightly.
    """
    points  = []
    spacing = radius_m * 1.5
    half    = (grid_n - 1) / 2.0

    for row in range(grid_n):
        for col in range(grid_n):
            dy = (row - half) * spacing
            dx = (col - half) * spacing
            pt = offset_latlon(center_lat, center_lng, dx, dy)
            points.append(pt)

    return points


def fetch_nearby_page(client, lat, lng, radius, place_type, page_token=None):
    """Single nearby search call. Returns (results, next_page_token)."""
    kwargs = dict(
        location=(lat, lng),
        radius=radius,
        type=place_type,
    )
    if page_token:
        kwargs["page_token"] = page_token

    response        = client.places_nearby(**kwargs)
    results         = response.get("results", [])
    next_page_token = response.get("next_page_token")
    return results, next_page_token


def get_place_details(client, place_id: str, debug_log: list) -> dict:
    fields = [
        "name", "formatted_phone_number", "rating",
        "user_ratings_total", "website", "formatted_address",
    ]
    try:
        result = client.place(place_id=place_id, fields=fields)
        data   = result.get("result", {})
        if not data:
            debug_log.append(f"⚠️  Empty detail result for {place_id[:20]}…")
        return data
    except googlemaps.exceptions.ApiError as e:
        debug_log.append(f"❌ Detail API error {place_id[:20]}…: {e}")
        return {}
    except Exception as e:
        debug_log.append(f"❌ Detail unknown error: {e}")
        return {}


# ── Main search ────────────────────────────────────────────────────────────────
def search_digital_ghosts(
    api_key:    str,
    city:       str,
    niche_type: str,
    grid_n:     int   = 3,
    radius_m:   int   = 5000,
    max_pages:  int   = 2,
    debug_mode: bool  = True,
    prog_total  = None,
    prog_detail = None,
    status_text = None,
) -> tuple:

    client    = googlemaps.Client(key=api_key)
    debug_log = []

    # ── Step 1: Geocode city ───────────────────────────────────────────────────
    if status_text:
        status_text.markdown("📍 **Step 1/3** — Geocoding city…")

    try:
        geo = client.geocode(city)
        if not geo:
            debug_log.append(f"❌ Could not geocode '{city}' — check spelling")
            return pd.DataFrame(), debug_log, 0, 0
        loc         = geo[0]["geometry"]["location"]
        center_lat  = loc["lat"]
        center_lng  = loc["lng"]
        debug_log.append(f"📍 City centre: {center_lat:.4f}, {center_lng:.4f}")
    except Exception as e:
        debug_log.append(f"❌ Geocode error: {e}")
        return pd.DataFrame(), debug_log, 0, 0

    # ── Step 2: Build grid & collect place IDs ────────────────────────────────
    grid_points = build_grid(center_lat, center_lng, grid_n, radius_m)
    total_zones = len(grid_points)
    debug_log.append(f"🗺️  Grid: {grid_n}×{grid_n} = {total_zones} search zones, radius {radius_m}m each")

    if status_text:
        status_text.markdown(f"🗺️ **Step 2/3** — Scanning {total_zones} city zones…")

    all_place_ids: set = set()   # use a set to auto-deduplicate

    for zone_idx, (lat, lng) in enumerate(grid_points):
        if prog_total:
            prog_total.progress((zone_idx + 1) / total_zones)
        if status_text:
            status_text.markdown(
                f"🗺️ **Step 2/3** — Zone {zone_idx + 1} of {total_zones} "
                f"| {len(all_place_ids)} unique businesses found so far…"
            )

        next_token = None
        for page_num in range(max_pages):
            try:
                if page_num > 0 and next_token:
                    time.sleep(2)   # Google mandates a pause before page_token calls

                results, next_token = fetch_nearby_page(
                    client, lat, lng, radius_m, niche_type,
                    page_token=next_token if page_num > 0 else None,
                )

                new_ids = {r["place_id"] for r in results if "place_id" in r}
                before  = len(all_place_ids)
                all_place_ids.update(new_ids)
                after   = len(all_place_ids)

                debug_log.append(
                    f"  Zone {zone_idx+1} page {page_num+1}: "
                    f"{len(results)} results, {after - before} new unique"
                )

                if not next_token:
                    break

            except googlemaps.exceptions.ApiError as e:
                debug_log.append(f"  ❌ Nearby search error zone {zone_idx+1} p{page_num+1}: {e}")
                break
            except Exception as e:
                debug_log.append(f"  ❌ Unknown error zone {zone_idx+1}: {e}")
                break

        time.sleep(0.1)   # brief pause between zones

    total_candidates = len(all_place_ids)
    debug_log.append(f"✅ Total unique candidates: {total_candidates}")

    if total_candidates == 0:
        debug_log.append("🚫 No candidates — check API key, billing, and Places API is enabled")
        return pd.DataFrame(), debug_log, 0, 0

    # ── Step 3: Detail calls + ghost filter ───────────────────────────────────
    if status_text:
        status_text.markdown(f"🔍 **Step 3/3** — Checking {total_candidates} businesses for websites…")

    leads         = []
    has_website   = 0
    detail_errors = 0
    id_list       = list(all_place_ids)

    for idx, place_id in enumerate(id_list):
        if prog_detail:
            prog_detail.progress((idx + 1) / total_candidates)
        if status_text:
            status_text.markdown(
                f"🔍 **Step 3/3** — Checking {idx + 1} of {total_candidates} "
                f"| 👻 {len(leads)} ghosts found so far…"
            )

        details = get_place_details(client, place_id, debug_log)

        if not details:
            detail_errors += 1
            continue

        name = details.get("name", "Unknown")

        if details.get("website"):
            has_website += 1
            if debug_mode:
                debug_log.append(f"🌐 Has website (skipped): {name}")
            continue

        phone        = details.get("formatted_phone_number", "—")
        rating       = details.get("rating", 0.0) or 0.0
        review_count = details.get("user_ratings_total", 0) or 0
        address      = details.get("formatted_address", "—")
        tier, score  = score_lead(rating, review_count)

        debug_log.append(f"👻 GHOST: {name} | ⭐{rating} | 💬{review_count} | 📞{phone}")

        leads.append({
            "Business Name": name,
            "Phone":         phone,
            "Rating":        rating,
            "Reviews":       review_count,
            "Lead Tier":     tier,
            "Score":         score,
            "Address":       address,
        })

        time.sleep(0.05)

    debug_log.append("─────────────────────────────────────")
    debug_log.append(f"Search zones:     {total_zones}")
    debug_log.append(f"Total candidates: {total_candidates}")
    debug_log.append(f"Had website:      {has_website}")
    debug_log.append(f"Detail errors:    {detail_errors}")
    debug_log.append(f"👻 Ghosts found: {len(leads)}")

    if not leads:
        return pd.DataFrame(), debug_log, total_candidates, total_zones

    df = (
        pd.DataFrame(leads)
        .sort_values("Score", ascending=False)
        .reset_index(drop=True)
    )
    df.index = df.index + 1
    return df, debug_log, total_candidates, total_zones


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("## ⚙️ Configuration")
    st.markdown("---")

    api_key = st.text_input(
        "Google Places API Key",
        type="password",
        placeholder="AIza…",
    )

    st.markdown("---")
    st.markdown("### 🎯 Search Parameters")

    city = st.text_input("City, State", placeholder="Tampa, FL")

    niche_label = st.selectbox("Business Niche", options=list(NICHES.keys()))
    niche_type  = NICHES[niche_label]

    depth_label = st.selectbox(
        "Search Depth",
        options=list(GRID_CONFIGS.keys()),
        index=1,
        help="Higher depth = more candidates found, more API cost.",
    )
    cfg      = GRID_CONFIGS[depth_label]
    grid_n   = cfg["grid"]
    radius_m = cfg["radius"]
    max_pages= cfg["pages"]

    st.markdown(f"""
    <div class="info-box">
        <p>
            🗺️ <strong>Grid Preview</strong><br><br>
            Search zones: <strong>{grid_n}×{grid_n} = {grid_n*grid_n}</strong><br>
            Zone radius: <strong>{radius_m:,}m ({radius_m/1000:.1f}km)</strong><br>
            Pages per zone: <strong>{max_pages}</strong><br>
            Max candidates: <strong>~{grid_n*grid_n*max_pages*20:,}</strong>
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="cost-box">
        <p>
            💡 <strong>API Cost Estimate</strong><br><br>
            Nearby Search ~ $0.032/call<br>
            Place Details ~ $0.017/call<br><br>
            Cost scales with depth setting —
            see label next to each option.
            Set a billing cap in Google Cloud!
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🐛 Debug")
    debug_mode = st.toggle("Debug Mode", value=False,
        help="Logs every website skip. Slows display for large runs.")

    st.markdown("---")
    run_btn = st.button("🚀 Hunt for Ghosts", use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="ghost-header">
    <h1>👻 Digital <span>Ghost</span> Hunter</h1>
    <p>Grid-based city scan — finds 500+ candidates per search instead of 60.</p>
</div>
""", unsafe_allow_html=True)

# Session state
for k, v in {
    "results_df": None, "debug_log": [], "last_city": "",
    "last_niche": "", "scanned_total": 0, "zones_total": 0,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Metrics
ghost_count = len(st.session_state.results_df) if st.session_state.results_df is not None else 0
scanned     = st.session_state.scanned_total
zones       = st.session_state.zones_total
pro_count   = 0
if st.session_state.results_df is not None and not st.session_state.results_df.empty:
    pro_count = len(st.session_state.results_df[
        st.session_state.results_df["Lead Tier"].str.contains("Professional")
    ])

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("👻 Ghosts Found",       ghost_count)
c2.metric("🔍 Candidates Checked", scanned)
c3.metric("🗺️ Zones Searched",     zones)
c4.metric("⭐ Pro-Tier Leads",     pro_count)
c5.metric("📊 Ghost Rate",
    f"{(ghost_count/scanned*100):.1f}%" if scanned > 0 else "—")

st.markdown("---")

# ── Run ────────────────────────────────────────────────────────────────────────
if run_btn:
    if not api_key:
        st.error("❌ Please enter your Google Places API Key in the sidebar.")
    elif not city.strip():
        st.error("❌ Please enter a city and state.")
    else:
        st.markdown("### 🔄 Search Progress")
        col_p1, col_p2 = st.columns(2)

        with col_p1:
            st.caption("Zone scanning progress")
            prog_total = st.progress(0)

        with col_p2:
            st.caption("Detail checking progress")
            prog_detail = st.progress(0)

        status_slot = st.empty()

        with st.spinner(""):
            try:
                df, debug_log, raw_count, zone_count = search_digital_ghosts(
                    api_key    = api_key,
                    city       = city,
                    niche_type = niche_type,
                    grid_n     = grid_n,
                    radius_m   = radius_m,
                    max_pages  = max_pages,
                    debug_mode = debug_mode,
                    prog_total  = prog_total,
                    prog_detail = prog_detail,
                    status_text = status_slot,
                )
                st.session_state.results_df    = df
                st.session_state.debug_log     = debug_log
                st.session_state.last_city     = city
                st.session_state.last_niche    = niche_label
                st.session_state.scanned_total = raw_count
                st.session_state.zones_total   = zone_count

                status_slot.success(
                    f"✅ Done! Scanned {raw_count} candidates across {zone_count} zones. "
                    f"Found {len(df) if df is not None else 0} ghost businesses."
                )

            except googlemaps.exceptions.ApiError as e:
                st.error(f"❌ Google API Error: {e}")
            except Exception as e:
                st.error(f"❌ Unexpected error: {e}")

        st.rerun()

# ── Debug Log ──────────────────────────────────────────────────────────────────
if st.session_state.debug_log:
    with st.expander("🐛 Debug Log", expanded=(ghost_count == 0 and scanned == 0)):
        st.code("\n".join(st.session_state.debug_log), language="text")

# ── Results ────────────────────────────────────────────────────────────────────
if st.session_state.results_df is not None and not st.session_state.results_df.empty:
    df = st.session_state.results_df
    st.markdown(f"### 👻 {len(df)} Ghost Businesses Found")
    st.caption(
        f"Location: {st.session_state.last_city} · "
        f"Niche: {st.session_state.last_niche} · "
        f"Sorted by lead score (highest first)"
    )

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        min_rating  = st.slider("Min Rating",  0.0, 5.0, 0.0, 0.5)
    with fc2:
        min_reviews = st.number_input("Min Reviews", min_value=0, value=0, step=5)
    with fc3:
        tier_filter = st.multiselect(
            "Lead Tier",
            options=["⭐ Professional", "✅ Solid", "📋 Basic"],
            default=["⭐ Professional", "✅ Solid", "📋 Basic"],
        )

    filtered     = df[
        (df["Rating"]  >= min_rating)  &
        (df["Reviews"] >= min_reviews) &
        (df["Lead Tier"].isin(tier_filter))
    ]
    display_cols = ["Business Name", "Phone", "Rating", "Reviews", "Lead Tier", "Address"]

    st.dataframe(
        filtered[display_cols],
        use_container_width=True,
        height=min(640, 56 + len(filtered) * 38),
    )
    st.caption(f"Showing **{len(filtered)}** of **{len(df)}** ghost leads after filters.")

    st.markdown("---")
    ce1, ce2 = st.columns([3, 1])
    ce1.markdown("**📤 Export to CSV** — Ready for your CRM or outreach tool.")
    with ce2:
        fname    = f"ghosts_{city.replace(', ','_').replace(' ','_')}_{niche_type}.csv"
        csv_data = filtered[display_cols].to_csv(index=True).encode("utf-8")
        st.download_button(
            "⬇️  Download CSV", csv_data, fname, "text/csv",
            use_container_width=True,
        )

elif st.session_state.results_df is not None and st.session_state.results_df.empty:
    st.warning(
        "🔎 Scan finished but no ghosts found. "
        "Try **Deep** or **Max** search depth, a different niche, or a smaller city."
    )
else:
    st.markdown("""
    <div style="text-align:center;padding:60px 20px;">
        <div style="font-size:4rem;margin-bottom:16px;">👻</div>
        <p style="font-size:1.1rem;font-weight:500;color:#718096;">Ready to hunt.</p>
        <p style="font-size:0.9rem;color:#4a5568;">
            Configure your search in the sidebar, then click <strong>Hunt for Ghosts</strong>.
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.expander("ℹ️ How the Grid Search Works"):
        st.markdown("""
        Instead of a single search returning 60 results, this app:

        1. **Geocodes** your city to find its centre coordinates
        2. **Builds a grid** of search zones across the city (e.g. 3×3 = 9 zones)
        3. Runs a **Nearby Search** at each zone with overlapping radius
        4. **Deduplicates** all results by Place ID — no double-counting
        5. Fetches **full details** for each unique business
        6. Filters for businesses with **no website listed**

        | Depth | Zones | Max Candidates |
        |-------|-------|----------------|
        | Quick  | 2×2 = 4   | ~160  |
        | Normal | 3×3 = 9   | ~360  |
        | Deep   | 4×4 = 16  | ~960  |
        | Max    | 5×5 = 25  | ~1,500 |

        | Lead Tier | Criteria |
        |-----------|----------|
        | ⭐ Professional | Rating ≥ 4.0 AND Reviews ≥ 100 |
        | ✅ Solid | Rating ≥ 3.0 OR Reviews ≥ 25 |
        | 📋 Basic | Any ghost with lower engagement |
        """)
