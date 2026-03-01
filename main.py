import os
import config
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel
from mistralai import Mistral  
import memory_manager as brain 
import datetime
from ddgs import DDGS
from youtube_search import YoutubeSearch

# 1. SETUP
api_key = config.AI_KEY
client = Mistral(api_key=api_key) 
MODEL_NAME = "mistral-small-latest"

app = FastAPI()

# --- THE SUMMARIZER AGENT (Your Idea!) ---
def analyze_and_save(user_text, ai_text):
    """
    This runs in the background. It reads the raw conversation,
    extracts the main point, and saves ONLY the summary.
    """
    print("🧠 [Background] Analyzing conversation for memories...")
    
    # 1. Ask Mistral to summarize
    prompt = f"""
    Analyze this interaction and extract the Key Fact or User Preference.
    If it is just small talk (Hello, thanks), output: "IGNORE"
    
    User: {user_text}
    AI: {ai_text}
    
    Format: Just the fact. (e.g., "User is studying Machine Learning.")
    """
    
    try:
        response = client.chat.complete(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}]
        )
        summary = response.choices[0].message.content.strip()
        
        # 2. Save only if it's meaningful
        if "IGNORE" not in summary:
            brain.save_long_term_memory(summary)
            print(f"✅ [Memory Saved] {summary}")
        else:
            print(f"❌ [Memory Ignored] Small talk.")
            
    except Exception as e:
        print(f"⚠️ Memory Error: {e}")

# --- SEARCH TOOL ---
def search_web(query: str):
    try:
        search_term = f"{query} news"
        with DDGS() as ddgs:
            results = list(ddgs.text(search_term, max_results=3, backend="lite"))
            if results:
                return "\n".join([f"- {r['title']}: {r['body']}" for r in results])
    except:
        return "No news found."
    return "No news found."

class UserRequest(BaseModel):
    prompt: str
    user_id: str = "user_1"
    location: str = "Unknown"

SYSTEM_INSTRUCTION = """
You are Aura. 
- Answer directly and helpfully.
- If [WEB SEARCH RESULTS] are present, summarize them.
- DO NOT output fake commands.

VALID COMMANDS:
- CMD: PLAY_VIDEO | query
- CMD: PLAY_SPOTIFY | song
- CMD: OPEN_APP | app
- CMD: CALL | name
- CMD: REMIND | seconds | task
"""

# --- CHAT FUNCTION (Now with Background Tasks) ---
@app.post("/chat")
def chat(request: UserRequest, background_tasks: BackgroundTasks):
    user_input = request.prompt.strip()
    
    # 1. CONTEXT & MEMORY
    now = datetime.datetime.now()
    current_time = now.strftime("%I:%M %p")
    long_term = brain.search_long_term_memory(user_input)
    
    # 2. DECIDE: SEARCH OR TALK?
    # List of temporary topics we don't need to summarize
    temp_topics = ["news", "weather", "time", "price", "stock", "play", "call", "open"]
    is_temporary = any(t in user_input.lower() for t in temp_topics)
    
    web_data_context = ""
    if is_temporary:
        print(f"🔎 Temporary topic. Searching...")
        search_result = search_web(user_input)
        if "No news found" not in search_result:
            web_data_context = f"\n[WEB SEARCH RESULTS]:\n{search_result}\n"

    # 3. BUILD PROMPT FOR RESPONSE
    context_block = f"""
    CONTEXT:
    - Time: {current_time}
    - Memories: {long_term}
    {web_data_context}
    """
    
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTION + "\n" + context_block}]
    messages.extend(brain.get_recent_chat_history())
    messages.append({"role": "user", "content": user_input})

    # 4. GET AI REPLY
    try:
        chat_response = client.chat.complete(
            model=MODEL_NAME,
            messages=messages
        )
        ai_reply = chat_response.choices[0].message.content
        brain.update_short_term_memory(user_input, ai_reply)

        # 5. SMART SAVE (THE MAGIC PART)
        # If it's NOT temporary (like News), we schedule the summarizer
        if not is_temporary:
            # We add this task to run AFTER the reply is sent, so it doesn't slow down the app
            background_tasks.add_task(analyze_and_save, user_input, ai_reply)

        # 6. PARSE COMMANDS (Standard Logic)
        action_command = None
        parameter = None
        
        if "CMD: PLAY_SPOTIFY" in ai_reply:
            parts = ai_reply.split("|")
            action_command = "PLAY_SPOTIFY"
            parameter = parts[1].strip()
            ai_reply = "Playing song."
            
        elif "CMD: PLAY_VIDEO" in ai_reply:
             parts = ai_reply.split("|")
             query = parts[1].strip()
             if any(w in user_input.lower() for w in ["video", "youtube", "watch"]):
                 try:
                     results = YoutubeSearch(query, max_results=1).to_dict()
                     if results:
                         action_command = "PLAY_VIDEO"
                         parameter = f"ID:{results[0]['id']}"
                         ai_reply = "Playing video."
                 except: pass
             else:
                 ai_reply = ai_reply.replace(f"CMD: PLAY_VIDEO | {query}", "").strip()

        elif "CMD: OPEN_APP" in ai_reply:
            parts = ai_reply.split("|")
            action_command = "OPEN_APP"
            parameter = parts[1].strip()
            ai_reply = f"Opening {parameter}."

        elif "CMD: REMIND" in ai_reply:
            parts = ai_reply.split("|")
            if len(parts) > 2:
                seconds = parts[1].strip()
                task = parts[2].strip()
                action_command = "SET_REMINDER"
                parameter = f"{seconds}|{task}"
                ai_reply = f"Reminder set."
                # Reminders are special, save them immediately
                brain.save_long_term_memory(f"Reminder: {task} set on {datetime.datetime.now().strftime('%b %d')}")

        return {"reply": ai_reply, "action": action_command, "parameter": parameter}

    except Exception as e:
        print(f"Error: {e}")
        return {"reply": "System Error.", "action": None, "parameter": None}