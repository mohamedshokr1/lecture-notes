"""Command line entry point."""

import argparse
import datetime
import shutil
import sys
from pathlib import Path

from . import asr, audio, config, llm, notes, prompts


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="lecturenotes",
        description="Turn a recorded lecture into a transcript, a summary and review questions.",
    )
    parser.add_argument("input", nargs="?", help="lecture audio or video file")
    parser.add_argument(
        "--transcript", help="skip the audio and use this text file as the transcript"
    )
    parser.add_argument("-o", "--out", default="out", help="output folder (default: out)")
    parser.add_argument("--asr", choices=asr.PROVIDERS, help="speech to text provider")
    parser.add_argument("--llm", choices=llm.PROVIDERS, help="model provider for the summary")
    parser.add_argument("--model", help="model name for the summary step")
    parser.add_argument("--lang", default="ar", help="spoken language (default: ar)")
    parser.add_argument("--questions", type=int, default=20, help="how many review questions")
    parser.add_argument(
        "--chunk-seconds", type=int, default=900, help="split the audio every N seconds (default 900)"
    )
    parser.add_argument(
        "--max-chars", type=int, default=18000, help="max transcript characters per model call"
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    config.load_env()

    asr_provider = args.asr or config.get("LECTURE_ASR_PROVIDER", "deepgram")
    llm_provider = args.llm or config.get("LECTURE_LLM_PROVIDER", "gemini")
    if asr_provider not in asr.PROVIDERS:
        print(f"unknown asr provider: {asr_provider}", file=sys.stderr)
        return 2
    if llm_provider not in llm.PROVIDERS:
        print(f"unknown llm provider: {llm_provider}", file=sys.stderr)
        return 2
    llm_model = args.model or config.get("LECTURE_LLM_MODEL")

    if not args.input and not args.transcript:
        print("give me an audio file or --transcript", file=sys.stderr)
        return 2

    source = Path(args.input) if args.input else Path(args.transcript)
    if args.input and not source.is_file():
        print(f"file not found: {source}", file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    tmp = None
    try:
        if args.transcript:
            transcript = Path(args.transcript).read_text(encoding="utf-8").strip()
            total_seconds = 0.0
            print(f"[1/4] using the transcript in {args.transcript}")
            transcript_path = out_dir / f"{source.stem}.txt"
            if transcript_path.resolve() != Path(args.transcript).resolve():
                transcript_path.write_text(transcript + "\n", encoding="utf-8")
            print(f"[2/4] skipped, {len(transcript.split())} words ready")
        else:
            print(f"[1/4] extracting audio from {source.name}")
            parts, tmp = audio.prepare(source, args.chunk_seconds)
            total_seconds = sum(audio.duration(part) for part in parts)

            texts = []
            for index, part in enumerate(parts, start=1):
                print(f"[2/4] transcribing part {index}/{len(parts)} with {asr_provider}")
                texts.append(asr.transcribe(part, provider=asr_provider, language=args.lang))
            transcript = "\n\n".join(text.strip() for text in texts if text.strip())
            if not transcript:
                print("the recording came back empty", file=sys.stderr)
                return 1

            transcript_path = out_dir / f"{source.stem}.txt"
            transcript_path.write_text(transcript + "\n", encoding="utf-8")
            print(f"[3/4] transcript written to {transcript_path} ({len(transcript.split())} words)")

        client = llm.Client(
            provider=llm_provider,
            model=llm_model,
            base_url=config.get("LECTURE_LLM_BASE_URL"),
            api_key=config.get("LECTURE_LLM_API_KEY"),
        )
        where = ""
        if config.get("LECTURE_LLM_BASE_URL"):
            where = f" at {client.base_url}"
        print(f"[4/4] asking {llm_provider}:{client.model}{where} for the summary and questions")
        pieces = notes.split_text(transcript, args.max_chars)
        if len(pieces) == 1:
            answer = client.chat_json(
                [
                    {"role": "system", "content": prompts.SYSTEM},
                    {"role": "user", "content": prompts.part_prompt(transcript, args.questions)},
                ]
            )
        else:
            partials = []
            for index, piece in enumerate(pieces, start=1):
                print(f"      part {index}/{len(pieces)}")
                partials.append(
                    client.chat_json(
                        [
                            {"role": "system", "content": prompts.SYSTEM},
                            {
                                "role": "user",
                                "content": prompts.part_prompt(
                                    piece, args.questions, index, len(pieces)
                                ),
                            },
                        ]
                    )
                )
            answer = client.chat_json(
                [
                    {"role": "system", "content": prompts.SYSTEM},
                    {"role": "user", "content": prompts.merge_prompt(partials, args.questions)},
                ]
            )

        data = notes.check(answer, args.questions)
        markdown = notes.build_markdown(
            data,
            {
                "source": source.name,
                "duration": notes.format_duration(total_seconds) if total_seconds else "—",
                "date": datetime.date.today().isoformat(),
            },
            args.questions,
        )
        notes_path = out_dir / f"{source.stem}.md"
        notes_path.write_text(markdown, encoding="utf-8")
        print(f"done: {notes_path} ({len(data['questions'])} questions, {client.calls} model calls)")
        return 0
    except (audio.AudioError, asr.AsrError, llm.LLMError, notes.NotesError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
