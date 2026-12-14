from contextlib import closing
from statistics import quantiles
from app.database.connection import get_db_connection


# Type abstraction hierarchy
class GenreTAH:
    def __init__(self):
        self.genre_map = {}  # genre_name -> parent_name
        self.load_hierarchy()

    # Load TAH from the Genre table
    def load_hierarchy(self):
        try:
            with closing(get_db_connection()) as connection:
                with closing(connection.cursor()) as cursor:
                    cursor.execute("""
                        SELECT
                            Child.genre_name AS child,
                            Parent.genre_name AS parent
                        FROM Genres Child
                        LEFT JOIN Genres Parent ON Child.genre_parent_id = Parent.genre_id
                        """)
                    for child, parent in cursor.fetchall():
                        self.genre_map[child] = parent
        except Exception:
            # Fallback if DB isn't ready during init
            pass

    # Returns all ancestors of a genre, nearest first
    def get_ancestors(self, genre):
        ancestors = []
        current = genre
        while self.genre_map.get(current):
            current = self.genre_map[current]
            ancestors.append(current)
        return ancestors

    # Wu-Palmer distance in [0, 1], with top-level genres at depth 1.
    # A descendant of the target counts as an exact match.
    def distance(self, target, actual):
        if not actual:
            return 1.0

        path_t = [target, *self.get_ancestors(target)][::-1]  # root first
        path_a = [actual, *self.get_ancestors(actual)][::-1]

        shared = 0
        for t, a in zip(path_t, path_a):
            if t != a:
                break
            shared += 1

        if shared == len(path_t):
            return 0.0
        return 1.0 - 2 * shared / (len(path_t) + len(path_a))


def to_number(value):
    """Return value as a float, or None if it is missing or unparsable."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_year(date):
    """Year from a date object or a 'YYYY-MM-DD' string, or None."""
    return to_number(str(date)[:4]) if date else None


# Review scores are constrained to 1-5, so the rating span is fixed
RATING_SPAN = 5 - 1


def robust_span(values):
    """5th-to-95th percentile range, so one extreme book can't set the scale."""
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return 0.0
    cuts = quantiles(values, n=20, method="inclusive")
    return cuts[-1] - cuts[0]


# Scale of each numeric attribute across the whole catalog
def load_spans():
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor()) as cursor:
            cursor.execute("SELECT msrp, publication_date, page_count FROM Books")
            rows = cursor.fetchall()

    return {
        "price": robust_span([to_number(msrp) for msrp, _, _ in rows]),
        "year": robust_span([to_year(date) for _, date, _ in rows]),
        "rating": RATING_SPAN,
        # page_count defaults to 0 in the schema, which means unknown
        "page_count": robust_span([to_number(p) or None for _, _, p in rows]),
    }


def numeric_distance(value, goal, span, kind):
    """kind: 'max' (upper bound), 'min' (lower bound) or 'target'."""
    if value is None:
        return 1.0

    diff = value - goal
    if kind == "max":
        diff = max(diff, 0.0)
    elif kind == "min":
        diff = max(-diff, 0.0)
    else:
        diff = abs(diff)

    if not span:  # every book has the same value
        return float(diff > 0)
    return min(diff / span, 1.0)


# Mean distance over the relaxed attributes: 0 is a perfect match, 1 is worst
def score_alternative(book, target_params, relaxation_flags, genre_tah, spans):
    distances = []

    # flag, target param, span key, the book's value, kind
    numeric = [
        ("relax_price", "max_price", "price",
         to_number(book.get("msrp")), "max"),
        ("relax_year", "publication_year", "year",
         to_year(book.get("publication_date")), "target"),
        ("relax_rating", "min_rating", "rating",
         to_number(book.get("rating")) or None, "min"),
        ("relax_page_count", "page_count", "page_count",
         to_number(book.get("page_count")) or None, "target"),
    ]

    for flag, param, key, value, kind in numeric:
        goal = to_number(target_params.get(param))
        # No usable search value means there is nothing to compare against
        if relaxation_flags.get(flag) and goal is not None:
            distances.append(numeric_distance(value, goal, spans[key], kind))

    target_genre = target_params.get("genre")
    if relaxation_flags.get("relax_genre") and target_genre not in (None, "", "All"):
        distances.append(genre_tah.distance(target_genre, book.get("genre")))

    return sum(distances) / len(distances) if distances else 0.0


def rank_alternatives(formatted_alternatives, exact_isbns, target_params, relaxation_flags):
    genre_tah = GenreTAH()
    spans = load_spans()
    scored_alternatives = []

    for book in formatted_alternatives:
        if book["isbn"] not in exact_isbns:
            book["similarity_score"] = score_alternative(
                book, target_params, relaxation_flags, genre_tah, spans
            )
            scored_alternatives.append(book)

    scored_alternatives.sort(key=lambda x: x["similarity_score"])
    return scored_alternatives