import argparse
import asyncio
import json
import os
import random
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from llama_index.llms.groq import Groq
from llama_parse import LlamaParse


# =========================
# CONFIGURATION
# =========================
# Set these before running:
#   PowerShell:
#     $env:GROQ_API_KEY="..."
#     $env:LLAMA_CLOUD_API_KEY="..."
#
# Do not hard-code API keys in this file.

LLM_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

llm = Groq(model=LLM_MODEL, max_tokens=1200)

parser = LlamaParse(
    result_type="markdown",
    language="th",
    complemental_formatting_instruction=(
        "Extract ALL text page by page. Preserve document titles, payment status, "
        "payment methods, POS/terminal details, customer names, buyer/supplier names, "
        "invoice numbers, PO numbers, due dates, credit terms, and totals."
    ),
)


# =========================
# PROMPT: EVIDENCE EXTRACTION
# =========================

FEATURE_PROMPT = """
คุณคือผู้เชี่ยวชาญด้านบัญชีและเอกสารธุรกิจไทย
หน้าที่ของคุณคือ "ดึงหลักฐาน" สำหรับ route เอกสาร ไม่ใช่ฟันธงจากความรู้สึก

ประเภทเอกสารที่ต้องแยก:

1. PO / Purchase Order / ใบสั่งซื้อ
   - เป็นเอกสารออกโดยฝั่งผู้ซื้อ
   - มักมี PO No., Purchase Order, ใบสั่งซื้อ, vendor/supplier, ship to, deliver to
   - จุดประสงค์คือสั่งซื้อสินค้า/บริการ ยังไม่ใช่การชำระเงิน

2. INVOICE / ใบแจ้งหนี้ / Tax Invoice
   - เป็นเอกสารแจ้งยอดให้ลูกค้าชำระ
   - มักมี Invoice No., Due Date, Credit Term, Amount Due, Bill To
   - มีลูกค้าเฉพาะเจาะจง
   - โดยทั่วไป "ยังไม่มี" หลักฐานว่าจ่ายเงินแล้ว

3. RECEIPT / ใบเสร็จรับเงิน
   - เป็นหลักฐานว่ามีการชำระเงินแล้ว
   - คำสำคัญ: Receipt, ใบเสร็จรับเงิน, Official Receipt, Paid, Total Paid,
     Payment Method, THAIQR, Cash, เงินสด, Credit Card, เงินทอน, Change,
     POSID, Terminal, Cashier, ชำระโดย
   - ลูกค้าทั่วไป/ลูกค้าเงินสด มักเป็น receipt โดยเฉพาะถ้ามี payment method

ข้อควรระวัง:
- เอกสารอาจมี keyword ของหลายประเภทอยู่ในไฟล์เดียวกัน
- คำว่า invoice อาจอยู่ใน receipt เพราะ receipt อ้างอิง invoice เดิม
- คำว่า paid อาจอยู่ใน invoice payment term ได้ ต้องดูบริบท
- อย่ายึดหน้าสุดท้ายอย่างเดียว ให้ดูทั้งเอกสารและระบุ page ของ evidence

ตอบ JSON เท่านั้น ห้ามมี markdown:
{{
  "document_titles": [
    {{"text": "หัวเอกสารที่พบ", "page": 1, "confidence": 0.0}}
  ],
  "po_evidence": [
    {{"keyword": "...", "context": "...", "page": 1}}
  ],
  "invoice_evidence": [
    {{"keyword": "...", "context": "...", "page": 1}}
  ],
  "receipt_evidence": [
    {{"keyword": "...", "context": "...", "page": 1}}
  ],
  "payment_evidence": [
    {{"keyword": "...", "context": "...", "page": 1}}
  ],
  "customer_type": "specific | general | none | unknown",
  "issuer_side": "buyer | seller | unknown",
  "purpose": "order | bill | payment | unknown",
  "has_payment_trace": true,
  "payment_method": "THAIQR | Cash | Credit Card | Bank Transfer | None | Unknown",
  "warnings": ["คำเตือนถ้าพบหลักฐานหลายประเภทปนกัน"],
  "reasoning": "อธิบายสั้น ๆ ว่าหลักฐานใดมีน้ำหนัก"
}}

TEXT DATA:
{document_text}
"""


# =========================
# RULE ENGINE
# =========================

DOC_TYPES = ("PO", "INVOICE", "RECEIPT")

ANCHORS = {
    "PO": {
        "strong": [
            "ใบสั่งซื้อ",
            "purchase order",
            "po no",
            "p/o no",
            "purchase no",
        ],
        "medium": [
            "vendor",
            "supplier",
            "ship to",
            "deliver to",
            "requested by",
            "pr no",
            "ผู้ขาย",
            "ผู้จำหน่าย",
            "กำหนดส่ง",
        ],
    },
    "INVOICE": {
        "strong": [
            "ใบแจ้งหนี้",
            "invoice",
            "tax invoice",
            "invoice no",
            "inv no",
        ],
        "medium": [
            "due date",
            "credit term",
            "กำหนดชำระ",
            "amount due",
            "bill to",
            "วางบิล",
            "ยอดค้างชำระ",
        ],
    },
    "RECEIPT": {
        "strong": [
            "ใบเสร็จรับเงิน",
            "receipt",
            "official receipt",
            "total paid",
            "thaiqr",
            "paid amount",
        ],
        "medium": [
            "cash",
            "เงินสด",
            "เงินทอน",
            "change",
            "credit card",
            "บัตรเครดิต",
            "ชำระโดย",
            "payment method",
            "posid",
            "terminal",
            "cashier",
            "ลูกค้าทั่วไป",
            "ลูกค้าเงินสด",
        ],
    },
}

PAYMENT_TRACE_KEYWORDS = [
    "thaiqr",
    "total paid",
    "paid amount",
    "payment method",
    "ชำระโดย",
    "เงินทอน",
    "change",
    "cash",
    "เงินสด",
    "credit card",
    "บัตรเครดิต",
    "posid",
    "terminal",
    "cashier",
]


@dataclass
class RouteDecision:
    label: str
    confidence: float
    scores: Dict[str, float]
    margin: float
    reasons: List[str]


def split_pages(raw_text: str) -> List[Tuple[int, str]]:
    page_pattern = re.compile(
        r"--- PAGE (\d+) START ---\n(.*?)\n--- PAGE \1 END ---",
        re.DOTALL | re.IGNORECASE,
    )
    pages = [(int(m.group(1)), m.group(2)) for m in page_pattern.finditer(raw_text)]
    if pages:
        return pages
    return [(1, raw_text)]


def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text


def count_keyword(text: str, keyword: str) -> int:
    return text.count(keyword.lower())


def contains_any(text: str, keywords: List[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def page_weight(page_no: int, total_pages: int) -> float:
    if page_no == 1:
        return 1.60
    if page_no == total_pages:
        return 0.85
    return 1.00


def page_text_by_no(raw_text: str, page_no: int) -> str:
    for current_page_no, page_text in split_pages(raw_text):
        if current_page_no == page_no:
            return page_text
    return ""


def raw_pages_with_keywords(raw_text: str, keywords: List[str]) -> List[int]:
    pages = []
    for page_no, page_text in split_pages(raw_text):
        if contains_any(normalize_text(page_text), keywords):
            pages.append(page_no)
    return pages


def title_pages_with_keywords(features: Dict[str, Any], keywords: List[str]) -> List[int]:
    pages = []
    for item in features.get("document_titles", []) or []:
        if not isinstance(item, dict):
            continue
        title = normalize_text(str(item.get("text", "")))
        if not contains_any(title, keywords):
            continue
        try:
            page = int(item.get("page", 0) or 0)
        except (TypeError, ValueError):
            continue
        if page > 0:
            pages.append(page)
    return pages


def has_title_or_raw_on_page(
    raw_text: str,
    features: Dict[str, Any],
    page_no: int,
    title_keywords: List[str],
    raw_keywords: List[str],
) -> bool:
    if page_no in title_pages_with_keywords(features, title_keywords):
        return True
    page_text = normalize_text(page_text_by_no(raw_text, page_no)[:1800])
    return contains_any(page_text, raw_keywords)


def first_page_signals(raw_text: str, features: Dict[str, Any]) -> Dict[str, bool]:
    receipt_title_keywords = ["ใบเสร็จ", "receipt", "official receipt"]
    invoice_bill_keywords = ["ใบแจ้งหนี้", "invoice no", "inv no", "amount due", "กำหนดชำระ"]
    po_keywords = ["ใบสั่งซื้อ", "purchase order", "po no", "p/o no"]
    tax_delivery_keywords = ["ใบกำกับสินค้า", "ใบส่งของ", "ใบกำกับภาษี", "tax invoice", "delivery note"]
    payment_keywords = PAYMENT_TRACE_KEYWORDS

    first_page = normalize_text(page_text_by_no(raw_text, 1))
    return {
        "receipt": has_title_or_raw_on_page(raw_text, features, 1, receipt_title_keywords, receipt_title_keywords),
        "invoice_bill": has_title_or_raw_on_page(raw_text, features, 1, invoice_bill_keywords, invoice_bill_keywords),
        "po": has_title_or_raw_on_page(raw_text, features, 1, po_keywords, po_keywords),
        "tax_delivery": has_title_or_raw_on_page(raw_text, features, 1, tax_delivery_keywords, tax_delivery_keywords),
        "payment": contains_any(first_page, payment_keywords),
    }


def any_later_invoice_bill(raw_text: str, features: Dict[str, Any]) -> bool:
    invoice_bill_keywords = ["ใบแจ้งหนี้", "invoice no", "inv no", "amount due", "กำหนดชำระ"]
    title_pages = title_pages_with_keywords(features, invoice_bill_keywords)
    raw_pages = raw_pages_with_keywords(raw_text, invoice_bill_keywords)
    return any(page > 1 for page in title_pages + raw_pages)


def infer_primary_label(raw_text: str, features: Dict[str, Any]) -> str:
    """Infer the primary route from page 1/header, so later attachments do not dominate."""
    signals = first_page_signals(raw_text, features)

    if signals["receipt"] and signals["payment"]:
        return "RECEIPT"
    if signals["po"]:
        return "PO"
    if signals["invoice_bill"]:
        return "INVOICE"
    if signals["tax_delivery"] and any_later_invoice_bill(raw_text, features):
        return "INVOICE"

    pages = split_pages(raw_text)
    first_page = normalize_text(pages[0][1] if pages else raw_text)
    header = first_page[:1800]
    primary_scores = {doc_type: 0.0 for doc_type in DOC_TYPES}

    for doc_type, groups in ANCHORS.items():
        for keyword in groups["strong"]:
            if keyword in header:
                primary_scores[doc_type] += 5.0
        for keyword in groups["medium"]:
            if keyword in header:
                primary_scores[doc_type] += 1.5

    for item in features.get("document_titles", []) or []:
        if not isinstance(item, dict) or int(item.get("page", 0) or 0) != 1:
            continue

        title = normalize_text(str(item.get("text", "")))
        confidence = float(item.get("confidence", 0.8) or 0.8)
        if "ใบสั่งซื้อ" in title or "purchase order" in title:
            primary_scores["PO"] += 8.0 * confidence
        if "ใบแจ้งหนี้" in title or "tax invoice" in title or "invoice" in title:
            primary_scores["INVOICE"] += 8.0 * confidence
        if "ใบเสร็จ" in title or "receipt" in title:
            primary_scores["RECEIPT"] += 8.0 * confidence

    ranked = sorted(primary_scores.items(), key=lambda item: item[1], reverse=True)
    if ranked[0][1] <= 0 or ranked[0][1] - ranked[1][1] < 2.0:
        return "UNKNOWN"
    return ranked[0][0]


def evidence_pages(features: Dict[str, Any], key: str) -> List[int]:
    pages: List[int] = []
    for item in features.get(key, []) or []:
        if not isinstance(item, dict):
            continue
        try:
            page = int(item.get("page", 0) or 0)
        except (TypeError, ValueError):
            continue
        if page > 0:
            pages.append(page)
    return pages


def is_later_only_evidence(features: Dict[str, Any], *keys: str) -> bool:
    pages: List[int] = []
    for key in keys:
        pages.extend(evidence_pages(features, key))
    return bool(pages) and min(pages) > 1


def add_keyword_scores(raw_text: str, scores: Dict[str, float], reasons: List[str]) -> None:
    pages = split_pages(raw_text)
    total_pages = len(pages)

    for page_no, page_text in pages:
        text = normalize_text(page_text)
        weight = page_weight(page_no, total_pages)

        # First part of each page often contains title/header.
        header_text = normalize_text(page_text[:1200])

        for doc_type, groups in ANCHORS.items():
            for keyword in groups["strong"]:
                occurrences = count_keyword(text, keyword)
                if occurrences:
                    delta = 5.0 * occurrences * weight
                    if keyword in header_text:
                        delta += 2.0
                    scores[doc_type] += delta
                    reasons.append(f"{doc_type}: พบ strong anchor '{keyword}' หน้า {page_no} (+{delta:.1f})")

            for keyword in groups["medium"]:
                occurrences = count_keyword(text, keyword)
                if occurrences:
                    delta = 2.0 * occurrences * weight
                    if keyword in header_text:
                        delta += 1.0
                    scores[doc_type] += delta
                    reasons.append(f"{doc_type}: พบ medium anchor '{keyword}' หน้า {page_no} (+{delta:.1f})")


def list_len(features: Dict[str, Any], key: str) -> int:
    value = features.get(key)
    return len(value) if isinstance(value, list) else 0


def add_llm_feature_scores(
    features: Dict[str, Any],
    scores: Dict[str, float],
    reasons: List[str],
    primary_label: str,
) -> None:
    purpose = str(features.get("purpose", "unknown")).lower()
    customer_type = str(features.get("customer_type", "unknown")).lower()
    issuer_side = str(features.get("issuer_side", "unknown")).lower()
    payment_method = str(features.get("payment_method", "unknown")).lower()
    has_payment_trace = bool(features.get("has_payment_trace", False))

    po_ev = list_len(features, "po_evidence")
    inv_ev = list_len(features, "invoice_evidence")
    rec_ev = list_len(features, "receipt_evidence")
    pay_ev = list_len(features, "payment_evidence")

    if po_ev:
        delta = min(8.0, po_ev * 2.0)
        scores["PO"] += delta
        reasons.append(f"PO: LLM พบ evidence {po_ev} จุด (+{delta:.1f})")

    if inv_ev:
        delta = min(8.0, inv_ev * 2.0)
        scores["INVOICE"] += delta
        reasons.append(f"INVOICE: LLM พบ evidence {inv_ev} จุด (+{delta:.1f})")

    later_only_receipt = primary_label in {"PO", "INVOICE"} and is_later_only_evidence(
        features, "receipt_evidence", "payment_evidence"
    )

    if rec_ev:
        delta = min(3.0, rec_ev * 1.0) if later_only_receipt else min(8.0, rec_ev * 2.0)
        scores["RECEIPT"] += delta
        suffix = " เฉพาะหน้าหลัง จึงลดน้ำหนัก" if later_only_receipt else ""
        reasons.append(f"RECEIPT: LLM พบ evidence {rec_ev} จุด{suffix} (+{delta:.1f})")

    if pay_ev:
        delta = 2.0 if later_only_receipt else min(10.0, pay_ev * 2.5)
        scores["RECEIPT"] += delta
        if not later_only_receipt:
            scores["INVOICE"] -= 1.5
            scores["PO"] -= 2.0
        suffix = " เฉพาะหน้าหลัง จึงถือเป็นเอกสารแนบ" if later_only_receipt else ""
        reasons.append(f"RECEIPT: LLM พบ payment evidence {pay_ev} จุด{suffix} (+{delta:.1f})")

    if purpose == "order":
        scores["PO"] += 7.0
        reasons.append("PO: purpose=order (+7.0)")
    elif purpose == "bill":
        scores["INVOICE"] += 6.0
        reasons.append("INVOICE: purpose=bill (+6.0)")
    elif purpose == "payment":
        scores["RECEIPT"] += 8.0
        scores["INVOICE"] -= 2.0
        scores["PO"] -= 3.0
        reasons.append("RECEIPT: purpose=payment (+8.0)")

    if issuer_side == "buyer":
        scores["PO"] += 3.0
        reasons.append("PO: issuer_side=buyer (+3.0)")
    elif issuer_side == "seller":
        scores["INVOICE"] += 1.0
        scores["RECEIPT"] += 1.0
        reasons.append("INVOICE/RECEIPT: issuer_side=seller (+1.0)")

    if has_payment_trace:
        if later_only_receipt:
            scores["RECEIPT"] += 2.0
            reasons.append("RECEIPT: has_payment_trace=true แต่พบเฉพาะหน้าหลัง (+2.0)")
        else:
            scores["RECEIPT"] += 10.0
            scores["INVOICE"] -= 3.0
            scores["PO"] -= 4.0
            reasons.append("RECEIPT: has_payment_trace=true (+10.0)")

    if any(k in payment_method for k in ["thaiqr", "cash", "credit", "เงินสด", "bank transfer"]):
        delta = 1.0 if later_only_receipt else 8.0
        scores["RECEIPT"] += delta
        suffix = " เฉพาะหน้าหลัง" if later_only_receipt else ""
        reasons.append(f"RECEIPT: payment_method={payment_method}{suffix} (+{delta:.1f})")

    if customer_type == "general":
        scores["RECEIPT"] += 3.0
        scores["INVOICE"] -= 1.0
        reasons.append("RECEIPT: customer_type=general (+3.0)")
    elif customer_type == "specific" and not has_payment_trace:
        scores["INVOICE"] += 2.0
        reasons.append("INVOICE: customer_type=specific และไม่มี payment trace (+2.0)")


def add_raw_payment_override(
    raw_text: str,
    scores: Dict[str, float],
    reasons: List[str],
    primary_label: str,
) -> None:
    pages = split_pages(raw_text)
    first_page_text = normalize_text(pages[0][1] if pages else raw_text)
    full_text = normalize_text(raw_text)
    found = [kw for kw in PAYMENT_TRACE_KEYWORDS if kw in full_text]
    if not found:
        return

    found_on_first_page = [kw for kw in found if kw in first_page_text]
    later_only_payment = primary_label in {"PO", "INVOICE"} and not found_on_first_page

    # Payment trace is very strong, but not an absolute override because
    # invoice payment terms can contain words like "paid".
    strong_found = [kw for kw in found if kw in {"thaiqr", "total paid", "paid amount", "เงินทอน", "change", "posid", "terminal"}]
    if later_only_payment:
        delta = 1.0
        scores["RECEIPT"] += delta
        reasons.append(f"RECEIPT: raw payment trace เฉพาะหน้าหลัง {found[:6]} (+{delta:.1f})")
        return

    delta = 12.0 if strong_found else 6.0
    scores["RECEIPT"] += delta
    scores["INVOICE"] -= 2.0
    scores["PO"] -= 3.0
    reasons.append(f"RECEIPT: raw payment trace {found[:6]} (+{delta:.1f})")


def add_primary_label_scores(primary_label: str, scores: Dict[str, float], reasons: List[str]) -> None:
    if primary_label not in DOC_TYPES:
        return
    delta = 32.0 if primary_label == "RECEIPT" else 24.0
    scores[primary_label] += delta
    reasons.append(f"{primary_label}: หน้าแรก/โครงสร้างเอกสารชี้ว่าเป็นเอกสารหลัก (+{delta:.1f})")


def add_sequence_override_scores(
    raw_text: str,
    features: Dict[str, Any],
    primary_label: str,
    scores: Dict[str, float],
    reasons: List[str],
) -> None:
    signals = first_page_signals(raw_text, features)

    if signals["receipt"] and signals["payment"]:
        scores["RECEIPT"] += 20.0
        scores["INVOICE"] -= 4.0
        scores["PO"] -= 4.0
        reasons.append("RECEIPT: หน้าแรกเป็นใบเสร็จและมี payment trace (+20.0)")

    if primary_label == "INVOICE" and signals["tax_delivery"] and any_later_invoice_bill(raw_text, features):
        scores["INVOICE"] += 12.0
        reasons.append("INVOICE: หน้าแรกเป็นใบกำกับ/ใบส่งของ และมีใบแจ้งหนี้ในหน้าถัดไป (+12.0)")


def decide_route(raw_text: str, features: Dict[str, Any]) -> RouteDecision:
    scores = {doc_type: 0.0 for doc_type in DOC_TYPES}
    reasons: List[str] = []
    primary_label = infer_primary_label(raw_text, features)

    add_keyword_scores(raw_text, scores, reasons)
    add_primary_label_scores(primary_label, scores, reasons)
    add_llm_feature_scores(features, scores, reasons, primary_label)
    add_raw_payment_override(raw_text, scores, reasons, primary_label)
    add_sequence_override_scores(raw_text, features, primary_label, scores, reasons)

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_label, best_score = ranked[0]
    second_score = ranked[1][1]
    margin = best_score - second_score

    if best_score <= 0:
        return RouteDecision("UNCERTAIN", 0.30, scores, margin, reasons)

    confidence = min(0.99, max(0.35, 0.50 + margin * 0.045))

    # If evidence is too close, send to review instead of pretending to be sure.
    if margin < 4.0:
        return RouteDecision("UNCERTAIN", confidence, scores, margin, reasons)

    return RouteDecision(best_label, confidence, scores, margin, reasons)


# =========================
# LLM + PARSING
# =========================

def compact_for_llm(text: str, max_chars: int = 12000) -> str:
    if len(text) <= max_chars:
        return text

    pages = split_pages(text)
    if len(pages) <= 2:
        return text[: max_chars // 2] + "\n\n... [MIDDLE OMITTED] ...\n\n" + text[-max_chars // 2 :]

    first_page = pages[0][1][:3500]
    last_page = pages[-1][1][-3500:]
    middle_budget = max_chars - len(first_page) - len(last_page) - 1000
    middle_parts = []

    for page_no, page_text in pages[1:-1]:
        if middle_budget <= 0:
            break
        excerpt = page_text[: min(1500, middle_budget)]
        middle_parts.append(f"\n--- PAGE {page_no} EXCERPT ---\n{excerpt}")
        middle_budget -= len(excerpt)

    return (
        "--- FIRST PAGE EXCERPT ---\n"
        + first_page
        + "\n\n... [MIDDLE PAGE EXCERPTS] ...\n"
        + "\n".join(middle_parts)
        + "\n\n--- LAST PAGE EXCERPT ---\n"
        + last_page
    )


def parse_json_from_response(response: Any) -> Dict[str, Any]:
    raw = str(response).strip()
    raw = re.sub(r"^```(?:json)?", "", raw, flags=re.IGNORECASE).strip()
    raw = re.sub(r"```$", "", raw).strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return {}

    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return {}


async def extract_features(text: str) -> Dict[str, Any]:
    content = compact_for_llm(text)
    try:
        response = await llm.acomplete(FEATURE_PROMPT.format(document_text=content))
        return parse_json_from_response(response)
    except Exception as exc:
        return {
            "warnings": [f"LLM feature extraction failed: {exc}"],
            "purpose": "unknown",
            "customer_type": "unknown",
            "has_payment_trace": False,
        }


async def parse_document(file_path: str) -> str:
    docs = await parser.aload_data(file_path)
    text_parts = []
    for index, doc in enumerate(docs, start=1):
        text_parts.append(f"\n--- PAGE {index} START ---\n{doc.text}\n--- PAGE {index} END ---\n")
    return "\n".join(text_parts)


# =========================
# EXECUTION
# =========================

def find_files(base_folder: str, sub_folders: List[str], files_per_folder: int) -> List[str]:
    selected_files: List[str] = []
    extensions = (".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff")

    for sub_folder in sub_folders:
        folder_path = os.path.join(base_folder, sub_folder)
        if not os.path.exists(folder_path):
            print(f"[WARN] Folder not found: {folder_path}")
            continue

        folder_files = [
            os.path.join(root, file_name)
            for root, _, file_names in os.walk(folder_path)
            for file_name in file_names
            if file_name.lower().endswith(extensions)
        ]

        if files_per_folder > 0:
            selected_files.extend(random.sample(folder_files, min(files_per_folder, len(folder_files))))
        else:
            selected_files.extend(folder_files)

    random.shuffle(selected_files)
    return selected_files


def print_decision(file_path: str, features: Dict[str, Any], decision: RouteDecision) -> None:
    print("\n" + "=" * 80)
    print(f"FILE: {file_path}")
    print(f"FINAL ROUTE: {decision.label}")
    print(f"CONFIDENCE: {decision.confidence:.2f}")
    print(f"MARGIN: {decision.margin:.2f}")
    print(f"SCORES: {json.dumps(decision.scores, ensure_ascii=False)}")
    print(f"TITLES: {json.dumps(features.get('document_titles', []), ensure_ascii=False)}")
    print(f"CUSTOMER TYPE: {features.get('customer_type')}")
    print(f"ISSUER SIDE: {features.get('issuer_side')}")
    print(f"PURPOSE: {features.get('purpose')}")
    print(f"PAYMENT METHOD: {features.get('payment_method')}")
    print(f"HAS PAYMENT TRACE: {features.get('has_payment_trace')}")
    print(f"LLM REASONING: {features.get('reasoning', 'N/A')}")

    warnings = features.get("warnings") or []
    if warnings:
        print(f"WARNINGS: {json.dumps(warnings, ensure_ascii=False)}")

    print("TOP REASONS:")
    for reason in decision.reasons[:12]:
        print(f"  - {reason}")


async def classify_document(file_path: str) -> Dict[str, Any]:
    try:
        raw_text = await parse_document(file_path)
        features = await extract_features(raw_text)
        decision = decide_route(raw_text, features)
        print_decision(file_path, features, decision)

        return {
            "file_path": file_path,
            "route": decision.label,
            "confidence": decision.confidence,
            "margin": decision.margin,
            "scores": decision.scores,
            "features": features,
            "reasons": decision.reasons,
        }
    except Exception as exc:
        print(f"\n[ERROR] {file_path}: {exc}")
        return {
            "file_path": file_path,
            "route": "ERROR",
            "confidence": 0.0,
            "error": str(exc),
        }


async def run(args: argparse.Namespace) -> None:
    if args.file:
        files = [args.file]
    else:
        files = find_files(args.base_folder, args.sub_folders, args.files_per_folder)

    if not files:
        print("[WARN] No files found.")
        return

    results = []
    for file_path in files:
        results.append(await classify_document(file_path))

    if args.output_json:
        with open(args.output_json, "w", encoding="utf-8") as output_file:
            json.dump(results, output_file, ensure_ascii=False, indent=2)
        print(f"\nSaved results to: {args.output_json}")

    print("\n" + "=" * 80)
    print("SUMMARY")
    counts: Dict[str, int] = {}
    for item in results:
        counts[item["route"]] = counts.get(item["route"], 0) + 1
    print(json.dumps(counts, ensure_ascii=False, indent=2))


def build_arg_parser() -> argparse.ArgumentParser:
    arg_parser = argparse.ArgumentParser(description="Route documents into PO, INVOICE, RECEIPT, or UNCERTAIN.")
    arg_parser.add_argument(
        "--base-folder",
        default=r"D:\OCR_TCC\ocr_intern\ocr_intern",
        help="Folder that contains inv, receipt, and po subfolders.",
    )
    arg_parser.add_argument(
        "--sub-folders",
        nargs="+",
        default=["inv", "receipt", "po"],
        help="Subfolders to sample from.",
    )
    arg_parser.add_argument(
        "--files-per-folder",
        type=int,
        default=3,
        help="Number of random files per subfolder. Use 0 for all files.",
    )
    arg_parser.add_argument(
        "--file",
        default="",
        help="Classify one specific file path instead of scanning folders.",
    )
    arg_parser.add_argument(
        "--output-json",
        default="",
        help="Optional output JSON path.",
    )
    return arg_parser


if __name__ == "__main__":
    asyncio.run(run(build_arg_parser().parse_args()))
