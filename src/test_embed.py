from google import genai

client = genai.Client(api_key="AQ.Ab8RN6IVQ32T3GboDesQd7IGbe2vDYwV_ZTmoP0O3tmzB21Fug")

response = client.models.embed_content(
    model="gemini-embedding-001",
    contents="How do I reset my password?"
)

print(response)