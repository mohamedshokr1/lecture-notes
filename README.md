# lecture-notes

Give it a recorded lecture and it writes you a transcript, a short summary, and 20 review questions with answers.

I record my lectures, then never listen to them again. This turns the recording into something I can read the night before the exam.

## How it works

1. `ffmpeg` pulls the audio out of the file and converts it to 16 kHz mono wav.
2. Long recordings are cut into 15 minute chunks so the speech service accepts them.
3. Each chunk goes to a speech-to-text service and comes back as text.
4. The transcript goes to a chat model, which writes the summary, the key points and 20 questions.
5. If the transcript is longer than one model call can take, it is summarized part by part and the parts are merged into one set of notes.

Output is Arabic, because the lectures are in Arabic. The prompts are in Arabic too.

## What you need

- Python 3.9 or newer. Standard library only, no packages to install.
- `ffmpeg` on your machine:
  - Windows: from ffmpeg.org, or `winget install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
  - macOS: `brew install ffmpeg`
- One key for speech-to-text and one for the summary step. They can come from the same company or from two different ones.

## Run it

```bash
git clone https://github.com/mohamedshokr1/lecture-notes.git
cd lecture-notes
cp .env.example .env      # put your keys in there
python3 -m lecturenotes lecture.mp3
```

You get two files in `out/`:

- `lecture.txt` the full transcript
- `lecture.md` the summary, the key points, the 20 questions and the answers

Already have a transcript from somewhere else? Skip the audio:

```bash
python3 -m lecturenotes --transcript lecture.txt -o out
```

## Options

| Option | Default | What it does |
| --- | --- | --- |
| `-o`, `--out` | `out` | output folder |
| `--transcript` | | use this text file instead of transcribing audio |
| `--asr` | from `.env` (`deepgram`) | `deepgram`, `groq` or `openai` |
| `--llm` | from `.env` (`gemini`) | `gemini`, `groq` or `openai` |
| `--model` | provider default | model name for the summary step |
| `--questions` | `20` | how many review questions |
| `--lang` | `ar` | spoken language |
| `--chunk-seconds` | `900` | cut the audio every N seconds |
| `--max-chars` | `18000` | max transcript characters per model call |

## Keys

Nothing runs without keys, and there are no keys in this repo. Put them in a `.env` file next to the code. `.env` is gitignored.

### Speech to text

**Deepgram (the one I use)**

1. Sign up at [console.deepgram.com](https://console.deepgram.com). You get **$200 of credit** and it does not ask for a card.
2. Open **API Keys**, then **Create a New API Key**.
3. In `.env`:
   ```
   LECTURE_ASR_PROVIDER=deepgram
   DEEPGRAM_API_KEY=...
   ```
4. Nova-3 handles Arabic well. It costs about $0.0043 per minute, so the $200 credit is roughly 770 hours of audio.

**Groq**

1. Sign up at [console.groq.com](https://console.groq.com), no card needed.
2. **API Keys**, then **Create API Key**.
3. In `.env`:
   ```
   LECTURE_ASR_PROVIDER=groq
   GROQ_API_KEY=gsk_...
   ```
4. There is a free plan with rate limits, and the free plan accepts files up to 25 MB. Paid price for `whisper-large-v3` is $0.111 per hour of audio. Your exact limits are on the Limits page in your account.

**OpenAI**

1. Create a key at [platform.openai.com/api-keys](https://platform.openai.com/api-keys). You need credit on the account first.
2. In `.env`:
   ```
   LECTURE_ASR_PROVIDER=openai
   OPENAI_API_KEY=sk-...
   ```
3. `whisper-1` costs $0.006 per minute, about $0.36 per hour of audio. OpenAI marks it as deprecated but it still works and it is still the only OpenAI transcription model that returns timing, so this is what the code uses.

### Summary and questions

**Google Gemini (free tier, what I use)**

1. Go to [aistudio.google.com](https://aistudio.google.com), sign in with a Google account and click **Get API key**.
2. In `.env`:
   ```
   LECTURE_LLM_PROVIDER=gemini
   LECTURE_LLM_MODEL=gemini-3.8-flash
   GEMINI_API_KEY=...
   ```
3. `gemini-3.8-flash` has a free tier, so normal use costs nothing. If you go past it, the paid price is $0.75 per million input tokens and $3.75 per million output tokens (that is the price until 31 December 2026). One lecture is a few thousand tokens, so it is fractions of a cent.

**Groq**

```
LECTURE_LLM_PROVIDER=groq
LECTURE_LLM_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=gsk_...
```

Free plan with rate limits. Paid price for `openai/gpt-oss-120b` is $0.33 per million input tokens and $0.71 per million output tokens.

**OpenAI**

```
LECTURE_LLM_PROVIDER=openai
LECTURE_LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
```

`gpt-4o-mini` is $0.15 per million input tokens and $0.60 per million output tokens.

**Anything else that speaks the OpenAI API**

Local models, OpenRouter, whatever you have:

```
LECTURE_LLM_BASE_URL=http://localhost:11434/v1
LECTURE_LLM_MODEL=qwen2.5:7b
LECTURE_LLM_API_KEY=
```

An empty key means no `Authorization` header is sent, which is what local servers expect.

> Prices are what the providers' own pricing pages said in December 2026. They change, so check before you rely on a number.

## Things it will not do

- It will not invent content. If the model writes questions about something that is not in the transcript, that is the model, not the transcript. Read the questions before you trust them.
- Egyptian dialect comes out worse than formal Arabic, and noisy recordings come out worse than clean ones. A lapel mic or sitting near the front makes a real difference.
- It does not separate two speakers talking over each other.
- A one hour lecture takes a few minutes: mostly the speech-to-text step.

## Tests

```bash
python3 -m unittest discover -s tests
```

The tests need no internet and no keys. They run against a local fake server that answers the same way the real services do.
