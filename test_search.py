from duckduckgo_search import DDGS

print("Testing DuckDuckGo Lite Mode...")

try:
    with DDGS() as ddgs:
        # backend="lite" is the secret to fixing "0 results"
        results = list(ddgs.text("news about sankranthi", max_results=3, backend="lite"))
        
        if results:
            print("✅ IT WORKS! Here is what I found:")
            for r in results:
                print(f"- {r['title']}")
        else:
            print("❌ Still 0 results. (Your IP might be temporarily banned)")

except Exception as e:
    print(f"❌ Error: {e}")