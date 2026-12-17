"""Module: ticker / ingestion / dedupe

Drops articles already seen, by a stable key, before they reach AI classification.
Scope: example fixture
"""
import hashlib

# Characters removed before hashing so trivial edits do not create a new key.
_NOISE = " \t\n"


def article_key(url, title):
    """Purpose:  Build the de-duplication key for one article.
    Inputs:   url - canonical article URL; title - article title.
    Output:   hex SHA-256 of the normalised url and title.
    Errors:   none.
    Security: SHA-256, not MD5 or SHA-1 (OWASP A04).
    Scope:    example fixture
    """
    # Normalise both parts so spacing and case do not matter.
    text = (url.strip().lower() + "|" + title.strip(_NOISE).lower()).encode("utf-8")
    # Stable, collision-resistant key.
    return hashlib.sha256(text).hexdigest()


def drop_seen(articles, seen_keys):
    """Purpose:  Keep only articles whose key has not been seen.
    Inputs:   articles - list of dicts with url and title; seen_keys - set of keys already stored.
    Output:   list of new articles, in the order given.
    Errors:   KeyError when an article has no url or title (bad input is never skipped silently).
    Security: none.
    Scope:    example fixture
    """
    # One pass, keeping order, skipping known keys.
    return [a for a in articles if article_key(a["url"], a["title"]) not in seen_keys]
