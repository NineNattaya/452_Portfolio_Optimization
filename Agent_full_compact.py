import argparse
import asyncio
import base64
import html
import mimetypes
import os
import random
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from llama_index.llms.groq import Groq

from document_router import decide_route, extract_features, parse_document, split_pages


LLM_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
llm = Groq(model=LLM_MODEL, max_tokens=1400)

SUPPORTED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".tiff", ".webp",
    ".doc", ".docx", ".docm", ".ppt", ".pptx", ".pptm", ".xls", ".xlsx", ".xlsm",
    ".csv", ".tsv", ".txt", ".rtf", ".html", ".htm", ".xml",
}

ANSWER_PROMPT = """
คุณคือ agent สำหรับถามตอบจากเอกสาร โดยมี metadata ประเภทเอกสารจาก router แล้ว
ให้ตอบจาก CONTEXT เท่านั้น ถ้าไม่มีข้อมูลให้ตอบว่า "ไม่พบข้อมูลนี้ในเอกสาร"

กติกา:
- ตอบเป็นภาษาไทย
- ถ้าถามประเภทเอกสาร ให้ใช้ค่า "ประเภท" และ confidence ใน context ก่อน
- ถ้าอ้างอิงข้อมูล ให้ใส่ชื่อไฟล์และหน้า เช่น (ไฟล์ xxx.pdf หน้า 2)
- อย่าเดาข้อมูลที่ไม่มีในเอกสาร

QUESTION:
{question}

CONTEXT:
{context}

ANSWER:
"""


@dataclass
class Chunk:
    id: int
    file_name: str
    file_path: str
    doc_type: str
    confidence: float
    page: int
    text: str


def clean_filename(name: str) -> str:
    name = name.strip().strip('"').strip("'")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return re.sub(r"\s+", " ", name).strip() or "downloaded_file"


def content_disposition_filename(value: str) -> Optional[str]:
    if not value:
        return None
    match = re.search(r"filename\*=UTF-8''([^;]+)", value, flags=re.I)
    if match:
        return clean_filename(urllib.parse.unquote(match.group(1)))
    match = re.search(r'filename="?([^";]+)"?', value, flags=re.I)
    return clean_filename(match.group(1)) if match else None


def guess_ext(content_type: str, fallback: str = ".pdf") -> str:
    clean_type = (content_type or "").split(";")[0].strip().lower()
    if not clean_type or clean_type == "application/octet-stream":
        return fallback
    guessed = mimetypes.guess_extension(clean_type)
    return ".jpg" if guessed == ".jpe" else (guessed or fallback)


def add_download_query(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    query["download"] = "1"
    return urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(query)))


def graph_content_url(shared_url: str) -> str:
    encoded = base64.urlsafe_b64encode(shared_url.encode("utf-8")).decode("ascii").rstrip("=")
    return f"https://api.onedrive.com/v1.0/shares/u!{encoded}/driveItem/content"


def fetch(url: str) -> Tuple[bytes, Dict[str, str], str]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 compact-document-agent", "Accept": "*/*"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return (
            response.read(),
            {key.lower(): value for key, value in response.headers.items()},
            response.geturl(),
        )


def is_html(data: bytes, content_type: str) -> bool:
    prefix = data[:500].lstrip().lower()
    return "text/html" in (content_type or "").lower() or prefix.startswith((b"<!doctype html", b"<html"))


def decode_html(data: bytes, content_type: str) -> str:
    match = re.search(r"charset=([^;\s]+)", content_type or "", flags=re.I)
    charset = match.group(1).strip("\"'") if match else "utf-8"
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def unescape_url(value: str) -> str:
    value = value.replace("\\/", "/")
    value = value.encode("utf-8").decode("unicode_escape", errors="ignore")
    return html.unescape(value)


def extract_download_urls(html_text: str, base_url: str) -> List[str]:
    patterns = [
        r'"(?:@content\.downloadUrl|downloadUrl|downloadURL)"\s*:\s*"([^"]+)"',
        r'"(?:url|sourceUrl|webUrl)"\s*:\s*"(https?://[^"]*download[^"]*)"',
        r'href="([^"]*download\.aspx[^"]*)"',
        r'href="([^"]*[?&]download=1[^"]*)"',
    ]
    urls: List[str] = []
    for pattern in patterns:
        for match in re.finditer(pattern, html_text, flags=re.I):
            url = urllib.parse.urljoin(base_url, unescape_url(match.group(1)))
            if url not in urls:
                urls.append(url)
    return urls


def download_onedrive(url: str, download_dir: Path) -> Path:
    download_dir.mkdir(parents=True, exist_ok=True)
    queue = [graph_content_url(url), add_download_query(url), url]
    tried: set[str] = set()
    last_error: Optional[Exception] = None

    while queue:
        current = queue.pop(0)
        if current in tried:
            continue
        tried.add(current)
        try:
            data, headers, final_url = fetch(current)
            content_type = headers.get("content-type", "")

            if is_html(data, content_type):
                direct_urls = extract_download_urls(decode_html(data, content_type), final_url)
                if direct_urls:
                    queue = direct_urls + queue
                    continue
                raise ValueError("Downloaded HTML, not a file. The link may require login or may be a folder link.")

            filename = content_disposition_filename(headers.get("content-disposition", ""))
            if not filename:
                filename = clean_filename(Path(urllib.parse.unquote(urllib.parse.urlparse(final_url).path)).name)
            if "." not in filename:
                filename += guess_ext(content_type)

            output_path = download_dir / filename
            output_path.write_bytes(data)
            return output_path
        except Exception as exc:
            last_error = exc

    raise RuntimeError(f"Could not download OneDrive file: {last_error}")


def path_contains(path: Path, keyword: str) -> bool:
    return keyword.lower() in str(path).lower()


def supported_files(
    folder: Path,
    max_files: int = 0,
    query: str = "",
    name_filter: str = "",
) -> List[Path]:
    files = sorted(
        [path for path in folder.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS],
        key=lambda path: str(path).lower(),
    )

    route = route_from_question(query)
    effective_name_filter = name_filter or (query if query and not route else "")

    if effective_name_filter:
        name_key = normalize_for_match(effective_name_filter)
        named = [path for path in files if name_key in normalize_for_match(path.name) or name_key in normalize_for_match(str(path))]
        if named:
            files = named

    # Only sample before parsing when the query is not asking for a document type.
    # For type queries, we must parse/classify files first, then keep matching routes.
    if max_files > 0 and not route:
        files = sorted(random.sample(files, min(max_files, len(files))), key=lambda path: str(path).lower())
    return files


def make_chunks(
    raw_text: str,
    file_path: Path,
    doc_type: str,
    confidence: float,
    start_id: int = 1,
    size: int = 1800,
    overlap: int = 220,
) -> List[Chunk]:
    chunks: List[Chunk] = []
    chunk_id = start_id
    for page, page_text in split_pages(raw_text):
        text = re.sub(r"\n{3,}", "\n\n", page_text).strip()
        for start in range(0, len(text), max(1, size - overlap)):
            chunk_text = text[start:start + size].strip()
            if not chunk_text:
                continue
            chunks.append(Chunk(chunk_id, file_path.name, str(file_path), doc_type, confidence, page, chunk_text))
            chunk_id += 1
            if start + size >= len(text):
                break
    return chunks


async def classify_raw_text(raw_text: str) -> Tuple[str, float, Dict[str, Any]]:
    features = await extract_features(raw_text)
    decision = decide_route(raw_text, features)
    return decision.label, decision.confidence, {
        "route": decision.label,
        "confidence": decision.confidence,
        "margin": decision.margin,
        "scores": decision.scores,
        "features": features,
        "reasons": decision.reasons,
    }


async def index_file(file_path: Path, start_id: int = 1) -> Tuple[List[Chunk], str, Dict[str, Any]]:
    raw_text = await parse_document(str(file_path))
    doc_type, confidence, result = await classify_raw_text(raw_text)
    result["file_path"] = str(file_path)
    print(f"Document type: {doc_type} ({confidence:.2f})")
    return make_chunks(raw_text, file_path, doc_type, confidence, start_id), raw_text, result


def resolve_inputs(args: argparse.Namespace) -> List[Path]:
    if args.url:
        return [download_onedrive(args.url, Path(args.download_dir).expanduser().resolve())]

    target = Path(args.folder or args.file or "").expanduser().resolve() if (args.folder or args.file) else None
    if target is None:
        print("Paste OneDrive file URL, or press Enter to use a local file/folder.")
        url = input("OneDrive URL: ").strip()
        if url:
            return [download_onedrive(url, Path(args.download_dir).expanduser().resolve())]
        target = Path(input("Local file or folder path: ").strip().strip('"')).expanduser().resolve()
        if target.is_dir() and not args.query and not args.name and args.max_files <= 0:
            args.query = input("Filter question/type/name before reading all files (optional): ").strip()
            limit_text = input("Max files to read first (recommended 5 or 10, blank = all): ").strip()
            if limit_text.isdigit():
                args.max_files = int(limit_text)

    if target.is_dir():
        return supported_files(target, args.max_files, query=args.query, name_filter=args.name)
    if target.exists():
        return [target]
    raise FileNotFoundError(target)


async def build_index(args: argparse.Namespace) -> Tuple[List[Chunk], List[Dict[str, Any]], str]:
    files = resolve_inputs(args)
    if not files:
        raise RuntimeError("No supported files found.")

    wanted_route = route_from_question(args.query)
    target_matches = args.max_files if wanted_route and args.max_files > 0 else 0
    if wanted_route:
        random.shuffle(files)
        print(f"Found {len(files)} candidate file(s). Scanning document content for {wanted_route}.")
        if target_matches:
            print(f"Will stop after finding {target_matches} matching file(s).")
    else:
        print(f"Found {len(files)} file(s).")

    chunks: List[Chunk] = []
    results: List[Dict[str, Any]] = []
    raw_parts: List[str] = []
    next_id = 1
    matched_count = 0

    for index, file_path in enumerate(files, start=1):
        print(f"\n[{index}/{len(files)}] {file_path}")
        try:
            file_chunks, raw_text, result = await index_file(file_path, next_id)
            route = result.get("route")
            is_match = not wanted_route or route == wanted_route

            if wanted_route and not is_match:
                print(f"Not selected: classified as {route}, wanted {wanted_route}")
                results.append(result)
                continue

            if file_chunks:
                next_id = file_chunks[-1].id + 1
                chunks.extend(file_chunks)
                raw_parts.append(f"\n\n# FILE: {file_path}\n\n{raw_text}")
                matched_count += 1
            results.append(result)

            if target_matches and matched_count >= target_matches:
                print(f"\nFound {matched_count} matching file(s). Stopping scan.")
                break
        except Exception as exc:
            print(f"Skipped: {exc}")
            results.append({"file_path": str(file_path), "route": "ERROR", "confidence": 0.0, "error": str(exc)})

    if not chunks:
        raise RuntimeError("No text was extracted from any file.")

    print("\nDocument types:")
    for result in results:
        print(f"  - {Path(result['file_path']).name}: {result['route']} ({result.get('confidence', 0):.2f})")
    return chunks, results, "\n".join(raw_parts)


def tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9_./:-]+|[ก-๙]{2,}", text.lower())


def retrieve(question: str, chunks: List[Chunk], top_k: int) -> List[Chunk]:
    terms = set(tokenize(question))
    scored: List[Tuple[float, Chunk]] = []
    for chunk in chunks:
        haystack = f"{chunk.file_name} {chunk.doc_type} {chunk.text}".lower()
        score = sum((2.0 + haystack.count(term)) for term in terms if term in haystack)
        score += max(0.0, 1.5 - chunk.page * 0.15)
        if score > 0:
            scored.append((score, chunk))
    return [chunk for _, chunk in sorted(scored, key=lambda item: item[0], reverse=True)[:top_k]]


def context_from(chunks: List[Chunk]) -> str:
    return "\n\n---\n\n".join(
        f"[chunk {c.id} | ไฟล์ {c.file_name} | ประเภท {c.doc_type} | confidence {c.confidence:.2f} | หน้า {c.page}]\n{c.text}"
        for c in chunks
    )


def route_from_question(question: str) -> Optional[str]:
    text = question.lower()
    aliases = {
        "RECEIPT": ["receipt", "reciept", "ใบเสร็จ", "ใบเสร็จรับเงิน", "รับเงิน"],
        "INVOICE": ["invoice", "inv", "ใบแจ้งหนี้", "ใบกำกับภาษี", "billing", "bill"],
        "PO": ["po", "purchase order", "ใบสั่งซื้อ", "สั่งซื้อ"],
        "UNCERTAIN": ["uncertain", "ไม่แน่ใจ", "ไม่ชัด", "ไม่มั่นใจ"],
    }
    for route, words in aliases.items():
        if any(word in text for word in words):
            return route
    return None


def normalize_for_match(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\.[a-z0-9]+$", "", text)
    return re.sub(r"[\s_\-(){}\[\],.]+", "", text)


def file_matches(question: str, file_path: str) -> bool:
    q = normalize_for_match(question)
    name = normalize_for_match(Path(file_path).name)
    stem = normalize_for_match(Path(file_path).stem)
    if len(q) < 2:
        return False
    return q in name or q in stem or any(part and part in q for part in [name, stem])


def format_result(result: Dict[str, Any]) -> str:
    return (
        f"- {Path(result['file_path']).name}: {result.get('route', 'UNKNOWN')} "
        f"({result.get('confidence', 0):.2f})\n"
        f"  path: {result['file_path']}"
    )


def answer_metadata_question(question: str, results: List[Dict[str, Any]]) -> Optional[str]:
    text = question.lower()
    asks_type = any(word in text for word in ["ประเภท", "ชนิด", "class", "route", "ไฟล์ไหน", "เอกสารอะไร"])
    mentions_file = any(word in text for word in ["ชื่อ", "ไฟล์", "file"])
    wanted_route = route_from_question(question)

    if not asks_type and not wanted_route:
        return None

    valid_results = [result for result in results if result.get("route") != "ERROR"]
    if not valid_results:
        return "ยังไม่มีไฟล์ที่ classify สำเร็จ"

    matched_by_name = [result for result in valid_results if file_matches(question, result["file_path"])]

    if matched_by_name and (asks_type or mentions_file):
        lines = ["เจอไฟล์ที่ตรงกับชื่อที่ถาม:"]
        lines.extend(format_result(result) for result in matched_by_name[:20])
        return "\n".join(lines)

    if wanted_route:
        matched_by_route = [result for result in valid_results if result.get("route") == wanted_route]
        if not matched_by_route:
            return f"ไม่พบไฟล์ประเภท {wanted_route} ในชุดที่อ่านอยู่"
        lines = [f"ไฟล์ประเภท {wanted_route}:"]
        lines.extend(format_result(result) for result in matched_by_route[:30])
        if len(matched_by_route) > 30:
            lines.append(f"... และอีก {len(matched_by_route) - 30} ไฟล์")
        return "\n".join(lines)

    if asks_type:
        lines = ["ประเภทของไฟล์ที่อ่านอยู่:"]
        lines.extend(format_result(result) for result in valid_results[:30])
        if len(valid_results) > 30:
            lines.append(f"... และอีก {len(valid_results) - 30} ไฟล์")
        return "\n".join(lines)

    return None


async def answer(question: str, chunks: List[Chunk], results: List[Dict[str, Any]], top_k: int) -> str:
    metadata_answer = answer_metadata_question(question, results)
    if metadata_answer:
        return metadata_answer

    selected = retrieve(question, chunks, top_k)
    if not selected:
        return "ไม่พบข้อมูลนี้ในเอกสาร"
    response = await llm.acomplete(ANSWER_PROMPT.format(question=question, context=context_from(selected)))
    return str(response).strip()


async def chat(args: argparse.Namespace) -> None:
    chunks, results, raw_text = await build_index(args)

    if args.output_json:
        Path(args.output_json).write_text(json_dump(results), encoding="utf-8")
        print(f"\nSaved classification results to: {args.output_json}")
    if args.save_text:
        Path(args.save_text).write_text(raw_text, encoding="utf-8")
        print(f"Saved extracted text to: {args.save_text}")

    print("\nReady. Ask questions about the indexed document(s).")
    print("Type 'exit', 'quit', or 'ออก' to stop.\n")
    while True:
        question = input("คุณ: ").strip()
        if question.lower() in {"exit", "quit", "q", "ออก"}:
            break
        if question:
            print(f"\nAgent: {await answer(question, chunks, results, args.top_k)}\n")


def json_dump(data: Any) -> str:
    import json
    return json.dumps(data, ensure_ascii=False, indent=2)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Compact document router + Q&A agent.")
    p.add_argument("--url", default="", help="OneDrive shared file URL.")
    p.add_argument("--file", default="", help="Local file path.")
    p.add_argument("--folder", default="", help="Local folder path.")
    p.add_argument("--max-files", type=int, default=0, help="Randomly sample N files from folder. Use 0 for all.")
    p.add_argument("--query", default="", help="Pre-filter folder files by question/type before parsing.")
    p.add_argument("--name", default="", help="Pre-filter folder files by filename/path before parsing.")
    p.add_argument("--top-k", type=int, default=5, help="Number of chunks for each answer.")
    p.add_argument("--download-dir", default=str(Path(tempfile.gettempdir()) / "compact_agent_downloads"))
    p.add_argument("--save-text", default="", help="Optional path to save extracted text.")
    p.add_argument("--output-json", default="", help="Optional path to save classification results.")
    return p


if __name__ == "__main__":
    launched_without_args = len(sys.argv) == 1
    try:
        asyncio.run(chat(parser().parse_args()))
    except KeyboardInterrupt:
        print("\nStopped.")
    except Exception as exc:
        print(f"\nERROR: {exc}")
    if launched_without_args:
        input("\nPress Enter to close...")
