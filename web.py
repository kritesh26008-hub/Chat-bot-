"""Website analysis tools"""
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

def fetch_and_analyze(url: str, timeout=15) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; CodingAgent/1.0)"}
        r = requests.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        
        title = soup.title.string if soup.title else "No title"
        text = soup.get_text(separator="\n", strip=True)[:4000]
        links = [a.get("href") for a in soup.find_all("a", href=True)][:20]
        forms = len(soup.find_all("form"))
        
        result = f"URL: {url}\nStatus: {r.status_code}\nTitle: {title}\nForms: {forms}\n\n"
        result += "Sample links:\n" + "\n".join(str(l) for l in links[:10]) + "\n\n"
        result += "Text content (truncated):\n" + text
        return result
    except Exception as e:
        return f"Failed to fetch {url}: {e}"
