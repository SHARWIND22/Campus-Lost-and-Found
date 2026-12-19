"""AI-assisted item matching using TF-IDF vectors and cosine similarity.

Each report is converted into a weighted text document. Item names, categories,
colours and locations carry more weight than free-text descriptions. scikit-learn
builds a TF-IDF matrix for a source report and its candidate reports, and cosine
similarity produces a 0–100% closeness score. A score is a review prompt only:
it never proves ownership and never approves a claim automatically.
"""

from __future__ import annotations

from difflib import SequenceMatcher

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from models.database import get_db
from models.item import Item

MATCH_THRESHOLD = 0.18
NOTIFY_THRESHOLD = 0.28
DEFAULT_LIMIT = 5

GENERIC_WORDS = {
    "the", "and", "with", "for", "from", "near", "inside", "outside", "front", "back",
    "block", "college", "campus", "building", "area", "main", "floor", "ground", "road",
    "was", "were", "this", "that", "have", "has", "had", "are", "is", "it", "its", "my",
    "lost", "found", "left", "kept", "somewhere", "around", "very", "black", "white",
}


def _clean(value) -> str:
    return " ".join(str(value or "").lower().split())


def _weighted_document(item) -> str:
    """Create a field-weighted document while keeping every field comparable."""
    name = _clean(item["name"])
    category = _clean(item["category"]).replace("&", " ")
    colour = _clean(item["color"])
    location = _clean(item["location"])
    description = _clean(item["description"])

    # Only the five public comparison fields are used. Private identifying
    # details never influence matching and are never shown to other students.
    blocks = []
    if name:
        blocks.append((name + " ") * 4)
    if category:
        blocks.append((category + " ") * 3)
    if colour:
        blocks.append((colour + " ") * 2)
    if location:
        blocks.append((location + " ") * 2)
    if description:
        blocks.append((description + " ") * 2)
    return " ".join(blocks).strip()


def _keywords(value, ignore_generic: bool = True) -> set[str]:
    words = []
    for raw in _clean(value).replace("/", " ").replace("-", " ").replace(",", " ").split():
        word = "".join(ch for ch in raw if ch.isalnum())
        if len(word) < 3:
            continue
        if ignore_generic and word in GENERIC_WORDS:
            continue
        words.append(word)
    return set(words)


def _signals(source, candidate) -> list[dict]:
    """Human-readable comparison cues shown alongside the similarity score."""
    signals: list[dict] = []

    same_category = _clean(source["category"]) == _clean(candidate["category"])
    signals.append(
        {
            "key": "category",
            "matched": same_category,
            "label": "Same category" if same_category else "Different category",
            "icon": "bi-tags",
        }
    )

    source_colour = _clean(source["color"])
    candidate_colour = _clean(candidate["color"])
    colour_match = source_colour == candidate_colour
    if not colour_match:
        colour_match = bool(_keywords(source_colour, False) & _keywords(candidate_colour, False))
    signals.append(
        {
            "key": "colour",
            "matched": colour_match,
            "label": "Colour aligns" if colour_match else "Colour differs",
            "icon": "bi-palette",
        }
    )

    source_location = _clean(source["location"])
    candidate_location = _clean(candidate["location"])
    location_match = source_location == candidate_location or bool(
        _keywords(source_location) & _keywords(candidate_location)
    )
    signals.append(
        {
            "key": "location",
            "matched": location_match,
            "label": "Location aligns" if location_match else "Location differs",
            "icon": "bi-geo-alt",
        }
    )

    source_name = _clean(source["name"])
    candidate_name = _clean(candidate["name"])
    name_ratio = SequenceMatcher(None, source_name, candidate_name).ratio()
    name_match = name_ratio >= 0.62 or bool(_keywords(source_name, False) & _keywords(candidate_name, False))
    signals.append(
        {
            "key": "name",
            "matched": name_match,
            "label": "Name is similar" if name_match else "Name differs",
            "icon": "bi-type",
        }
    )

    shared_description = _keywords(source["description"]) & _keywords(candidate["description"])
    description_match = len(shared_description) >= 2
    signals.append(
        {
            "key": "description",
            "matched": description_match,
            "label": "Description keywords align" if description_match else "Few shared keywords",
            "icon": "bi-chat-left-text",
        }
    )
    return signals


def compute_matches(source, candidates, limit: int = DEFAULT_LIMIT, threshold: float = MATCH_THRESHOLD) -> list[dict]:
    """Rank candidate reports against a source report using TF-IDF cosine similarity."""
    candidates = list(candidates or [])
    if not candidates:
        return []

    documents = [_weighted_document(source)] + [_weighted_document(candidate) for candidate in candidates]
    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9]+\b",
            max_features=12000,
        )
        matrix = vectorizer.fit_transform(documents)
    except ValueError:
        # Empty vocabulary (for example a report containing only stop words or digits).
        return []

    scores = cosine_similarity(matrix[0:1], matrix[1:]).ravel()
    ranked = sorted(
        zip(candidates, scores),
        key=lambda pair: (float(pair[1]), pair[0]["event_date"]),
        reverse=True,
    )

    results = []
    for candidate, raw_score in ranked:
        score = max(0.0, min(float(raw_score), 1.0))
        if score < threshold:
            continue
        results.append(
            {
                "item": candidate,
                "score": round(score, 4),
                "percent": int(round(score * 100)),
                "signals": _signals(source, candidate),
            }
        )
        if limit and len(results) >= limit:
            break
    return results


def find_matches(item, limit: int = DEFAULT_LIMIT, threshold: float = MATCH_THRESHOLD) -> list[dict]:
    """Find potential matches for a single report against open opposite-type reports."""
    if item is None:
        return []
    candidates = Item.candidates_for_matching(item)
    return compute_matches(item, candidates, limit=limit, threshold=threshold)


def match_overview(user_id: int, limit_per_item: int = 6, threshold: float = MATCH_THRESHOLD) -> tuple[list[dict], int]:
    """Return matching groups for a student's open reports and the total match count."""
    own_items = Item.get_user_items(user_id, statuses=("open",))
    if not own_items:
        return [], 0

    open_reports = [
        report
        for report in Item.list_items({"include_archived": True}, page=None)[0]
        if report["status"] in {"open", "pending_claim"}
    ]

    grouped = []
    total = 0
    for own in own_items:
        candidates = [
            candidate
            for candidate in open_reports
            if candidate["type"] != own["type"] and candidate["user_id"] != own["user_id"]
        ]
        matches = compute_matches(own, candidates, limit=limit_per_item, threshold=threshold)
        if matches:
            grouped.append({"item": own, "matches": matches})
            total += len(matches)
    return grouped, total


def process_new_item_matches(item_id: int, limit: int = 3, notify_threshold: float = NOTIFY_THRESHOLD) -> int:
    """Alert both reporters when a newly submitted report has strong potential matches."""
    from services.notification import create_notification

    item = Item.get_by_id(item_id)
    if item is None or item["status"] not in {"open", "pending_claim"}:
        return 0
    candidates = Item.candidates_for_matching(item)
    matches = compute_matches(item, candidates, limit=limit, threshold=notify_threshold)
    db = get_db()
    created = 0
    for match in matches:
        other = match["item"]
        pairs = (
            (item["user_id"], item["id"], other["id"], other, item),
            (other["user_id"], other["id"], item["id"], item, other),
        )
        for user_id, own_id, matched_id, matched_item, own_item in pairs:
            cursor = db.execute(
                """
                INSERT OR IGNORE INTO match_alerts (user_id, item_id, matched_item_id, score)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, own_id, matched_id, match["score"]),
            )
            if cursor.rowcount:
                created += 1
                create_notification(
                    user_id,
                    "Potential match found",
                    f"“{matched_item['name']}” looks similar to your {own_item['type']} report "
                    f"“{own_item['name']}” ({match['percent']}% similarity). Review the details — "
                    "a similarity score alone does not confirm ownership.",
                    "match",
                    f"/items/{matched_item['id']}",
                    commit=False,
                )
    if created:
        db.commit()
    return created
