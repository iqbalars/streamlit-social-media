"""
Instagram OAuth Token Catcher — Streamlit
Fixed: double-render code consumption bug + 30-day impressions chart
"""

import streamlit as st
import requests
import os
import secrets
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


# ── Config TikTok ─────────────────────────────────────────────────────────────
TIKTOK_CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET", "")
TIKTOK_REDIRECT_URI = os.getenv("TIKTOK_REDIRECT_URI", "http://localhost:8501/")
TIKTOK_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"

def build_tiktok_auth_url(state: str) -> str:
    from urllib.parse import urlencode
    return f"{TIKTOK_AUTH_URL}?" + urlencode({
        "client_key": TIKTOK_CLIENT_KEY,
        "response_type": "code",
        "scope": "user.info.basic,video.list,user.info.stats,video.insights",
        "redirect_uri": TIKTOK_REDIRECT_URI,
        "state": state,
    })

def exchange_tiktok_token(code: str) -> dict:
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {
        "client_key": TIKTOK_CLIENT_KEY,
        "client_secret": TIKTOK_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": TIKTOK_REDIRECT_URI,
    }
    try:
        r = requests.post(TIKTOK_TOKEN_URL, data=data, headers=headers, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", str(e))}
            except ValueError:
                pass
        return {"error": str(e)}

def get_tiktok_user_info(token: str) -> dict:
    try:
        headers = {"Authorization": f"Bearer {token}"}
        r = requests.get("https://open.tiktokapis.com/v2/user/info/?fields=open_id,union_id,avatar_url,display_name,follower_count,following_count,likes_count,video_count", headers=headers, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        return {"error": str(e)}

def get_tiktok_videos(token: str) -> dict:
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        data = {"max_count": 20}
        r = requests.post("https://open.tiktokapis.com/v2/video/list/?fields=id,title,cover_image_url,video_url,duration,create_time,like_count,comment_count,share_count,view_count", headers=headers, json=data, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        return {"error": str(e)}
# ── Config ────────────────────────────────────────────────────────────────────
APP_ID       = os.getenv("INSTAGRAM_APP_ID", "")
APP_SECRET   = os.getenv("INSTAGRAM_APP_SECRET", "")
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:8501")
FB_API_VER   = os.getenv("FB_API_VERSION", "v21.0")

AUTH_URL  = f"https://www.facebook.com/{FB_API_VER}/dialog/oauth"
TOKEN_URL = f"https://graph.facebook.com/{FB_API_VER}/oauth/access_token"
GRAPH_URL = f"https://graph.facebook.com/{FB_API_VER}"

SCOPES = ",".join([
    "pages_show_list",
    "pages_read_engagement",
    "instagram_basic",
    "instagram_manage_insights",
])

TIMEOUT = 10


# ── API helpers ───────────────────────────────────────────────────────────────
def build_auth_url(state: str) -> str:
    from urllib.parse import urlencode
    return f"{AUTH_URL}?" + urlencode({
        "client_id":     APP_ID,
        "redirect_uri":  REDIRECT_URI,
        "scope":         SCOPES,
        "response_type": "code",
        "state":         state,
    })


def exchange_code_for_token(code: str) -> dict:
    try:
        r = requests.get(TOKEN_URL, params={
            "client_id":     APP_ID,
            "client_secret": APP_SECRET,
            "redirect_uri":  REDIRECT_URI,
            "code":          code,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_long_lived_token(short_token: str) -> dict:
    try:
        r = requests.get(f"{GRAPH_URL}/oauth/access_token", params={
            "grant_type":        "fb_exchange_token",
            "client_id":         APP_ID,
            "client_secret":     APP_SECRET,
            "fb_exchange_token": short_token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_instagram_account(token: str) -> dict:
    try:
        pages = requests.get(f"{GRAPH_URL}/me/accounts", params={
            "access_token": token,
            "fields": "id,name,instagram_business_account",
        }, timeout=TIMEOUT)
        pages.raise_for_status()
        for page in pages.json().get("data", []):
            ig = page.get("instagram_business_account")
            if ig:
                detail = requests.get(f"{GRAPH_URL}/{ig['id']}", params={
                    "fields": "id,username,name,biography,followers_count,media_count,profile_picture_url,website",
                    "access_token": token,
                }, timeout=TIMEOUT)
                detail.raise_for_status()
                return detail.json()
        return {"error": {"message": "No Instagram Business account linked to any Facebook Page."}}
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_user_media(ig_id: str, token: str) -> dict:
    try:
        r = requests.get(f"{GRAPH_URL}/{ig_id}/media", params={
            "fields": "id,caption,media_type,media_url,thumbnail_url,timestamp,permalink,like_count,comments_count",
            "access_token": token,
            "limit": 9,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_instagram_stories(ig_id: str, token: str) -> dict:
    try:
        r = requests.get(f"{GRAPH_URL}/{ig_id}/stories", params={
            "fields": "id,media_type,media_url,thumbnail_url,timestamp",
            "access_token": token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_single_media_insights(media_id: str, media_type: str, token: str) -> dict:
    if media_type == "CAROUSEL_ALBUM":
        metrics = "carousel_album_reach"
    elif media_type == "STORY":
        metrics = "reach,impressions,replies,exits"
    else:
        metrics = "reach,saved"
        
    try:
        r = requests.get(f"{GRAPH_URL}/{media_id}/insights", params={
            "metric": metrics,
            "access_token": token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        
        data = r.json().get("data", [])
        result = {}
        for metric in data:
            name = metric["name"]
            values = metric.get("values", [])
            if values:
                result[name] = values[0].get("value", 0)
        return result
    except requests.RequestException:
        return {}


def get_reached_demographics(ig_id: str, token: str, breakdown: str) -> dict:
    """
    Fetch reached audience demographics by city or country.
    breakdown can be 'city' or 'country'
    """
    try:
        r = requests.get(f"{GRAPH_URL}/{ig_id}/insights", params={
            "metric": "reached_audience_demographics",
            "period": "lifetime",
            "timeframe": "this_month",
            "breakdown": breakdown,
            "metric_type": "total_value",
            "access_token": token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_audience_demographics(ig_id: str, token: str) -> dict:
    """
    Fetch follower demographics and online followers (requires lifetime period).
    """
    try:
        r = requests.get(f"{GRAPH_URL}/{ig_id}/insights", params={
            "metric": "follower_demographics,online_followers",
            "period": "lifetime",
            "metric_type": "total_value",
            "access_token": token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def get_monthly_insights(ig_id: str, token: str) -> dict:
    """
    Fetch impressions, reach, profile_views per day for the last 30 days.
    Uses since/until UNIX timestamps with period=day.
    """
    try:
        until = datetime.utcnow()
        since = until - timedelta(days=30)

        r = requests.get(f"{GRAPH_URL}/{ig_id}/insights", params={
            "metric":       "views,reach,profile_views",
            "period":       "day",
            "since":        int(since.timestamp()),
            "until":        int(until.timestamp()),
            "access_token": token,
        }, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        if e.response is not None:
            try:
                return {"error": e.response.json().get("error", {"message": str(e)})}
            except ValueError:
                pass
        return {"error": {"message": str(e)}}


def parse_insights_to_series(insights_data: dict) -> dict:
    """
    Convert raw insights API response into {metric_name: {date: value}} dict.
    """
    series = {}
    for metric in insights_data.get("data", []):
        name   = metric["name"]
        values = {}
        for point in metric.get("values", []):
            # end_time format: "2024-01-15T08:00:00+0000"
            date_str = point.get("end_time", "")[:10]
            values[date_str] = point.get("value", 0)
        series[name] = values
    return series



def render_tiktok():
    st.subheader("🎵 TikTok Dashboard")
    
    if not TIKTOK_CLIENT_KEY or not TIKTOK_CLIENT_SECRET:
        st.error("⚠️ `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET` are not set in your `.env` file.")
        st.stop()
        
    # Load TikTok Token
    if "tiktok_access_token" not in st.session_state:
        if os.path.exists("tiktok_token.json"):
            try:
                with open("tiktok_token.json", "r") as f:
                    saved_token = json.load(f)
                    if "access_token" in saved_token:
                        st.session_state["tiktok_access_token"] = saved_token["access_token"]
            except Exception:
                pass

    if "tiktok_access_token" not in st.session_state:
        state = "tt_" + secrets.token_urlsafe(16)
        st.session_state["tiktok_oauth_state"] = state
        auth_url = build_tiktok_auth_url(state)
        
        st.info("Anda belum login ke TikTok. Silakan login untuk melihat dashboard.")
        st.markdown(
            f'<a href="{auth_url}" target="_self">'
            f'<button style="background-color:#fe2c55; color:white; border:none; padding:10px 20px; border-radius:5px; font-weight:bold; cursor:pointer;">'
            f'🎵 Login with TikTok</button></a>',
            unsafe_allow_html=True
        )
    else:
        # Display Dashboard
        token = st.session_state["tiktok_access_token"]
        
        with st.spinner("Mengambil profil TikTok..."):
            user_info = get_tiktok_user_info(token)
            
        if "error" in user_info:
            st.error(f"Gagal memuat profil: {user_info['error']}")
            if st.button("🚪 Logout TikTok"):
                st.session_state.clear()
                st.query_params.clear()
                if os.path.exists("tiktok_token.json"):
                    os.remove("tiktok_token.json")
                st.rerun()
            st.stop()
            
        data = user_info.get("data", {}).get("user", {})
        
        col1, col2 = st.columns([1, 4])
        with col1:
            if data.get("avatar_url"):
                st.image(data["avatar_url"], width=100)
        with col2:
            st.markdown(f"### {data.get('display_name', 'TikTok User')}")
            st.caption(f"OpenID: {data.get('open_id', '')}")
            
        st.divider()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Followers", data.get("follower_count", 0))
        c2.metric("Following", data.get("following_count", 0))
        c3.metric("Likes", data.get("likes_count", 0))
        c4.metric("Videos", data.get("video_count", 0))
        
        st.divider()
        st.subheader("🎬 Recent Videos")
        with st.spinner("Mengambil video terbaru..."):
            videos = get_tiktok_videos(token)
            
        if "error" in videos:
            st.warning(f"Gagal memuat video: {videos['error']}")
        else:
            v_list = videos.get("data", {}).get("videos", [])
            if not v_list:
                st.info("Tidak ada video yang ditemukan.")
            else:
                cols = st.columns(3)
                for i, v in enumerate(v_list):
                    with cols[i % 3]:
                        if v.get("cover_image_url"):
                            st.image(v["cover_image_url"], use_container_width=True)
                        st.markdown(f"**{v.get('title', 'Video')}**")
                        st.caption(f"👁️ {v.get('view_count',0)} | ❤️ {v.get('like_count',0)} | 💬 {v.get('comment_count',0)}")
                        st.divider()
                        
        if st.button("🚪 Logout TikTok", use_container_width=True):
            st.session_state.pop("tiktok_access_token", None)
            if os.path.exists("tiktok_token.json"):
                os.remove("tiktok_token.json")
            st.rerun()

def render_instagram():
    # ── Page config ───────────────────────────────────────────────────────────────
    
    st.markdown("""
    <style>
        [data-testid="metric-container"] {
            background: #1e2537;
            border: 1px solid #2d3748;
            border-radius: 10px;
            padding: 16px;
        }
        .stCode { font-size: 0.75rem; }
        #MainMenu, footer, header { visibility: hidden; }
    </style>
    """, unsafe_allow_html=True)
    
    st.title("📸 Instagram Graph API — Token Catcher")
    
    # ── Env guard ─────────────────────────────────────────────────────────────────
    if not APP_ID or not APP_SECRET:
        st.error("⚠️ `INSTAGRAM_APP_ID` and `INSTAGRAM_APP_SECRET` are not set in your `.env` file.")
        st.code("# .env\nINSTAGRAM_APP_ID=your_app_id\nINSTAGRAM_APP_SECRET=your_app_secret\nREDIRECT_URI=http://localhost:8501")
        st.stop()
    
    # ══════════════════════════════════════════════════════════════════════════════
    # STEP 1 — Catch ?code= immediately on first render, store & clear URL
    # This prevents Streamlit's double-render from consuming the one-time code twice
    # ══════════════════════════════════════════════════════════════════════════════
#     params    = st.query_params
#     raw_code  = params.get("code")
#     raw_error = params.get("error")
#     raw_state = params.get("state")
    
    raw_error = st.query_params.get('error')
    if raw_error:
        st.error(f"OAuth error: `{raw_error}` — {params.get('error_description', 'No description')}")
        if st.button("🔄 Try Again"):
            st.query_params.clear()
            st.rerun()
        st.stop()
    
    # Consume code on FIRST render only — stash in session, wipe URL immediately
    raw_code = None
    if raw_code and "pending_code" not in st.session_state and "access_token" not in st.session_state:
        st.session_state["pending_code"]  = raw_code
        st.session_state["pending_state"] = raw_state
        st.query_params.clear()   # ← removes ?code= before next render
        st.rerun()
    
    # ══════════════════════════════════════════════════════════════════════════════
    # STEP 2 — Exchange the stored code (runs on second render, code already saved)
    # ══════════════════════════════════════════════════════════════════════════════
    if "pending_code" in st.session_state and not st.session_state.get("pending_state", "").startswith("tt_") and "access_token" not in st.session_state:
        code           = st.session_state.pop("pending_code")
        returned_state = st.session_state.pop("pending_state", None)
        stored_state   = st.session_state.pop("oauth_state", None)
    
        # CSRF check
        if stored_state and returned_state != stored_state:
            st.error("⛔ State mismatch — CSRF check failed. Please try again.")
            st.session_state.clear()
            st.stop()
    
        with st.spinner("🔄 Exchanging code for token…"):
            token_data = exchange_code_for_token(code)
    
        if "error" in token_data:
            msg = token_data["error"]
            st.error(f"Token exchange failed: {msg}")
            # Debug info
            with st.expander("🛠️ Debug info"):
                st.write("**redirect_uri sent:**", REDIRECT_URI)
                st.write("**APP_ID:**", APP_ID[:6] + "…" if APP_ID else "NOT SET")
                st.json(token_data)
            if st.button("🔄 Try Again"):
                st.session_state.clear()
                st.rerun()
            st.stop()
    
        short_token = token_data.get("access_token")
    
        with st.spinner("⬆️ Upgrading to long-lived token…"):
            long_data = get_long_lived_token(short_token)
    
        if "error" in long_data:
            st.warning(f"Could not upgrade token, using short-lived (1hr): {long_data['error']['message']}")
            final_token = short_token
            expires_in  = token_data.get("expires_in", 3600)
        else:
            final_token = long_data.get("access_token", short_token)
            expires_in  = long_data.get("expires_in", "N/A")
    
        st.session_state["access_token"] = final_token
        st.session_state["expires_in"]   = expires_in
        st.session_state["token_type"]   = long_data.get("token_type", "bearer")
        
        try:
            with open("token.json", "w") as f:
                json.dump({
                    "access_token": final_token,
                    "expires_in": expires_in,
                    "token_type": long_data.get("token_type", "bearer")
                }, f)
        except Exception:
            pass
            
        st.rerun()
    
    # ── Load Token from File ──────────────────────────────────────────────────────
    if "access_token" not in st.session_state:
        if os.path.exists("token.json"):
            try:
                with open("token.json", "r") as f:
                    saved_token = json.load(f)
                    if "access_token" in saved_token:
                        st.session_state["access_token"] = saved_token["access_token"]
                        st.session_state["expires_in"] = saved_token.get("expires_in")
                        st.session_state["token_type"] = saved_token.get("token_type", "bearer")
            except Exception:
                pass
    
    # ══════════════════════════════════════════════════════════════════════════════
    # STEP 3 — Not logged in, show login button
    # ══════════════════════════════════════════════════════════════════════════════
    if "access_token" not in st.session_state:
        st.info("Connect your Instagram Business or Creator account via Facebook.")
        col1, col2 = st.columns([1, 2])
        with col1:
            state = secrets.token_hex(16)
            st.session_state["oauth_state"] = state
            st.link_button("🔐 Login with Facebook / Instagram", build_auth_url(state), use_container_width=True)
        with col2:
            with st.expander("ℹ️ Requirements"):
                st.markdown("""
    - Facebook App → **Instagram Graph API** product added
    - Instagram account must be **Business** or **Creator** type
    - Account must be **linked to a Facebook Page**
    - `REDIRECT_URI` whitelisted in Meta App settings (exact match, no trailing slash)
                """)
        st.stop()
    
    # ══════════════════════════════════════════════════════════════════════════════
    # Authenticated
    # ══════════════════════════════════════════════════════════════════════════════
    token = st.session_state["access_token"]
    st.success("✅ Successfully authenticated!")
    
    # Token card
    with st.expander("🔑 Access Token", expanded=True):
        c1, c2, c3 = st.columns([4, 1, 1])
        with c1:
            st.code(token, language="text")
        with c2:
            raw_exp = st.session_state.get("expires_in", 0)
            days = int(raw_exp) // 86400 if str(raw_exp).isdigit() else 0
            st.metric("Expires", f"{days}d" if days else str(raw_exp))
        with c3:
            st.metric("Type", st.session_state.get("token_type", "bearer").title())
    
    # ── Fetch IG account once ─────────────────────────────────────────────────────
    if "ig_account" not in st.session_state:
        with st.spinner("🔍 Looking up Instagram account…"):
            st.session_state["ig_account"] = get_instagram_account(token)
    
    ig = st.session_state["ig_account"]
    
    if "error" in ig:
        st.error(f"Instagram account error: {ig['error']['message']}")
        st.info("Make sure the Instagram account is **Business or Creator** and linked to a Facebook Page.")
        st.stop()
    
    ig_id = ig["id"]
    
    # ── Profile ───────────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("👤 Profile")
    
    col_pic, col_stats = st.columns([1, 5])
    with col_pic:
        if ig.get("profile_picture_url"):
            st.image(ig["profile_picture_url"], width=110)
    
    with col_stats:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Username",   f"@{ig.get('username', '—')}")
        c2.metric("Followers",  ig.get("followers_count", "—"))
        c3.metric("Posts",      ig.get("media_count", "—"))
        c4.metric("Account ID", ig.get("id", "—"))
        if ig.get("biography"):
            st.caption(ig["biography"])
        if ig.get("website"):
            st.markdown(f"🌐 [{ig['website']}]({ig['website']})")
    
    # ── 30-day Impressions Chart ──────────────────────────────────────────────────
    st.divider()
    st.subheader("📊 Impresi & Jangkauan — 30 Hari Terakhir")
    
    if "monthly_insights" not in st.session_state:
        with st.spinner("📈 Mengambil data insights 30 hari…"):
            st.session_state["monthly_insights"] = get_monthly_insights(ig_id, token)
    
    insights_raw = st.session_state["monthly_insights"]
    
    if "error" in insights_raw:
        st.warning(f"Insights tidak tersedia: {insights_raw['error']['message']}")
        st.caption("Butuh akun Business + izin `instagram_manage_insights`.")
    else:
        series = parse_insights_to_series(insights_raw)
    
        if series:
            import pandas as pd
    
            # Build unified DataFrame
            all_dates = sorted(set(
                date for metric_vals in series.values() for date in metric_vals
            ))
    
            df = pd.DataFrame({"Tanggal": all_dates})
            df["Tanggal"] = pd.to_datetime(df["Tanggal"])
    
            label_map = {
                "views":         "Tayangan (Views)",
                "reach":         "Jangkauan",
                "profile_views": "Kunjungan Profil",
            }
    
            for key, label in label_map.items():
                if key in series:
                    df[label] = df["Tanggal"].dt.strftime("%Y-%m-%d").map(series[key]).fillna(0).astype(int)
    
            df = df.set_index("Tanggal")
    
            # KPI summary row
            available_cols = [c for c in label_map.values() if c in df.columns]
            kpi_cols = st.columns(len(available_cols))
            for i, col_name in enumerate(available_cols):
                total = int(df[col_name].sum())
                avg   = int(df[col_name].mean())
                kpi_cols[i].metric(f"Total {col_name}", f"{total:,}", f"rata-rata {avg:,}/hari")
    
            st.divider()
    
            # Tab: chart per metric
            tabs = st.tabs([f"📈 {c}" for c in available_cols] + ["📋 Tabel"])
    
            for i, col_name in enumerate(available_cols):
                with tabs[i]:
                    st.area_chart(df[[col_name]], use_container_width=True, height=300)
    
            with tabs[-1]:
                st.dataframe(df[available_cols].sort_index(ascending=False), use_container_width=True)
        else:
            st.info("Tidak ada data insights untuk 30 hari terakhir.")
    
    # ── Stories ───────────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("⏱️ Active Stories")
    
    stories_data = get_instagram_stories(ig_id, token)
    
    if "data" in stories_data and stories_data["data"]:
        cols = st.columns(4)
        for i, item in enumerate(stories_data["data"]):
            with cols[i % 4]:
                url = item.get("media_url") or item.get("thumbnail_url")
                if url and item.get("media_type") == "IMAGE":
                    st.image(url, use_container_width=True)
                elif item.get("media_type") == "VIDEO":
                    st.video(item.get("media_url", ""))
                
                insights = get_single_media_insights(item.get("id"), "STORY", token)
                reach = insights.get("reach", 0)
                imp = insights.get("impressions", 0)
                rep = insights.get("replies", 0)
                
                st.caption(f"🕒 {item.get('timestamp', '')[:10]}")
                st.markdown(f"👁️ Reach: **{reach}** &nbsp; 📊 Impresi: **{imp}** &nbsp; 💬 Balasan: **{rep}**")
    else:
        err = stories_data.get("error", {}).get("message")
        if err:
            st.warning(f"Could not load stories: {err}")
        else:
            st.info("No active stories.")
    
    # ── Audience Demographics ─────────────────────────────────────────────────────
    st.divider()
    st.subheader("👥 Audience Demographics")
    
    if "audience_data" not in st.session_state:
        with st.spinner("📊 Mengambil data audiens…"):
            st.session_state["audience_data"] = get_audience_demographics(ig_id, token)
    
    audience_raw = st.session_state["audience_data"]
    
    if "error" in audience_raw:
        st.warning(f"Data audiens tidak tersedia: {audience_raw['error']['message']}")
    else:
        demographics = {}
        online_followers = {}
        
        for metric in audience_raw.get("data", []):
            if metric["name"] == "follower_demographics":
                demographics = metric.get("values", [{}])[0].get("value", {})
            elif metric["name"] == "online_followers":
                online_followers = metric.get("values", [{}])[0].get("value", {})
                
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Follower Demographics (Top Cities)**")
            if demographics:
                import pandas as pd
                df_demo = pd.DataFrame(list(demographics.items()), columns=["Location", "Count"])
                df_demo = df_demo.sort_values(by="Count", ascending=False).head(10)
                st.bar_chart(df_demo.set_index("Location"))
            else:
                st.info("Tidak ada data demografi.")
                
        with col2:
            st.markdown("**Online Followers (by Hour)**")
            if online_followers:
                import pandas as pd
                df_online = pd.DataFrame(list(online_followers.items()), columns=["Hour", "Count"])
                df_online["Hour"] = df_online["Hour"].astype(int)
                df_online = df_online.sort_values(by="Hour")
                st.line_chart(df_online.set_index("Hour"))
            else:
                st.info("Tidak ada data followers aktif.")
    
    # ── Reached Audience Demographics ─────────────────────────────────────────────
    st.divider()
    st.subheader("🌍 Reached Audience (Last 30 Days)")
    
    if "reached_city" not in st.session_state:
        with st.spinner("🌍 Mengambil data reach (city)…"):
            st.session_state["reached_city"] = get_reached_demographics(ig_id, token, "city")
    
    if "reached_country" not in st.session_state:
        with st.spinner("🌍 Mengambil data reach (country)…"):
            st.session_state["reached_country"] = get_reached_demographics(ig_id, token, "country")
    
    city_raw = st.session_state["reached_city"]
    country_raw = st.session_state["reached_country"]
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Top Cities Reached**")
        if "error" in city_raw:
            st.warning(f"Error: {city_raw['error']['message']}")
        else:
            cities = {}
            for metric in city_raw.get("data", []):
                if metric["name"] == "reached_audience_demographics":
                    cities = metric.get("values", [{}])[0].get("value", {})
            if cities:
                import pandas as pd
                df_cities = pd.DataFrame(list(cities.items()), columns=["City", "Reach"])
                df_cities = df_cities.sort_values(by="Reach", ascending=False).head(10)
                st.bar_chart(df_cities.set_index("City"))
            else:
                st.info("Tidak ada data reach per kota.")
    
    with col2:
        st.markdown("**Top Countries Reached**")
        if "error" in country_raw:
            st.warning(f"Error: {country_raw['error']['message']}")
        else:
            countries = {}
            for metric in country_raw.get("data", []):
                if metric["name"] == "reached_audience_demographics":
                    countries = metric.get("values", [{}])[0].get("value", {})
            if countries:
                import pandas as pd
                df_countries = pd.DataFrame(list(countries.items()), columns=["Country", "Reach"])
                df_countries = df_countries.sort_values(by="Reach", ascending=False).head(10)
                st.bar_chart(df_countries.set_index("Country"))
            else:
                st.info("Tidak ada data reach per negara.")
    
    # ── Media grid ────────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("🖼️ Recent Media")
    
    media_data = get_user_media(ig_id, token)
    
    if "data" in media_data and media_data["data"]:
        cols = st.columns(3)
        for i, item in enumerate(media_data["data"]):
            with cols[i % 3]:
                url = item.get("media_url") or item.get("thumbnail_url")
                media_type = item.get("media_type")
                if url and media_type in ("IMAGE", "CAROUSEL_ALBUM"):
                    st.image(url, use_container_width=True)
                elif media_type == "VIDEO":
                    st.video(item.get("media_url", ""))
                caption = (item.get("caption") or "")[:100]
                st.caption(caption + ("…" if len(item.get("caption") or "") > 100 else ""))
                
                insights = get_single_media_insights(item.get("id"), media_type, token)
                reach = insights.get("reach") or insights.get("carousel_album_reach") or 0
                
                likes = item.get("like_count", 0)
                if likes == "—": likes = 0
                likes = int(likes)
                
                comments = item.get("comments_count", 0)
                if comments == "—": comments = 0
                comments = int(comments)
                
                total_interactions = likes + comments
                engagement_rate = ((comments / likes) * 100) if likes > 0 else (100.0 if total_interactions > 0 else 0.0)
                
                st.markdown(
                    f"❤️ {likes} &nbsp; 💬 {comments} &nbsp; 📈 ER: **{engagement_rate:.1f}%**<br>"
                    f"👁️ Reach: **{reach}** &nbsp; [🔗 View]({item.get('permalink','#')})",
                    unsafe_allow_html=True,
                )
                st.divider()
    else:
        st.warning(f"No media: {media_data.get('error', {}).get('message', 'Unknown')}")
    
    # ── Raw JSON ──────────────────────────────────────────────────────────────────
    with st.expander("🛠️ Raw — Insights"):
        st.json(insights_raw)
    with st.expander("🛠️ Raw — Media"):
        st.json(media_data)
    with st.expander("🛠️ Raw — Profile"):
        st.json(ig)
    
    # ── Logout ────────────────────────────────────────────────────────────────────
    st.divider()
    col1, _ = st.columns([1, 5])
    with col1:
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.clear()
            st.query_params.clear()
            if os.path.exists("token.json"):
                try:
                    os.remove("token.json")
                except OSError:
                    pass
            st.rerun()
# ── Global Routing & Layout ───────────────────────────────────────────────────
st.set_page_config(page_title="Social Media Dashboard", page_icon="📊", layout="wide")

# Handle Global Callback Routing BEFORE rendering UI
params    = st.query_params
raw_code  = params.get("code")
raw_state = params.get("state", "")

# Consume code globally to prevent double-render issues
if raw_code and "pending_code" not in st.session_state:
    st.session_state["pending_code"]  = raw_code
    st.session_state["pending_state"] = raw_state
    st.query_params.clear()
    st.rerun()

# Execute TikTok Token Exchange if pending
if "pending_code" in st.session_state and st.session_state.get("pending_state", "").startswith("tt_"):
    code = st.session_state.pop("pending_code")
    returned_state = st.session_state.pop("pending_state")
    stored_state = st.session_state.pop("tiktok_oauth_state", None)
    
    if stored_state and returned_state != stored_state:
        st.error("⛔ State mismatch — CSRF check failed for TikTok.")
        st.stop()
        
    with st.spinner("🔄 Exchanging TikTok code for token..."):
        token_data = exchange_tiktok_token(code)
        
    if "error" in token_data:
        st.error(f"TikTok Token exchange failed: {token_data['error']}")
        st.stop()
        
    st.session_state["tiktok_access_token"] = token_data.get("access_token")
    
    with open("tiktok_token.json", "w") as f:
        json.dump({"access_token": token_data.get("access_token")}, f)
        
    st.rerun()

# Layout
st.title("📊 Social Media Dashboard")
tab_ig, tab_tt = st.tabs(["📸 Instagram", "🎵 TikTok"])

with tab_ig:
    render_instagram()

with tab_tt:
    render_tiktok()
