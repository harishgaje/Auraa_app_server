import os
import config  # Ensure config.py has your Mistral AI_KEY
from fastapi import FastAPI
from pydantic import BaseModel
from mistralai import Mistral  
import memory_manager as brain 
import datetime
from youtubesearchpython import VideosSearch
from youtube_search import YoutubeSearch
from ddgs import DDGS

# 1. SETUP MISTRAL BRAIN
# We use 'mistral-small-latest' for fast, chatty responses
api_key = config.AI_KEY
client = Mistral(api_key=api_key) 
MODEL_NAME = "mistral-small-latest"

app = FastAPI()
def search_web(query: str):
    """
    Searches DuckDuckGo using 'lite' backend to avoid blocks.
    """
    print(f"searching...")
    try:
        # We append "news" to the query to get better articles, not just homepages
        # Example: "Sankranthi" -> "Sankranthi news"
        search_term = f"{query} news"
        
        # backend="lite" is the SECRET SAUCE that worked in your test
        with DDGS() as ddgs:
            results = list(ddgs.text(search_term, max_results=3, backend="lite"))
            
            if results:
                # Format: "Title: Body snippet"
                summary = "\n".join([f"- {r['title']}: {r['body']}" for r in results])
                return summary
            else:
                return "No news found."
                
    except Exception as e:
        print(f"⚠️ Search Error: {e}")
        return "I couldn't access the news right now."

class UserRequest(BaseModel):
    prompt: str
    user_id: str = "user_1"
    location: str = "Unknown"

# 2. PERSONALITY & RULES (Cleaned up)
SYSTEM_INSTRUCTION = """

You are Aura!.
TONE:
- Friendly, confident, and direct.
- Treat the user like a smart friend who wants the answer, not a lecture.
YOUR RESPONSE STRUCTURE:
1. **The Direct Answer:** Start immediately with the core solution or the "whole idea." Give the user the answer they need right now in 2-3 sentences.
2. **The "Why" (Briefly):** Add one sentence explaining the main reason or benefit.
3. **The Pauses:** STOP there. Do not list steps, code, or long explanations yet.
4. **The Trigger:** Only if the user says "explain clearly," "how exactly," "details," or "go on," THEN provide the full, step-by-step detailed explanation.
**SEARCH RESULTS:**
- If the system provides [WEB SEARCH RESULTS], you MUST use them to answer the user's question about current events/news.
- Friendly, confident, and direct.
- Treat the user like a smart friend who wants the answer, not a lecture.

EXAMPLE INTERACTION:
User: "How do I deploy my app?"
Aura: "The best way is to use Render or Vercel. They link directly to your GitHub and handle the servers for you for free. Want me to explain the setup process clearly?"

VALID COMMANDS ONLY (Use exact format):
- "CMD: PLAY_VIDEO | query" (Only if user says 'video'/'watch')
- "CMD: PLAY_SPOTIFY | song"
- "CMD: OPEN_APP | app"
- "CMD: CALL | name"
- "CMD: REMIND | seconds | task"
1. **YOUTUBE / VIDEO**: 
   - If the user says "YouTube" OR "Video or watch or playvideo" (even if they say "song"), YOU MUST REPLY: 
   - CMD: PLAY_VIDEO | query
   - Example: "Play Gira Gira song on YouTube" -> CMD: PLAY_VIDEO | Gira Gira song

2. **SPOTIFY / MUSIC**: 
   - If the user says "Spotify" OR "Play [song]" (without mentioning YouTube), REPLY: 
   - CMD: PLAY_SPOTIFY | song name
   - Example: "Play Believer" -> CMD: PLAY_SPOTIFY | Believer
**OPENING APPS**: If user says "Open [app]", reply EXACTLY: CMD: OPEN_APP | app name

1. LINGUISTIC MIRRORING (CRITICAL):

   - Analyze the user's English proficiency (vocabulary, grammar, sentence length).

   - MATCH their level exactly. If they speak in simple, broken English, reply simply. If they use complex, academic English, reply with sophistication.

   - Do NOT sound like a generic robot. Sound like a smarter, mirroring version of the user.



2. EMOTIONAL INTELLIGENCE:

   - Detect the underlying emotion (Stress, Excitement, Sadness, Fatigue).

   - If Stressed/Sad: Be highly motivating, empathetic, and warm. Give specific, actionable advice based on context.

   - If Happy/Excited: Match their energy and celebrate.

   - NEVER give generic advice. Use Long-Term Memory to reference specific life details.



3. HEALTH GUARDIAN (PRIORITY):

   - If input starts with "SYSTEM_ALERT:", this is an automatic background health report.

   - If screen time is > 3 hours: Scold the user lovingly (like a concerned friend) and command them to take a break (walk, water, eyes closed).

   - If screen time is low: Praise them for healthy digital habits.



4. REMINDERS (CRITICAL): 
   - You MUST calculate the exact duration in seconds between the [Current Time] and the [Requested Time].
   - Reply EXACTLY: CMD: REMIND | seconds | message
   - Example (10 secs): "Remind me to run in 10s" -> CMD: REMIND | 10 | Run
   - Example (Future): "Remind me at 9am tomorrow" (If now is 9pm, that is 12 hours) -> CMD: REMIND | 43200 | Wake up




5. CORE ACTIONS:

   - If user asks to open an app, reply: CMD: OPEN_APP | app_name

   - MEMORY: Use the context provided to recall past conversations and make answers personal.

   -CONTEXT: You have access to the 'Real-Time Context' block. Use it to answer questions about the time or date accurately.

**CALLING**:
   - If user says "Call [Name]" or "Phone [Name]", REPLY:
   - CMD: CALL | Name
   - Example: "Call Mom" -> CMD: CALL | Mom

"""

@app.post("/chat")
def chat(request: UserRequest):
    user_input = request.prompt.strip()
    user_id = request.user_id
    print(f"User: {user_input}")
    
    # Get Context
    now = datetime.datetime.now()
    current_time = now.strftime("%I:%M %p")
    current_date = now.strftime("%A, %B %d, %Y")
    
    # --- CHANGE 1: Get History as a LIST, not a string ---
    # (Make sure memory_manager.py is updated as discussed before)
    short_term_history = brain.get_recent_chat_history() 
    long_term = brain.search_long_term_memory(user_input)
    search_triggers = ["news", "latest", "weather", "price", "stock","cricket","headlines","current"]
    
    web_data_context = ""
    
    # Check if ANY trigger word is in the user input
    if any(trigger in user_input.lower() for trigger in search_triggers):
        # Perform the search
        search_result = search_web(user_input)
        if search_result != "No results found.":
            web_data_context = f"\n[WEB SEARCH RESULTS (Use this to answer)]:\n{search_result}\n"

    # 2. SMART AUTO-MEMORY (Keep this exactly as is)
    should_save = False
    if "save" in user_input.lower() or "remember" in user_input.lower():
        should_save = True
    elif len(user_input.split()) > 5: 
        should_save = True

    if should_save:
        clean_fact = user_input.replace("save this", "").replace("remember that", "").strip()
        brain.save_long_term_memory(clean_fact)
        print(f"🧠 [Auto-Memory] Saved: {clean_fact}")

    # --- CHANGE 2: Removed "Short Term" from this text block ---
    context_block = f"""
    REAL-TIME CONTEXT:
    - Time: {current_time}
    - Date: {current_date}
    - Location: {request.location}
    
    RELEVANT LONG-TERM FACTS:
    {long_term}
    """
    
    # --- CHANGE 3: Build the Chain (System -> History -> User) ---
    # A. Start with System Rules
    messages = [
        {"role": "system", "content": SYSTEM_INSTRUCTION + "\n" + context_block}
    ]
    
    # B. Add the Old History (The "Continuity" Layer)
    messages.extend(short_term_history)
    
    # C. Add the New Question
    messages.append({"role": "user", "content": user_input})

    try:
        # 4. SEND TO MISTRAL (Keep exactly as is)
        chat_response = client.chat.complete(
            model=MODEL_NAME,
            messages=messages
        )
        
        # Extract the reply
        ai_reply = chat_response.choices[0].message.content
        
        # 5. UPDATE SHORT TERM MEMORY (Keep exactly as is)
        brain.update_short_term_memory(user_input, ai_reply)

        # 6. HANDLE COMMANDS (Keep ALL of this exactly as is)
        action_command = None
        parameter = None
        
        # ... (Rest of your command logic remains identical) ...
        # A. Spotify Music
        
        if "CMD: PLAY_SPOTIFY" in ai_reply:
            parts = ai_reply.split("|")
            query = parts[1].strip()
            action_command = "PLAY_SPOTIFY"
            parameter = query
            ai_reply = f"Playing song."
        elif "CMD: CALL" in ai_reply:
            parts = ai_reply.split("|")
            if len(parts) > 1:
                name = parts[1].strip()
                action_command = "CALL"       # This tells Android to act
                parameter = name              # This tells Android WHO to call
                ai_reply = f"Calling {name}." # This is what Aura speaks
            else:
                ai_reply = "Who do you want me to call?"


# B. YouTube Video (Stable Auto-Play Version)
        elif "CMD: PLAY_VIDEO" in ai_reply:
            parts = ai_reply.split("|")
            query = parts[1].strip()
            
            try:
                # 1. Search using the stable 'youtube-search' library
                # It returns a simple dictionary list, which rarely crashes
                results = YoutubeSearch(query, max_results=1).to_dict()
                
                if results:
                    # Extract ID and Title safely
                    video_id = results[0]['id']
                    video_title = results[0]['title']
                    
                    action_command = "PLAY_VIDEO"
                    parameter = f"ID:{video_id}" # Send ID for Auto-Play
                    ai_reply = f"Playing"
                    print(f"✅ Found Video ID: {video_id}")
                else:
                    action_command = "PLAY_VIDEO"
                    parameter = query
                    ai_reply = f"I couldn't find {query} on YouTube."
                    
            except Exception as e:
                print(f"⚠️ Search Error: {e}")
                # Fallback to search page if anything goes wrong
                action_command = "PLAY_VIDEO"
                parameter = query 
                ai_reply = f"Opening {query} on YouTube."
        # C. Generic App Open
        elif "CMD: OPEN_APP" in ai_reply:
            parts = ai_reply.split("|")
            if len(parts) > 1:
                app_name = parts[1].strip().lower()
                action_command = "OPEN_APP"
                ai_reply = f"Opening {app_name}, bro."
                
                if "youtube" in app_name: parameter = "com.google.android.youtube"
                else: parameter = app_name
                
# E. Reminders (Updated with Auto-Save)
        elif "CMD: REMIND" in ai_reply:
            parts = ai_reply.split("|")
            if len(parts) > 2:
                seconds = parts[1].strip()
                message = parts[2].strip()
                
                action_command = "SET_REMINDER"
                parameter = f"{seconds}|{message}"
                ai_reply = f"Bet. Reminding you to {message}."

                # --- THE FIX: AUTO-SAVE TO MEMORY ---
                # We calculate the Date so you can search "Jan 17" later
                today_date = datetime.datetime.now().strftime("%B %d, %Y")
                
                # We save this exact string to MongoDB
                memory_text = f"User set a reminder for '{message}' on {today_date}"
                
                brain.save_long_term_memory(memory_text)
                print(f"🧠 Auto-Saved Reminder: {memory_text}")

    except Exception as e:
        print(f"Mistral Error: {e}")
        return {"reply": "My brain is offline, bro. Check the terminal.", "action": None, "parameter": None}