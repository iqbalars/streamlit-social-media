import sys

with open("app_backup.py", "r") as f:
    lines = f.readlines()

# 1. Split lines
import_end_idx = 15
page_config_start_idx = 263

imports = lines[:import_end_idx]

tiktok_config = """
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
"""

helpers_ig = lines[import_end_idx:page_config_start_idx]

# Indent the UI logic into functions
ui_logic_raw = lines[page_config_start_idx:]
ui_logic_indented = ["    " + line for line in ui_logic_raw]

render_ig_function = ["def render_instagram():\n"] + ui_logic_indented

# TikTok UI Logic
tiktok_ui = """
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

"""

main_loop = """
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
"""

# Let's clean up render_instagram since we pulled out the page config and initial code catching
# We need to filter out page config and the global code catching from render_instagram
new_render_ig = []
skip = False
for line in render_ig_function:
    if "st.set_page_config(" in line:
        skip = True
    if skip and ")" in line:
        skip = False
        continue
    if skip:
        continue
        
    # We also need to remove the first query_params capture because it's handled globally now
    # But since it's hard to precisely strip, we can leave the state checks. 
    # Actually, the original logic checks `if "pending_code" in st.session_state`.
    # It will process it if `pending_state` DOES NOT start with "tt_"
    if 'if "pending_code" in st.session_state and "access_token" not in st.session_state:' in line:
        line = line.replace('if "pending_code" in st.session_state', 'if "pending_code" in st.session_state and not st.session_state.get("pending_state", "").startswith("tt_")')
        
    # We should skip the raw_code = params.get("code") block in Instagram so it doesn't duplicate
    if "params    = st.query_params" in line or "raw_code  = params.get" in line or "raw_state = params.get" in line or "raw_error = params.get" in line:
        line = "# " + line
    
    if "if raw_error:" in line:
        line = "    raw_error = st.query_params.get('error')\n" + line
        
    if "if raw_code and" in line:
        line = "    raw_code = None\n" + line # neutralize the old code block
        
    new_render_ig.append(line)

with open("app.py", "w") as f:
    f.writelines(imports)
    f.write(tiktok_config)
    f.writelines(helpers_ig)
    f.write(tiktok_ui)
    f.writelines(new_render_ig)
    f.write(main_loop)

print("Refactored successfully")
