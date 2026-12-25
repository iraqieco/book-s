import json
import re
import urllib.parse
import urllib.request

# إعدادات المكتبة
MAX_PENDING_ADD = 20  # عدد الكتب الجديدة في كل تشغيل

CATEGORIES = {
    "الدينية": ["تفسير", "حديث", "فقه", "عقيدة", "سيرة", "أصول", "القرآن", "إسلام"],
    "العلمية": ["فيزياء", "كيمياء", "أحياء", "رياضيات", "طب", "فلك", "نبات", "حيوان", "علوم", "هندسة"],
    "التاريخ": ["تاريخ", "حضارة", "دولة", "خلافة", "تراجم", "آثار", "فتوح", "عصر"],
    "الجغرافيا": ["جغرافيا", "خرائط", "رحلات", "بلدان", "أطلس", "مناخ", "تضاريس", "معجم البلدان"]
}

BLOCKLIST = ["رواية", "قصة", "قصص", "ديوان", "شعر", "مسرحية", "حكايات", "أشعار", "خيال"]

def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def has_arabic(text):
    if not text:
        return False
    arabic_chars = len(re.findall(r'[\u0600-\u06FF]', text))
    return arabic_chars >= 3

def classify_book(title, subject):
    full_text = f"{title} {subject}"
    for bad in BLOCKLIST:
        if bad in full_text:
            return None
    for cat, keywords in CATEGORIES.items():
        for kw in keywords:
            if kw in full_text:
                return cat
    return None

def is_translated(title, creator, description):
    text = f"{title} {creator} {description}"
    markers = ["ترجمة", "تعريب", "نقلها إلى العربية", "ترجمه", "المترجم"]
    return any(m in text for m in markers)

def fetch_from_archive():
    approved = load_json("books.json")
    pending = load_json("pending.json")
    rejected = load_json("rejected.json")

    existing_ids = {b["id"] for b in approved} | {b["id"] for b in pending} | set(rejected)

    # استعلام عن النصوص العربية في Internet Archive
    query = 'mediatype:texts AND (language:ara OR language:Arabic)'
    params = {
        "q": query,
        "fl[]": ["identifier", "title", "creator", "year", "subject", "description"],
        "sort[]": "downloads desc",
        "rows": 100,
        "page": 1,
        "output": "json"
    }
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params, doseq=True)

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    docs = data.get("response", {}).get("docs", [])
    added = 0

    for doc in docs:
        if added >= MAX_PENDING_ADD:
            break

        book_id = doc.get("identifier", "")
        if not book_id or book_id in existing_ids:
            continue

        title = doc.get("title", "")
        if isinstance(title, list):
            title = " ".join(title)

        if not has_arabic(title):
            continue

        creator = doc.get("creator", "غير معروف")
        if isinstance(creator, list):
            creator = "، ".join(creator)

        subject = doc.get("subject", "")
        if isinstance(subject, list):
            subject = " ".join(subject)

        desc = doc.get("description", "")
        if isinstance(desc, list):
            desc = " ".join(desc)

        category = classify_book(title, subject)
        if not category:
            continue

        pending.append({
            "id": book_id,
            "title": title.strip(),
            "author": creator.strip(),
            "year": str(doc.get("year", "")),
            "category": category,
            "is_translated": is_translated(title, creator, desc),
            "source_url": f"https://archive.org/details/{book_id}",
            "cover_url": f"https://archive.org/services/img/{book_id}"
        })
        existing_ids.add(book_id)
        added += 1

    save_json("pending.json", pending)
    print(f"تمت إضافة {added} كتابًا إلى قائمة الانتظار.")

if __name__ == "__main__":
    fetch_from_archive()
