"""Checking what the model wrote and turning it into a markdown file."""

import re

REQUIRED = ("title", "summary", "key_points", "questions")


class NotesError(RuntimeError):
    pass


def check(data, questions):
    if not isinstance(data, dict):
        raise NotesError("the model did not return an object")
    for key in REQUIRED:
        if key not in data:
            raise NotesError(f"the answer is missing '{key}'")
    if not isinstance(data["questions"], list):
        raise NotesError("'questions' is not a list")
    clean = []
    for item in data["questions"]:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        if question:
            clean.append({"question": question, "answer": answer})
    if len(clean) < questions:
        raise NotesError(
            f"the model wrote {len(clean)} questions, {questions} were asked for"
        )
    data = dict(data)
    data["questions"] = clean[:questions]
    data["summary"] = [str(item).strip() for item in data.get("summary") or [] if str(item).strip()]
    data["key_points"] = [
        str(item).strip() for item in data.get("key_points") or [] if str(item).strip()
    ]
    data["title"] = str(data.get("title") or "محاضرة").strip()
    return data


def build_markdown(data, meta, questions):
    lines = [
        f"# {data['title']}",
        "",
        f"المصدر: {meta['source']} · المدة: {meta['duration']} · اتكتب: {meta['date']}",
        "",
        "## ملخص",
        "",
    ]
    lines += [f"- {item}" for item in data["summary"]] or ["- (مفيش)"]
    lines += ["", "## أهم النقاط", ""]
    lines += [f"- {item}" for item in data["key_points"]] or ["- (مفيش)"]
    lines += ["", f"## أسئلة المراجعة ({len(data['questions'])})", ""]
    for index, item in enumerate(data["questions"], start=1):
        lines.append(f"{index}. {item['question']}")
    lines += ["", "## الإجابات", ""]
    for index, item in enumerate(data["questions"], start=1):
        answer = item["answer"] or "(مفيش إجابة)"
        lines.append(f"{index}. {answer}")
    return "\n".join(lines).rstrip() + "\n"


def format_duration(seconds):
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def split_text(text, max_chars=18000):
    """Cut a long transcript on paragraph breaks so each call stays inside the context."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return [text]
    parts, current = [], ""
    for paragraph in paragraphs:
        candidate = paragraph if not current else current + "\n\n" + paragraph
        if len(candidate) > max_chars and current:
            parts.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts
