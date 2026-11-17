"""Download Noto Sans Devanagari Bold into assets/fonts (needed for Hindi captions on Linux/Mac)."""
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts/"
       "NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Bold.ttf")
dest = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSansDevanagari-Bold.ttf"
dest.parent.mkdir(parents=True, exist_ok=True)
urllib.request.urlretrieve(URL, dest)
print("saved", dest)
