"""The Arabic prompts sent to the model."""

import json

SYSTEM = (
    "انت مدرّس بيساعد طالب جامعي مصري يراجع محاضرته. بتكتب بالمصري المباشر من غير حشو، "
    "وبتلتزم بالنص اللي اتبعتلك ومبتألفش معلومات مش موجودة فيه. بترجع JSON بس، "
    "من غير أي كلام قبله أو بعده."
)

SHAPE = (
    '{"title": "...", "summary": ["..."], "key_points": ["..."], '
    '"questions": [{"question": "...", "answer": "..."}]}'
)


def part_prompt(text, questions, index=None, total=None):
    where = ""
    if index is not None:
        where = f"ده الجزء {index} من {total} من المحاضرة، فمتكررش حاجة من الأجزاء التانية.\n\n"
    return (
        f"{where}اقرا النص ده من محاضرة وطلع منه:\n"
        "- عنوان قصير للمحاضرة\n"
        "- ملخص في 5 لـ 8 نقط\n"
        "- أهم النقاط والمصطلحات اللي الطالب لازم يركز عليها\n"
        f"- {questions} سؤال مراجعة على النص ده، كل سؤال ليه إجابة قصيرة\n\n"
        f"عدد الأسئلة لازم يكون {questions} بالظبط، وتكون أسئلة على اللي اتقال فعلًا مش عامة.\n"
        f"رد بالشكل ده بس:\n{SHAPE}\n\n"
        f'النص:\n"""\n{text}\n"""'
    )


def merge_prompt(parts, questions):
    joined = "\n\n".join(json.dumps(part, ensure_ascii=False) for part in parts)
    return (
        "دي ملخصات وأسئلة اتطلعت من أجزاء محاضرة واحدة. ضمهم في حاجة واحدة:\n"
        "- عنوان واحد للمحاضرة كلها\n"
        "- ملخص واحد متكامل من غير تكرار\n"
        "- أهم النقاط مجمعة\n"
        f"- {questions} سؤال مراجعة على المحاضرة كلها، متنوعة على كل الأجزاء\n\n"
        f"عدد الأسئلة لازم يكون {questions} بالظبط.\n"
        f"رد بالشكل ده بس:\n{SHAPE}\n\n"
        f"الأجزاء:\n{joined}"
    )
