from google import genai

client = genai.Client(api_key="AQ.Ab8RN6JhgJUKC22IQ__WMdMJDr50YH1XFoOyy20qTL8aYBDvsg")

for model in client.models.list():
    print(model.name)