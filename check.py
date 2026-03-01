import google.generativeai as genai

# PASTE YOUR NEW KEY HERE
API_KEY = "AIzaSyCyXehE5vuhN8_wN8U4mWZ_sJVUTpaYx8s" 

genai.configure(api_key=API_KEY)

print("--- ASKING GOOGLE FOR AVAILABLE BRAINS ---")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"AVAILABLE: {m.name}")
except Exception as e:
    print(f"ERROR: {e}")
print("------------------------------------------")