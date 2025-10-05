import streamlit as st
from supabase import create_client, Client
import hashlib
import uuid

# Page config - Mobile optimized
st.set_page_config(
    page_title="Flash Cards",
    page_icon="🎴",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Mobile-responsive CSS
st.markdown("""
<style>
/* Base styling */
.main {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 1rem;
}

/* Flashcard container with 3D perspective */
.flashcard-container {
    perspective: 1000px;
    max-width: 800px;
    margin: 20px auto;
    min-height: 300px;
}

/* Flashcard styling with flip animation */
.flashcard {
    background: white;
    border-radius: 15px;
    padding: 40px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.2);
    min-height: 250px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-size: clamp(16px, 4vw, 24px);
    text-align: center;
    cursor: pointer;
    transition: transform 0.6s ease;
    transform-style: preserve-3d;
    position: relative;
}

/* Front face */
.flashcard-front {
    backface-visibility: hidden;
    position: relative;
}

/* Back face - prevent mirroring */
.flashcard-back {
    backface-visibility: hidden;
    transform: rotateY(0deg);
    position: relative;
}

.flashcard.flipped {
    transform: rotateY(180deg);
}

.flashcard img {
    max-width: 100%;
    max-height: 300px;
    object-fit: contain;
    margin: 10px 0;
    border-radius: 8px;
}

/* Button styling - mobile friendly */
.stButton > button {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-radius: 25px;
    padding: 12px 24px;
    font-weight: 600;
    border: none;
    width: 100%;
    min-height: 44px;
}

.stButton > button:hover {
    transform: scale(1.02);
}

/* Mobile optimizations */
@media (max-width: 768px) {
    .main {
        padding: 0.5rem;
    }
    
    .flashcard {
        padding: 15px;
        min-height: 150px;
    }
    
    .stButton > button {
        padding: 14px 20px;
        font-size: 16px;
    }
    
    [data-testid="stSidebar"] {
        min-width: 200px;
    }
}

/* Responsive images */
.stImage {
    max-width: 100%;
    height: auto;
}

/* Form improvements for mobile */
input, textarea {
    font-size: 16px !important;
}
</style>
""", unsafe_allow_html=True)



# Initialize Supabase
@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_supabase()

# Helper functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def upload_image_to_supabase(file_bytes, filename: str, bucket_name: str = "flashcard-images") -> str:
    """Upload image to Supabase Storage and return public URL"""
    try:
        # Create bucket if it doesn't exist
        try:
            supabase.storage.create_bucket(bucket_name, {"public": True})
        except:
            pass  # Bucket already exists
        
        # Generate unique filename
        unique_filename = f"{uuid.uuid4()}_{filename}"
        
        # Upload file
        supabase.storage.from_(bucket_name).upload(
            unique_filename,
            file_bytes,
            {"content-type": "image/jpeg"}
        )
        
        # Get public URL
        url = supabase.storage.from_(bucket_name).get_public_url(unique_filename)
        return url
    except Exception as e:
        st.error(f"Error uploading image: {e}")
        return None

def create_user(username: str, password: str) -> bool:
    try:
        data = supabase.table("users").insert({
            "username": username,
            "password_hash": hash_password(password)
        }).execute()
        return True
    except:
        return False

def verify_user(username: str, password: str):
    try:
        result = supabase.table("users").select("id").eq(
            "username", username
        ).eq("password_hash", hash_password(password)).execute()
        return result.data[0]["id"] if result.data else None
    except:
        return None

def create_set(user_id: int, title: str) -> int:
    data = supabase.table("flashcard_sets").insert({
        "user_id": user_id,
        "title": title
    }).execute()
    return data.data[0]["id"]

def update_set_title(set_id: int, title: str):
    supabase.table("flashcard_sets").update({"title": title}).eq("id", set_id).execute()

def add_card(set_id: int, term: str, definition: str, image_url: str = None):
    supabase.table("flashcards").insert({
        "set_id": set_id,
        "term": term,
        "definition": definition,
        "image_url": image_url
    }).execute()

def update_card(card_id: int, term: str, definition: str, image_url: str = None):
    supabase.table("flashcards").update({
        "term": term,
        "definition": definition,
        "image_url": image_url
    }).eq("id", card_id).execute()

def delete_card(card_id: int):
    supabase.table("flashcards").delete().eq("id", card_id).execute()

@st.cache_data(ttl=60)
def get_user_sets(user_id: int):
    sets = supabase.table("flashcard_sets").select(
        "id, title, created_at"
    ).eq("user_id", user_id).order("created_at", desc=True).execute()
    
    result = []
    for s in sets.data:
        cards = supabase.table("flashcards").select(
            "id", count="exact"
        ).eq("set_id", s["id"]).execute()
        result.append({
            "id": s["id"],
            "title": s["title"],
            "card_count": cards.count if cards.count else 0
        })
    return result

@st.cache_data(ttl=60)
def get_cards_by_set(set_id: int):
    result = supabase.table("flashcards").select("*").eq("set_id", set_id).execute()
    return result.data

@st.cache_data(ttl=60)
def get_set_info(set_id: int):
    result = supabase.table("flashcard_sets").select("*").eq("id", set_id).execute()
    return result.data[0] if result.data else None

def delete_set(set_id: int):
    supabase.table("flashcard_sets").delete().eq("id", set_id).execute()
    st.cache_data.clear()

# Session state initialization
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "username" not in st.session_state:
    st.session_state.username = None
if "page" not in st.session_state:
    st.session_state.page = "home"
if "selected_set_id" not in st.session_state:
    st.session_state.selected_set_id = None
if "practice_index" not in st.session_state:
    st.session_state.practice_index = 0
if "show_answer" not in st.session_state:
    st.session_state.show_answer = False
if "editing_set_id" not in st.session_state:
    st.session_state.editing_set_id = None
if "new_cards_count" not in st.session_state:
    st.session_state.new_cards_count = 0

# LOGIN PAGE
if not st.session_state.authenticated:
    st.title("🎴 Flash Cards")
    st.markdown("### Welcome! Please login or register")
    
    tab1, tab2 = st.tabs(["🔑 Login", "📝 Register"])
    
    with tab1:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button("Login", use_container_width=True)
            
            if submit:
                if not username or not password:
                    st.error("Please fill in all fields")
                else:
                    user_id = verify_user(username, password)
                    if user_id:
                        st.session_state.authenticated = True
                        st.session_state.user_id = user_id
                        st.session_state.username = username
                        st.success("✅ Login successful!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid username or password")
    
    with tab2:
        with st.form("register_form"):
            new_username = st.text_input("Choose Username")
            new_password = st.text_input("Choose Password", type="password")
            confirm_password = st.text_input("Confirm Password", type="password")
            register = st.form_submit_button("Register", use_container_width=True)
            
            if register:
                if not new_username or not new_password:
                    st.error("Please fill in all fields")
                elif len(new_username) < 3:
                    st.error("Username must be at least 3 characters")
                elif new_password != confirm_password:
                    st.error("Passwords don't match")
                elif len(new_password) < 6:
                    st.error("Password must be at least 6 characters")
                elif create_user(new_username, new_password):
                    st.success("✅ Account created! Please login.")
                    st.balloons()
                else:
                    st.error("❌ Username already exists")

# MAIN APP
else:
    # Sidebar
    with st.sidebar:
        st.title(f"👋 {st.session_state.username}")
        st.markdown("---")
        
        if st.button("🏠 Home", use_container_width=True):
            st.session_state.page = "home"
            st.rerun()
        
        if st.button("➕ Create Set", use_container_width=True):
            st.session_state.page = "create"
            st.session_state.editing_set_id = None
            st.session_state.new_cards_count = 1  # Start with 1 card
            st.rerun()
        
        if st.button("📚 My Sets", use_container_width=True):
            st.session_state.page = "library"
            st.cache_data.clear()
            st.rerun()
        
        if st.button("🎯 Practice", use_container_width=True):
            st.session_state.page = "practice"
            st.rerun()
        
        st.markdown("---")
        
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.user_id = None
            st.session_state.username = None
            st.rerun()
    
    # HOME PAGE
    if st.session_state.page == "home":
        st.title("Welcome to Flash Cards! 🎴")
        st.markdown("### Your Ultimate Study Companion")
        
        sets = get_user_sets(st.session_state.user_id)
        total_cards = sum(s["card_count"] for s in sets)
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📚 Your Sets", len(sets))
        with col2:
            st.metric("🎴 Total Cards", total_cards)
        with col3:
            st.metric("✅ Status", "Active")
        
        st.markdown("---")
        st.info("👈 Use the sidebar to create sets, view your library, or start practicing!")
    
    # CREATE/EDIT PAGE
    elif st.session_state.page == "create":
        # Check if we're editing
        if st.session_state.editing_set_id:
            st.title("Edit Flashcard Set ✏️")
            set_info = get_set_info(st.session_state.editing_set_id)
            existing_cards = get_cards_by_set(st.session_state.editing_set_id)
        else:
            st.title("Create New Flashcard Set ➕")
            set_info = None
            existing_cards = []
        
        with st.form("create_set", clear_on_submit=False):
            title = st.text_input(
                "📝 Set Title", 
                value=set_info["title"] if set_info else "",
                placeholder="e.g., Spanish Vocabulary"
            )
            
            st.markdown("### Your Flashcards")
            
            # Show existing cards
            cards_to_save = []
            cards_to_delete = []
            
            for i, card in enumerate(existing_cards):
                st.markdown(f"**Card {i+1}**")
                
                col1, col2, col3 = st.columns([2, 2, 1])
                with col1:
                    term = st.text_input(f"Term", key=f"t{i}", value=card["term"])
                with col2:
                    definition = st.text_input(f"Definition", key=f"d{i}", value=card["definition"])
                with col3:
                    if st.checkbox("🗑️", key=f"del{i}", help="Delete this card"):
                        cards_to_delete.append(card["id"])
                
                # Show current image if exists
                if card.get("image_url") and card["id"] not in cards_to_delete:
                    st.image(card["image_url"], width=200, caption="Current image")
                
                # Option to replace image
                new_image = st.file_uploader(
                    f"📷 Replace/Add image", 
                    type=['png', 'jpg', 'jpeg'],
                    key=f"img{i}"
                )
                
                if term and definition and card["id"] not in cards_to_delete:
                    image_url = card.get("image_url")
                    if new_image:
                        image_url = None  # Will upload new one
                    
                    cards_to_save.append({
                        "id": card["id"],
                        "term": term,
                        "definition": definition,
                        "image": new_image,
                        "existing_image_url": image_url
                    })
                
                st.markdown("---")
            
            # Show new cards based on counter
            for i in range(st.session_state.new_cards_count):
                idx = len(existing_cards) + i
                st.markdown(f"**New Card {i+1}**")
                
                col1, col2 = st.columns([1, 1])
                with col1:
                    term = st.text_input(f"Term", key=f"new_t{i}", placeholder="Front of card")
                with col2:
                    definition = st.text_input(f"Definition", key=f"new_d{i}", placeholder="Back of card")
                
                uploaded_file = st.file_uploader(
                    f"📷 Add image (optional)", 
                    type=['png', 'jpg', 'jpeg'],
                    key=f"new_img{i}"
                )
                
                if term and definition:
                    cards_to_save.append({
                        "id": None,  # New card
                        "term": term,
                        "definition": definition,
                        "image": uploaded_file,
                        "existing_image_url": None
                    })
                
                st.markdown("---")
            
            col1, col2 = st.columns(2)
            with col1:
                submitted = st.form_submit_button("💾 Save Changes", use_container_width=True)
            with col2:
                if st.form_submit_button("❌ Cancel", use_container_width=True):
                    st.session_state.page = "library"
                    st.session_state.editing_set_id = None
                    st.session_state.new_cards_count = 0
                    st.rerun()
            
            if submitted:
                if not title:
                    st.error("❌ Please enter a set title")
                elif not cards_to_save:
                    st.error("❌ Please add at least one complete flashcard")
                else:
                    with st.spinner("Saving changes..."):
                        try:
                            if st.session_state.editing_set_id:
                                # Update existing set
                                set_id = st.session_state.editing_set_id
                                update_set_title(set_id, title)
                                
                                # Delete marked cards
                                for card_id in cards_to_delete:
                                    delete_card(card_id)
                                
                                # Update/add cards
                                for card in cards_to_save:
                                    image_url = card["existing_image_url"]
                                    
                                    # Upload new image if provided
                                    if card["image"]:
                                        image_url = upload_image_to_supabase(
                                            card["image"].getvalue(),
                                            card["image"].name
                                        )
                                    
                                    if card["id"]:
                                        # Update existing card
                                        update_card(card["id"], card["term"], card["definition"], image_url)
                                    else:
                                        # Add new card
                                        add_card(set_id, card["term"], card["definition"], image_url)
                                
                                st.success(f"✅ Updated '{title}'!")
                            else:
                                # Create new set
                                set_id = create_set(st.session_state.user_id, title)
                                
                                for card in cards_to_save:
                                    image_url = None
                                    if card["image"]:
                                        image_url = upload_image_to_supabase(
                                            card["image"].getvalue(),
                                            card["image"].name
                                        )
                                    add_card(set_id, card["term"], card["definition"], image_url)
                                
                                st.success(f"✅ Created '{title}' with {len(cards_to_save)} cards!")
                            
                            st.balloons()
                            st.cache_data.clear()
                            st.session_state.editing_set_id = None
                            st.session_state.new_cards_count = 0
                            
                        except Exception as e:
                            st.error(f"❌ Error saving: {str(e)}")
        
        # Add Card button OUTSIDE the form (at the bottom)
        st.markdown("---")
        if st.button("➕ Add Another Card", use_container_width=True, type="primary"):
            st.session_state.new_cards_count += 1
            st.rerun()
    
    # LIBRARY PAGE
    elif st.session_state.page == "library":
        st.title("My Flashcard Sets 📚")
        
        sets = get_user_sets(st.session_state.user_id)
        
        if not sets:
            st.info("📭 No sets yet. Create your first one!")
        else:
            for s in sets:
                with st.container():
                    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                    
                    with col1:
                        st.markdown(f"### {s['title']}")
                        st.caption(f"🎴 {s['card_count']} cards")
                    
                    with col2:
                        if st.button("✏️ Edit", key=f"edit{s['id']}", use_container_width=True):
                            st.session_state.editing_set_id = s['id']
                            st.session_state.page = "create"
                            st.session_state.new_cards_count = 0
                            st.cache_data.clear()
                            st.rerun()
                    
                    with col3:
                        if st.button("🎯 Practice", key=f"p{s['id']}", use_container_width=True):
                            st.session_state.selected_set_id = s['id']
                            st.session_state.page = "practice_mode"
                            st.session_state.practice_index = 0
                            st.session_state.show_answer = False
                            st.rerun()
                    
                    with col4:
                        if st.button("🗑️ Delete", key=f"del{s['id']}", use_container_width=True):
                            delete_set(s['id'])
                            st.rerun()
                    
                    st.markdown("---")
    
    # PRACTICE SELECTION
    elif st.session_state.page == "practice":
        st.title("Select a Set to Practice 🎯")
        
        sets = get_user_sets(st.session_state.user_id)
        
        if not sets:
            st.info("📭 No sets available. Create one first!")
        else:
            for s in sets:
                if st.button(
                    f"📚 {s['title']} • {s['card_count']} cards",
                    key=f"start{s['id']}",
                    use_container_width=True
                ):
                    st.session_state.selected_set_id = s['id']
                    st.session_state.page = "practice_mode"
                    st.session_state.practice_index = 0
                    st.session_state.show_answer = False
                    st.rerun()
    
    # PRACTICE MODE
    elif st.session_state.page == "practice_mode":
        cards = get_cards_by_set(st.session_state.selected_set_id)
        
        if not cards:
            st.error("❌ This set has no cards!")
            if st.button("⬅️ Back"):
                st.session_state.page = "practice"
                st.rerun()
        else:
            # Keyboard control instructions
            st.markdown("""
            <div style="background: rgba(255,255,255,0.1); padding: 10px; border-radius: 10px; margin-bottom: 10px;">
                <p style="color: white; margin: 0; text-align: center; font-size: 14px;">
                    ⌨️ <b>Keyboard Controls:</b> ← Previous | → Next | Space = Flip
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            # Progress bar
            progress = (st.session_state.practice_index + 1) / len(cards)
            st.progress(progress)
            st.caption(f"Card {st.session_state.practice_index + 1} of {len(cards)}")
            
            current = cards[st.session_state.practice_index]
            
            # Unique key for this render
            unique_key = f"card_{st.session_state.practice_index}_{st.session_state.show_answer}"
            
            # Display flashcard with CSS flip animation
            if not st.session_state.show_answer:
                # Front of card
                st.markdown(f"""
                <style>
                @keyframes flipToFront {{
                    from {{ transform: rotateY(180deg); }}
                    to {{ transform: rotateY(0deg); }}
                }}
                .flip-card-{unique_key} {{
                    animation: flipToFront 0.6s ease-out;
                }}
                </style>
                <div class="flashcard-container">
                    <div class="flashcard flip-card-{unique_key}">
                        <div class="flashcard-front">
                            <p style="font-size: 18px; color: #888; margin-bottom: 10px;">TERM</p>
                            <h1 style="margin: 0; color: #000000;">{current['term']}</h1>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                # Back of card with image
                if current.get('image_url'):
                    st.markdown(f"""
                    <style>
                    @keyframes flipToBack {{
                        from {{ transform: rotateY(-180deg); }}
                        to {{ transform: rotateY(0deg); }}
                    }}
                    .flip-card-{unique_key} {{
                        animation: flipToBack 0.6s ease-out;
                    }}
                    </style>
                    <div class="flashcard-container">
                        <div class="flashcard flip-card-{unique_key}" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);">
                            <div class="flashcard-back">
                                <p style="font-size: 18px; color: white; opacity: 0.9; margin-bottom: 10px;">DEFINITION</p>
                                <h1 style="margin: 10px 0; color: white;">{current['definition']}</h1>
                                <img src="{current['image_url']}" style="max-width: 100%; max-height: 250px; border-radius: 8px; margin-top: 15px;">
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <style>
                    @keyframes flipToBack {{
                        from {{ transform: rotateY(-180deg); }}
                        to {{ transform: rotateY(0deg); }}
                    }}
                    .flip-card-{unique_key} {{
                        animation: flipToBack 0.6s ease-out;
                    }}
                    </style>
                    <div class="flashcard-container">
                        <div class="flashcard flip-card-{unique_key}" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);">
                            <div class="flashcard-back">
                                <p style="font-size: 18px; color: white; opacity: 0.9; margin-bottom: 10px;">DEFINITION</p>
                                <h1 style="margin: 0; color: white;">{current['definition']}</h1>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
            
            # Add some spacing
            st.markdown("<br>", unsafe_allow_html=True)
            
            # Controls - Mobile optimized
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                if st.button("⬅️ Prev", disabled=st.session_state.practice_index == 0, use_container_width=True, key="prev_btn"):
                    st.session_state.practice_index -= 1
                    st.session_state.show_answer = False
                    st.rerun()
            
            with col2:
                if st.button("🔄 Flip", use_container_width=True, key="flip_btn"):
                    st.session_state.show_answer = not st.session_state.show_answer
                    st.rerun()
            
            with col3:
                if st.button("Next ➡️", disabled=st.session_state.practice_index >= len(cards) - 1, use_container_width=True, key="next_btn"):
                    st.session_state.practice_index += 1
                    st.session_state.show_answer = False
                    st.rerun()
            
            with col4:
                if st.button("🏁 Exit", use_container_width=True, key="exit_btn"):
                    st.session_state.page = "practice"
                    st.rerun()
            
            # Keyboard controls - MOVED TO AFTER BUTTONS
            st.components.v1.html(f"""
            <script>
            (function() {{
                const doc = window.parent.document;
                
                // Remove old listener
                if (window.streamlitKeyHandler) {{
                    doc.removeEventListener('keydown', window.streamlitKeyHandler);
                }}
                
                // New handler
                window.streamlitKeyHandler = function(e) {{
                    // Get all buttons in the page
                    const allButtons = Array.from(doc.querySelectorAll('button'));
                    
                    // Find buttons by text content
                    const prevBtn = allButtons.find(btn => btn.textContent.includes('Prev'));
                    const flipBtn = allButtons.find(btn => btn.textContent.includes('Flip'));
                    const nextBtn = allButtons.find(btn => btn.textContent.includes('Next'));
                    
                    if (e.key === 'ArrowLeft') {{
                        e.preventDefault();
                        if (prevBtn && !prevBtn.disabled) {{
                            prevBtn.click();
                        }}
                    }}
                    else if (e.key === 'ArrowRight') {{
                        e.preventDefault();
                        if (nextBtn && !nextBtn.disabled) {{
                            nextBtn.click();
                        }}
                    }}
                    else if (e.key === ' ') {{
                        e.preventDefault();
                        if (flipBtn) {{
                            flipBtn.click();
                        }}
                    }}
                }};
                
                // Add listener
                doc.addEventListener('keydown', window.streamlitKeyHandler);
            }})();
            </script>
            """, height=0)
