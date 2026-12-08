
from flask import Flask, render_template, request, jsonify
import pandas as pd
import os
import re
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus
from difflib import SequenceMatcher
from dotenv import load_dotenv

app = Flask(__name__)

# ----------------------------------
# LOAD ENVIRONMENT VARIABLES
# ----------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"))

GOOGLE_BOOKS_API_KEY = os.getenv("GOOGLE_BOOKS_API_KEY", "").strip()


# ----------------------------------
# LOAD EXCEL CATALOGUE
# ----------------------------------

EXCEL_FILE = os.path.join(BASE_DIR, "data", "2215.xlsx")

try:
    books_df = pd.read_excel(EXCEL_FILE, sheet_name="Books")
    books_df = books_df.astype(object).where(pd.notna(books_df), "")
    print(f"Successfully loaded {len(books_df)} books!")

except Exception as error:
    print("Excel loading error:", error)
    books_df = pd.DataFrame()

last_book = None
catalogue_page = 0
PAGE_SIZE = 10


# ----------------------------------
# HELPER FUNCTIONS
# ----------------------------------

def clean_text(value):
    return re.sub(
        r"[^a-z0-9 ]",
        " ",
        str(value).lower()
    ).strip()


def get_value(book, column):
    value = book.get(column, "")
    if pd.isna(value):
        return ""
    return str(value).strip()


def normalize_number(value):
    value = str(value).strip()

    try:
        number = float(value)
        if number.is_integer():
            return str(int(number))
    except (ValueError, TypeError):
        pass

    return value.lower()


# ----------------------------------
# EXTRACT BOOK TITLE
# ----------------------------------

def extract_search_title(message):

    stop_words = {
        "where", "is", "the", "in", "which", "rack",
        "shelf", "find", "search", "show", "me",
        "book", "books", "available", "availability",
        "location", "tell", "about", "please", "do",
        "you", "have", "what", "author", "of", "for",
        "a", "an", "can", "give", "it", "its",
        "much", "many", "copies", "number", "details",
        "information", "library", "my", "this", "that",
        "i", "want", "to", "know", "get", "look",
        "up", "check", "whether", "we", "our",
        "catalogue", "catalog", "does"
    }

    words = [
        word for word in clean_text(message).split()
        if word not in stop_words
    ]

    return " ".join(words).strip()


# ----------------------------------
# GOOGLE BOOKS API
# ----------------------------------

def search_google_books(book_title):

    if not GOOGLE_BOOKS_API_KEY:
        print("Google Books API key is missing.")

        return (
            "Google Books API key is not configured. "
            "Please check your .env file."
        )

    if not book_title:
        return "Please enter a valid book title."

    try:

        api_url = (
            "https://www.googleapis.com/books/v1/volumes"
            f"?q=intitle:{quote_plus(book_title)}"
            "&maxResults=3"
            "&printType=books"
            f"&key={quote_plus(GOOGLE_BOOKS_API_KEY)}"
        )

        api_request = Request(
            api_url,
            headers={
                "User-Agent": "SmartLib College Library Chatbot"
            }
        )

        with urlopen(api_request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))

        items = data.get("items", [])

        if not items:
            return (
                "I couldn't find a matching digital book "
                "on Google Books."
            )

        lines = []

        for item in items:

            volume_info = item.get("volumeInfo", {})
            access_info = item.get("accessInfo", {})

            title = volume_info.get(
                "title", "Title not available"
            )

            authors = volume_info.get("authors", [])
            author = (
                ", ".join(authors)
                if authors else "Not listed"
            )

            viewability = access_info.get(
                "viewability", "NO_PAGES"
            )

            reader_link = access_info.get(
                "webReaderLink", ""
            )

            preview_link = volume_info.get(
                "previewLink", ""
            )

            lines.append(
                f"\n📖 Digital Book: {title}\n"
                f"Author: {author}"
            )

            if viewability == "FULL" and reader_link:

                lines.append(
                    "Access: Full book available to read online."
                )

                lines.append(
                    f"Read online: {reader_link}"
                )

            elif viewability == "PARTIAL":

                link = reader_link or preview_link

                if link:
                    lines.append(
                        "Access: Limited preview available."
                    )
                    lines.append(
                        f"Preview book: {link}"
                    )
                else:
                    lines.append(
                        "Access: Limited preview, but no reading "
                        "link was provided."
                    )

            else:

                if preview_link:
                    lines.append(
                        "Access: Full online reading is not available. "
                        "A preview link is provided."
                    )
                    lines.append(
                        f"Preview book: {preview_link}"
                    )
                else:
                    lines.append(
                        "Access: No online reading link is available "
                        "for this result."
                    )

        return "\n".join(lines)

    except HTTPError as error:

        print("Google Books HTTP error:", error.code)

        if error.code == 429:
            return (
                "Google Books is temporarily limiting requests. "
                "Please wait a little and try again."
            )

        if error.code == 403:
            return (
                "Google Books API access was denied. "
                "Please check your API key, API restrictions "
                "and project quota."
            )

        return (
            f"Google Books returned an error ({error.code}). "
            "Please try again later."
        )

    except URLError as error:

        print("Google Books connection error:", error)

        return (
            "Unable to connect to Google Books. "
            "Please check your internet connection."
        )

    except Exception as error:

        print("Google Books API error:", error)

        return (
            "Something went wrong while searching Google Books. "
            "Please try again later."
        )


# ----------------------------------
# FIND BOOK IN COLLEGE CATALOGUE
# ----------------------------------

def find_book(message):

    stop_words = {
        "where", "is", "the", "in", "which", "rack",
        "shelf", "find", "search", "show", "me",
        "book", "books", "available", "availability",
        "location", "tell", "about", "please", "do",
        "you", "have", "what", "author", "of", "for",
        "a", "an", "can", "give", "it", "its",
        "much", "many", "copies", "number", "details",
        "information", "library", "my", "this", "that"
    }

    words = [
        word for word in clean_text(message).split()
        if word not in stop_words
    ]

    if not words:
        return None

    query = " ".join(words)
    best_book = None
    best_score = 0

    for _, book in books_df.iterrows():

        title = clean_text(get_value(book, "title"))

        if not title:
            continue

        title_words = title.split()

        matched = sum(
            1 for word in words if word in title_words
        )

        score = matched / len(set(words))

        if query == title:
            score = 1.0
        elif score < 1:
            similarity = SequenceMatcher(
                None, query, title
            ).ratio()

            score = max(score, similarity * 0.85)

        if score > best_score:
            best_score = score
            best_book = book

    if best_score >= 0.65:
        return best_book

    return None


# ----------------------------------
# FORMAT CATALOGUE BOOK LIST
# ----------------------------------

def format_book_list(page):

    start = page * PAGE_SIZE
    end = start + PAGE_SIZE

    selected = books_df.iloc[start:end]

    if selected.empty:
        return None

    lines = []

    for _, book in selected.iterrows():

        title = get_value(book, "title")
        book_id = get_value(book, "book_id")

        if book_id:
            lines.append(f"• {title} (ID: {book_id})")
        else:
            lines.append(f"• {title}")

    total = len(books_df)
    shown_end = min(end, total)

    reply = (
        f"📚 Library Catalogue\n"
        f"Showing books {start + 1}–{shown_end} "
        f"of {total}\n\n"
        + "\n".join(lines)
    )

    if shown_end < total:
        reply += "\n\nType 'next books' to see more."
    else:
        reply += "\n\nYou have reached the end of the catalogue."

    return reply


# ----------------------------------
# SEARCH BOOKS BY RACK NUMBER
# ----------------------------------

def search_rack(message):

    match = re.search(
        r"\brack(?:\s*(?:number|no\.?))?\s*#?\s*(\d+)\b",
        message.lower()
    )

    if not match:
        return None

    requested_rack = match.group(1)
    matching_books = []

    for _, book in books_df.iterrows():

        rack = get_value(book, "rack_no")

        if normalize_number(rack) == requested_rack:
            matching_books.append(book)

    if not matching_books:
        return (
            f"Sorry, no books were found in Rack {requested_rack}."
        )

    lines = []

    for book in matching_books:

        title = get_value(book, "title")
        shelf = get_value(book, "shelf_no")
        book_id = get_value(book, "book_id")

        line = f"• {title}"

        if book_id:
            line += f" (ID: {book_id})"

        line += f" — Shelf: {shelf or 'Not recorded'}"

        lines.append(line)

    return (
        f"📚 Books in Rack {requested_rack}\n"
        f"Total books found: {len(matching_books)}\n\n"
        + "\n".join(lines)
    )


# ----------------------------------
# HOME PAGE
# ----------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# ----------------------------------
# CHATBOT
# ----------------------------------

@app.route("/chat", methods=["POST"])
def chat():

    global last_book, catalogue_page

    data = request.get_json(silent=True) or {}

    message = str(data.get("message", "")).strip()
    query = clean_text(message)

    if not message:
        return jsonify({
            "reply": "Please enter your question."
        })

    if books_df.empty:
        return jsonify({
            "reply": "Library catalogue could not be loaded. Please check your Excel file."
        })

    # GREETINGS
    if query in [
        "hi", "hello", "hey",
        "good morning", "good afternoon", "good evening"
    ]:
        return jsonify({
            "reply": "Hello! Welcome to SmartLib. 📚 Ask me to find a book, search by Book ID, browse the catalogue or find books by rack number."
        })

    # TOTAL BOOK COUNT
    if any(phrase in query for phrase in [
        "how many books", "total books", "number of books"
    ]):
        return jsonify({
            "reply": f"Our library catalogue contains {len(books_df)} book records."
        })

    # BROWSE ALL BOOKS
    browse_phrases = [
        "show all books",
        "list all books",
        "browse books",
        "show me all books",
        "all books"
    ]

    if query in browse_phrases:
        catalogue_page = 0

        return jsonify({
            "reply": format_book_list(catalogue_page)
        })

    # NEXT PAGE
    if query in [
        "next", "next books", "show more",
        "more books", "next page"
    ]:

        catalogue_page += 1
        reply = format_book_list(catalogue_page)

        if reply is None:

            catalogue_page = max(
                0,
                (len(books_df) - 1) // PAGE_SIZE
            )

            return jsonify({
                "reply": "There are no more books. You have reached the end of the catalogue."
            })

        return jsonify({"reply": reply})

    # SEARCH BY RACK
    if "rack" in query.split():

        rack_reply = search_rack(message)

        if rack_reply is not None:
            return jsonify({"reply": rack_reply})

    # SEARCH BY BOOK ID
    book_id_match = re.search(
        r"\bLIB\d+\b",
        message.upper()
    )

    if book_id_match:

        requested_id = book_id_match.group(0)

        found = books_df[
            books_df["book_id"].astype(str).str.strip().str.upper()
            == requested_id
        ]

        if not found.empty:

            book = found.iloc[0]
            last_book = book

            title = get_value(book, "title")
            rack = get_value(book, "rack_no")
            shelf = get_value(book, "shelf_no")
            row = get_value(book, "row_no")

            return jsonify({
                "reply": (
                    f"📚 Book found!\n"
                    f"Title: {title}\n"
                    f"Book ID: {requested_id}\n"
                    f"Rack: {rack or 'Not recorded'}\n"
                    f"Shelf: {shelf or 'Not recorded'}\n"
                    f"Row: {row or 'Not recorded'}"
                )
            })

        return jsonify({
            "reply": f"Sorry, Book ID {requested_id} was not found."
        })

    # IDENTIFY QUESTION TYPE
    asks_location = any(word in query.split() for word in [
        "where", "location", "rack", "shelf", "row"
    ])

    asks_availability = any(word in query.split() for word in [
        "available", "availability", "copies", "borrow"
    ])

    asks_author = "author" in query.split()

    asks_details = any(word in query.split() for word in [
        "details", "information"
    ])

    # SEARCH COLLEGE CATALOGUE
    book = find_book(message)

    # USE PREVIOUS BOOK FOR FOLLOW-UP QUESTIONS
    if book is None and last_book is not None:

        if (
            asks_location or asks_availability
            or asks_author or asks_details
        ):
            book = last_book

    # BOOK NOT FOUND - GOOGLE BOOKS FALLBACK
    if book is None:

        search_title = extract_search_title(message)

        if not search_title:
            return jsonify({
                "reply": "Please enter a book title so I can search for it."
            })

        digital_reply = search_google_books(search_title)

        return jsonify({
            "reply": (
                "Sorry, we don't have this book in the library catalogue.\n\n"
                "However, I searched Google Books for a digital version.\n"
                + digital_reply
            )
        })

    last_book = book

    title = get_value(book, "title")
    author = get_value(book, "author")
    rack = get_value(book, "rack_no")
    shelf = get_value(book, "shelf_no")
    row = get_value(book, "row_no")
    available = get_value(book, "available_copies")
    call_no = get_value(book, "call_no")

    # ANSWER REQUESTED QUESTION
    if asks_location:

        reply = (
            f"📚 {title}\n"
            f"Rack: {rack or 'Not recorded'}\n"
            f"Shelf: {shelf or 'Not recorded'}\n"
            f"Row: {row or 'Not recorded'}"
        )

    elif asks_availability:

        if available != "":
            reply = f"{title} has {available} available copies."
        else:
            reply = (
                f"Availability information for {title} "
                "is not recorded in the Excel catalogue."
            )

    elif asks_author:

        reply = (
            f"Author of {title}: {author}"
            if author
            else f"Author information for {title} is not recorded."
        )

    elif asks_details:

        reply = (
            f"Book: {title}\n"
            f"Rack: {rack or 'Not recorded'}\n"
            f"Shelf: {shelf or 'Not recorded'}\n"
            f"Row: {row or 'Not recorded'}\n"
            f"Call Number: {call_no or 'Not recorded'}"
        )

    else:

        reply = f"📚 I found your book: {title}."

    return jsonify({"reply": reply})


# ----------------------------------
# RUN APPLICATION
# ----------------------------------

if __name__ == "__main__":
    app.run(debug=True)
