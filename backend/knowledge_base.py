import json
import os
import re
from typing import Any


SOP_KEYWORDS_BY_ID: dict[str, list[str]] = {
    "SOP-001": ["stress", "overwhelmed", "support", "feelings", "upset", "struggling", "distress"],
    "SOP-002": ["self-harm", "suicide", "kill", "harm", "hurt myself", "hurt someone", "urgent", "danger"],
    "SOP-003": ["anxiety", "anxious", "panic", "panicking", "worried", "worry", "fear", "racing heart", "restless", "nervous"],
    "SOP-004": ["resource", "helpline", "help", "professional", "hospital", "emergency", "counselor", "doctor"],
    "SOP-005": ["sad", "depressed", "depression", "hopeless", "empty", "numb", "worthless", "unmotivated", "crying", "low mood"],
    "SOP-006": ["exam", "exams", "college", "school", "study", "assignment", "work", "job", "burnout", "exhausted", "deadline", "overworked"],
    "SOP-007": ["sleep", "insomnia", "sleepless", "nightmare", "nightmares", "tired", "fatigue", "awake", "restless night"],
    "SOP-008": ["lonely", "alone", "isolated", "disconnected", "grief", "grieving", "loss", "lost someone", "breakup", "bereavement"],
    "SOP-009": ["alcohol", "drinking", "drink", "substance", "drug", "drugs", "craving", "cravings", "relapse", "addiction"],
}


def _parse_sop_markdown(path: str, filename: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        content = handle.read()

    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    doc_id_match = re.search(r"^-\s*Document ID:\s*(.+)$", content, re.MULTILINE)
    version_match = re.search(r"^-\s*Version:\s*(.+)$", content, re.MULTILINE)
    status_match = re.search(r"^-\s*Approval status:\s*(.+)$", content, re.MULTILINE)

    sections = re.split(r"^##\s+", content, flags=re.MULTILINE)
    section_names: list[str] = []
    excerpt_parts: list[str] = []
    for block in sections[1:]:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        heading = lines[0]
        if heading.lower() == "limitation":
            continue
        section_names.append(heading)
        body = " ".join(re.sub(r"^(\d+\.|-)\s*", "", line) for line in lines[1:])
        if body:
            excerpt_parts.append(body)

    doc_id = doc_id_match.group(1).strip() if doc_id_match else filename.replace(".md", "").upper()
    title = title_match.group(1).strip() if title_match else filename
    version = version_match.group(1).strip() if version_match else "1.0"
    approval_status = status_match.group(1).strip() if status_match else "Draft"
    keywords = list(SOP_KEYWORDS_BY_ID.get(doc_id, []))
    if not keywords:
        keywords = [w for w in re.findall(r"[a-z]{4,}", title.lower()) if w not in {"support", "distress"}]

    return {
        "document_id": doc_id,
        "title": title,
        "section": " & ".join(section_names) if section_names else "Guidance",
        "version": version,
        "approval_status": approval_status,
        "source_file": filename,
        "keywords": keywords,
        "excerpt": " ".join(excerpt_parts)[:600] or title,
    }


def load_sops(knowledge_base_dir: str) -> list[dict[str, Any]]:
    sop_dir = os.path.join(knowledge_base_dir, "approved_project_sops")
    if not os.path.isdir(sop_dir):
        return []
    sops: list[dict[str, Any]] = []
    for filename in sorted(os.listdir(sop_dir)):
        if filename.endswith(".md"):
            sops.append(_parse_sop_markdown(os.path.join(sop_dir, filename), filename))
    return sops


def load_resources(knowledge_base_dir: str) -> list[dict[str, Any]]:
    resource_file = os.path.join(knowledge_base_dir, "resource_directory", "india_verified_support_resources.json")
    if not os.path.isfile(resource_file):
        return []
    with open(resource_file, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    verification_status = data.get("verification_status", "Verification required before release")
    resources = []
    for item in data.get("resources", []):
        resources.append(
            {
                "id": item.get("id", ""),
                "name": item.get("name", ""),
                "phone": item.get("phone"),
                "availability": item.get("availability", ""),
                "source": item.get("source", ""),
                "last_verified": item.get("last_verified") or verification_status.replace("_", " ").capitalize(),
            }
        )
    return resources
