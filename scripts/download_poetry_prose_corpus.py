from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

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
class CorpusSpec:
    slug: str
    title: str
    author: str
    language: str
    genre: str
    source_type: str
    source_url: str
    source_page: str
    output_subdir: str
    transformer: Callable[[bytes], str]


def serialize_spec(spec: CorpusSpec) -> dict[str, str]:
    return {
        "slug": spec.slug,
        "title": spec.title,
        "author": spec.author,
        "language": spec.language,
        "genre": spec.genre,
        "source_type": spec.source_type,
        "source_url": spec.source_url,
        "source_page": spec.source_page,
        "output_subdir": spec.output_subdir,
    }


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
                "novel2script-poetry-prose/0.1 "
                "(lightweight public-domain literary corpus downloader)"
            )
        }
    )
    return session


def download_bytes(session: requests.Session, url: str, desc: str) -> bytes:
    response = session.get(url, stream=True, timeout=90)
    response.raise_for_status()
    total = int(response.headers.get("Content-Length", 0))
    chunks: list[bytes] = []

    with tqdm(
        total=total if total > 0 else None,
        unit="B",
        unit_scale=True,
        desc=desc,
        ascii=True,
        leave=True,
    ) as bar:
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            chunks.append(chunk)
            bar.update(len(chunk))
    return b"".join(chunks)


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


def decode_json(raw: bytes):
    return json.loads(raw.decode("utf-8-sig"))


def plain_text_transform(raw: bytes) -> str:
    return clean_gutenberg_text(raw.decode("utf-8", errors="replace"))


def slice_from_marker(text: str, marker: str) -> str:
    index = text.find(marker)
    return text[index:] if index >= 0 else text


def slice_between_markers(text: str, start_marker: str, end_marker: str) -> str:
    start_index = text.find(start_marker)
    if start_index < 0:
        return text
    end_index = text.find(end_marker, start_index)
    if end_index < 0:
        return text[start_index:]
    return text[start_index : end_index + len(end_marker)]


def _join_blocks(blocks: list[str]) -> str:
    text = "\n\n".join(block.strip() for block in blocks if block.strip())
    return text.strip() + "\n"


def transform_shijing_selected(raw: bytes) -> str:
    data = decode_json(raw)
    blocks: list[str] = []
    for item in data[:20]:
        lines = [item["title"], f"{item['chapter']} / {item['section']}", "", *item["content"]]
        blocks.append("\n".join(lines))
    return _join_blocks(blocks)


def transform_chuci_selected(raw: bytes) -> str:
    data = decode_json(raw)
    blocks: list[str] = []
    for item in data[:4]:
        lines = [item["title"], item["author"], "", *item["content"]]
        blocks.append("\n".join(lines))
    return _join_blocks(blocks)


def transform_caocao_collection(raw: bytes) -> str:
    data = decode_json(raw)
    blocks: list[str] = []
    for item in data:
        blocks.append("\n".join([item["title"], "", *item["paragraphs"]]))
    return _join_blocks(blocks)


def transform_songci_selected(raw: bytes) -> str:
    data = decode_json(raw)
    blocks: list[str] = []
    for item in data[:25]:
        lines = [item["rhythmic"], item["author"], "", *item["paragraphs"]]
        blocks.append("\n".join(lines))
    return _join_blocks(blocks)


def transform_daxue(raw: bytes) -> str:
    data = decode_json(raw)
    return _join_blocks([data["chapter"], "", *data["paragraphs"]])


def transform_zhongyong(raw: bytes) -> str:
    data = decode_json(raw)
    return _join_blocks([data["chapter"], "", *data["paragraphs"]])


def transform_lunyu_xueer(raw: bytes) -> str:
    data = decode_json(raw)
    chapter = data[0]
    return _join_blocks([chapter["chapter"], "", *chapter["paragraphs"]])


def transform_youmengying_selected(raw: bytes) -> str:
    data = decode_json(raw)
    blocks: list[str] = []
    for index, item in enumerate(data[:40], start=1):
        blocks.append(f"{index:02d}\n\n{item['content']}")
    return _join_blocks(blocks)


def transform_the_raven(raw: bytes) -> str:
    text = clean_gutenberg_text(raw.decode("utf-8", errors="replace"))
    poem = slice_between_markers(
        text,
        "Once upon a midnight dreary, while I pondered, weak and weary,\n"
        "Over many a quaint and curious volume of forgotten lore,\n"
        "While I nodded, nearly napping, suddenly there came a tapping,",
        "And my soul from out that shadow that lies floating on the floor\n"
        "Shall be lifted--nevermore!",
    )
    return _join_blocks(["The Raven", "Edgar Allan Poe", "", poem])


def transform_dickinson_series_one(raw: bytes) -> str:
    text = clean_gutenberg_text(raw.decode("utf-8", errors="replace"))
    return slice_from_marker(text, "POEMS\n\nby EMILY DICKINSON").strip() + "\n"


def transform_nature(raw: bytes) -> str:
    text = clean_gutenberg_text(raw.decode("utf-8", errors="replace"))
    body = slice_from_marker(text, "INTRODUCTION.")
    return _join_blocks(["Nature", "R. W. Emerson", "", body])


SPECS = [
    CorpusSpec(
        slug="zh-shijing-selected",
        title="诗经选",
        author="佚名",
        language="zh",
        genre="poetry",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E8%AF%97%E7%BB%8F/shijing.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E8%AF%97%E7%BB%8F",
        output_subdir="zh/poetry",
        transformer=transform_shijing_selected,
    ),
    CorpusSpec(
        slug="zh-chuci-selected",
        title="楚辞选",
        author="屈原等",
        language="zh",
        genre="poetry",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E6%A5%9A%E8%BE%9E/chuci.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E6%A5%9A%E8%BE%9E",
        output_subdir="zh/poetry",
        transformer=transform_chuci_selected,
    ),
    CorpusSpec(
        slug="zh-caocao-poetry",
        title="曹操诗集",
        author="曹操",
        language="zh",
        genre="poetry",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E6%9B%B9%E6%93%8D%E8%AF%97%E9%9B%86/caocao.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E6%9B%B9%E6%93%8D%E8%AF%97%E9%9B%86",
        output_subdir="zh/poetry",
        transformer=transform_caocao_collection,
    ),
    CorpusSpec(
        slug="zh-songci-selected",
        title="宋词选",
        author="诸家",
        language="zh",
        genre="poetry",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E5%AE%8B%E8%AF%8D/ci.song.0.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E5%AE%8B%E8%AF%8D",
        output_subdir="zh/poetry",
        transformer=transform_songci_selected,
    ),
    CorpusSpec(
        slug="zh-daxue",
        title="大学",
        author="曾子等",
        language="zh",
        genre="prose",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E5%9B%9B%E4%B9%A6%E4%BA%94%E7%BB%8F/daxue.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E5%9B%9B%E4%B9%A6%E4%BA%94%E7%BB%8F",
        output_subdir="zh/prose",
        transformer=transform_daxue,
    ),
    CorpusSpec(
        slug="zh-zhongyong",
        title="中庸",
        author="子思等",
        language="zh",
        genre="prose",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E5%9B%9B%E4%B9%A6%E4%BA%94%E7%BB%8F/zhongyong.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E5%9B%9B%E4%B9%A6%E4%BA%94%E7%BB%8F",
        output_subdir="zh/prose",
        transformer=transform_zhongyong,
    ),
    CorpusSpec(
        slug="zh-lunyu-xueer",
        title="论语·学而篇",
        author="孔子及弟子",
        language="zh",
        genre="prose",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E8%AE%BA%E8%AF%AD/lunyu.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E8%AE%BA%E8%AF%AD",
        output_subdir="zh/prose",
        transformer=transform_lunyu_xueer,
    ),
    CorpusSpec(
        slug="zh-youmengying-selected",
        title="幽梦影选",
        author="张潮",
        language="zh",
        genre="prose",
        source_type="github-json",
        source_url="https://raw.githubusercontent.com/chinese-poetry/chinese-poetry/master/%E5%B9%BD%E6%A2%A6%E5%BD%B1/youmengying.json",
        source_page="https://github.com/chinese-poetry/chinese-poetry/tree/master/%E5%B9%BD%E6%A2%A6%E5%BD%B1",
        output_subdir="zh/prose",
        transformer=transform_youmengying_selected,
    ),
    CorpusSpec(
        slug="en-the-raven",
        title="The Raven",
        author="Edgar Allan Poe",
        language="en",
        genre="poetry",
        source_type="gutenberg",
        source_url="https://www.gutenberg.org/ebooks/17192.txt.utf-8",
        source_page="https://www.gutenberg.org/ebooks/17192",
        output_subdir="en/poetry",
        transformer=transform_the_raven,
    ),
    CorpusSpec(
        slug="en-dickinson-series-one",
        title="Poems by Emily Dickinson, Series One",
        author="Emily Dickinson",
        language="en",
        genre="poetry",
        source_type="gutenberg",
        source_url="https://www.gutenberg.org/ebooks/2678.txt.utf-8",
        source_page="https://www.gutenberg.org/ebooks/2678",
        output_subdir="en/poetry",
        transformer=transform_dickinson_series_one,
    ),
    CorpusSpec(
        slug="en-nature",
        title="Nature",
        author="Ralph Waldo Emerson",
        language="en",
        genre="prose",
        source_type="gutenberg",
        source_url="https://www.gutenberg.org/ebooks/29433.txt.utf-8",
        source_page="https://www.gutenberg.org/ebooks/29433",
        output_subdir="en/prose",
        transformer=transform_nature,
    ),
    CorpusSpec(
        slug="en-walking",
        title="Walking",
        author="Henry David Thoreau",
        language="en",
        genre="prose",
        source_type="gutenberg",
        source_url="https://www.gutenberg.org/ebooks/1022.txt.utf-8",
        source_page="https://www.gutenberg.org/ebooks/1022",
        output_subdir="en/prose",
        transformer=plain_text_transform,
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download a lightweight poetry and prose corpus with tqdm progress bars."
    )
    parser.add_argument(
        "--output-dir",
        default="data/corpus",
        help="Directory where the corpus and metadata will be saved.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Redownload files even if they already exist.",
    )
    return parser.parse_args()


def save_text(spec: CorpusSpec, output_dir: Path, text: str) -> Path:
    target_dir = output_dir / spec.output_subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{spec.slug}.txt"
    target_path.write_text(text, encoding="utf-8-sig")
    return target_path


def load_existing_books(metadata_path: Path) -> dict[str, dict]:
    if not metadata_path.exists():
        return {}
    existing = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    return {item["slug"]: item for item in existing.get("books", [])}


def build_metadata(output_dir: Path, new_items: list[dict]) -> dict:
    metadata_path = output_dir / "metadata.json"
    book_map = load_existing_books(metadata_path)
    for item in new_items:
        book_map[item["slug"]] = item

    books = sorted(
        book_map.values(),
        key=lambda item: (
            item.get("language", "zz"),
            item.get("genre", "zz"),
            item.get("title", ""),
        ),
    )
    total_bytes = sum(int(item["bytes"]) for item in books)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "total_books": len(books),
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "note": (
            "Combined lightweight corpus for novel, poetry, and prose experiments. "
            "Novel texts were downloaded from Project Gutenberg. "
            "Poetry and prose additions come from Project Gutenberg and the "
            "chinese-poetry public repository. "
            "Confirm local reuse rules before redistribution."
        ),
        "books": books,
    }


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    session = build_session()
    cache: dict[str, bytes] = {}
    items: list[dict] = []

    print(f"Downloading {len(SPECS)} poetry/prose texts into {output_dir} ...")
    for spec in SPECS:
        target_path = output_dir / spec.output_subdir / f"{spec.slug}.txt"
        if target_path.exists() and not args.overwrite:
            items.append(
                {
                    **serialize_spec(spec),
                    "path": str(target_path),
                    "bytes": target_path.stat().st_size,
                    "status": "skipped",
                    "url": spec.source_url,
                }
            )
            continue

        raw = cache.get(spec.source_url)
        if raw is None:
            raw = download_bytes(session, spec.source_url, spec.slug)
            cache[spec.source_url] = raw
        text = spec.transformer(raw)
        saved_path = save_text(spec, output_dir, text)
        items.append(
            {
                **serialize_spec(spec),
                "path": str(saved_path),
                "bytes": saved_path.stat().st_size,
                "status": "downloaded",
                "url": spec.source_url,
            }
        )

    metadata = build_metadata(output_dir, items)
    metadata_path = output_dir / "metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8-sig",
    )

    subset_total = sum(item["bytes"] for item in items)
    subset_mb = round(subset_total / (1024 * 1024), 2)
    print(
        f"Done. Saved {len(items)} poetry/prose texts, "
        f"{subset_mb} MB in this batch, combined metadata -> {metadata_path}"
    )


if __name__ == "__main__":
    main()
