from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from tqdm import tqdm
from urllib3.util import Retry


START_RE = re.compile(
    r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*",
    re.IGNORECASE | re.DOTALL,
)
END_RE = re.compile(
    r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class Book:
    slug: str
    title: str
    author: str
    language: str
    gutenberg_id: int
    group: str

    @property
    def text_url(self) -> str:
        return f"https://www.gutenberg.org/ebooks/{self.gutenberg_id}.txt.utf-8"

    @property
    def page_url(self) -> str:
        return f"https://www.gutenberg.org/ebooks/{self.gutenberg_id}"


CHINESE_BOOKS = [
    Book("zh-hongloumeng", "红楼梦", "曹雪芹", "zh", 24264, "chinese"),
    Book("zh-sanguoyanyi", "三国演义", "罗贯中", "zh", 23950, "chinese"),
    Book("zh-shuihuzhuan", "水浒传", "施耐庵", "zh", 23863, "chinese"),
    Book("zh-xiyouji", "西游记", "吴承恩", "zh", 23962, "chinese"),
    Book("zh-rulinwaishi", "儒林外史", "吴敬梓", "zh", 24032, "chinese"),
    Book("zh-liaozhaizhiyi", "聊斋志异", "蒲松龄", "zh", 51828, "chinese"),
    Book("zh-ershinian", "二十年目睹之怪现状", "吴趼人", "zh", 24099, "chinese"),
]


ENGLISH_BOOKS = [
    Book("en-pride-and-prejudice", "Pride and Prejudice", "Jane Austen", "en", 1342, "english"),
    Book("en-jane-eyre", "Jane Eyre", "Charlotte Bronte", "en", 1260, "english"),
    Book("en-wuthering-heights", "Wuthering Heights", "Emily Bronte", "en", 768, "english"),
    Book("en-frankenstein", "Frankenstein", "Mary Wollstonecraft Shelley", "en", 84, "english"),
    Book("en-dracula", "Dracula", "Bram Stoker", "en", 345, "english"),
    Book("en-the-picture-of-dorian-gray", "The Picture of Dorian Gray", "Oscar Wilde", "en", 174, "english"),
    Book("en-heart-of-darkness", "Heart of Darkness", "Joseph Conrad", "en", 219, "english"),
    Book("en-the-time-machine", "The Time Machine", "H. G. Wells", "en", 35, "english"),
    Book("en-jekyll-and-hyde", "Strange Case of Dr. Jekyll and Mr. Hyde", "Robert Louis Stevenson", "en", 43, "english"),
    Book("en-sherlock-holmes", "The Adventures of Sherlock Holmes", "Arthur Conan Doyle", "en", 1661, "english"),
    Book("en-the-turn-of-the-screw", "The Turn of the Screw", "Henry James", "en", 209, "english"),
    Book("en-the-call-of-the-wild", "The Call of the Wild", "Jack London", "en", 215, "english"),
]


def build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=5,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD"),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "novel2script-dataset/0.1 "
                "(Project Gutenberg downloader for research use)"
            )
        }
    )
    return session


def clean_gutenberg_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    start_match = START_RE.search(text)
    if start_match:
        text = text[start_match.end() :]
    end_match = END_RE.search(text)
    if end_match:
        text = text[: end_match.start()]
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def download_book(
    session: requests.Session,
    book: Book,
    output_dir: Path,
    overwrite: bool,
) -> dict:
    language_dir = output_dir / book.language
    language_dir.mkdir(parents=True, exist_ok=True)
    target_path = language_dir / f"{book.slug}.txt"

    if target_path.exists() and not overwrite:
        return {
            **asdict(book),
            "path": str(target_path),
            "bytes": target_path.stat().st_size,
            "status": "skipped",
            "url": book.text_url,
            "source_page": book.page_url,
        }

    response = session.get(book.text_url, stream=True, timeout=90)
    response.raise_for_status()
    total = int(response.headers.get("Content-Length", 0))
    chunks: list[bytes] = []

    with tqdm(
        total=total if total > 0 else None,
        unit="B",
        unit_scale=True,
        desc=book.slug,
        ascii=True,
        leave=True,
    ) as bar:
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            chunks.append(chunk)
            bar.update(len(chunk))

    raw_text = b"".join(chunks).decode("utf-8", errors="replace")
    cleaned_text = clean_gutenberg_text(raw_text)
    target_path.write_text(cleaned_text, encoding="utf-8-sig")

    return {
        **asdict(book),
        "path": str(target_path),
        "bytes": target_path.stat().st_size,
        "status": "downloaded",
        "url": book.text_url,
        "source_page": book.page_url,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download a lightweight public-domain novel corpus with tqdm progress bars."
    )
    parser.add_argument(
        "--output-dir",
        default="data/corpus",
        help="Directory where the corpus and metadata will be saved.",
    )
    parser.add_argument(
        "--languages",
        nargs="+",
        choices=("zh", "en"),
        default=("zh", "en"),
        help="Choose which language subsets to download.",
    )
    parser.add_argument(
        "--english-count",
        type=int,
        default=len(ENGLISH_BOOKS),
        help="How many English books to include from the curated list.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Redownload files even if they already exist.",
    )
    return parser.parse_args()


def select_books(languages: list[str], english_count: int) -> list[Book]:
    selected: list[Book] = []
    if "zh" in languages:
        selected.extend(CHINESE_BOOKS)
    if "en" in languages:
        selected.extend(ENGLISH_BOOKS[: max(0, english_count)])
    return selected


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    books = select_books(list(args.languages), args.english_count)

    if not books:
        raise SystemExit("No books selected. Check --languages and --english-count.")

    session = build_session()
    metadata_items = []

    print(f"Downloading {len(books)} books into {output_dir} ...")
    for book in books:
        metadata_items.append(
            download_book(
                session=session,
                book=book,
                output_dir=output_dir,
                overwrite=args.overwrite,
            )
        )

    total_bytes = sum(item["bytes"] for item in metadata_items)
    metadata = {
        "generated_at": datetime.now(UTC).isoformat(),
        "total_books": len(metadata_items),
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "note": (
            "Texts were downloaded from Project Gutenberg. "
            "Project Gutenberg titles are generally public domain in the United States; "
            "confirm local reuse rules before redistribution."
        ),
        "books": metadata_items,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = output_dir / "metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8-sig",
    )

    print(
        f"Done. Saved {len(metadata_items)} books, "
        f"{metadata['total_mb']} MB total, metadata -> {metadata_path}"
    )


if __name__ == "__main__":
    main()
