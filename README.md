# Machine Translation GUI (Gradio)

A small web app for translating text files, built with [Gradio](https://www.gradio.app/) as part of an NLP course project.

The app has two pages, reachable from a navbar:

- **KI@JGU** (`jgu_translator.py`): translates `.txt`, `.csv`, `.html`, `.ass` and `.srt` files through the ZDV AI-chat API (OpenAI-compatible endpoint). Requires a personal API key. The model can keep untranslatable terms in the target text. Character limit: 65,000.
- **Google Translate** (`google_translator.py`): translates `.txt`, `.csv` and `.html` files with `deep-translator`. No API key needed. Character limit: 5,000.

## Project structure

```
main.py                  # Entry point: builds the navbar and both pages
jgu_translator.py        # KI@JGU page
google_translator.py     # Google Translate page
sample_textfiles/        # Example inputs for testing
requirements.txt
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

Gradio prints a local URL (usually http://127.0.0.1:7860). Open it in a browser.

## API key and models (KI@JGU page)

- Create a personal key in the ZDV AI chat at https://ki-chat.uni-mainz.de (Settings → Account → API keys). Enter it in the **API Key** field. The key is not stored in the code.
- Pick a model from the **Model** dropdown. The dropdown also accepts custom IDs. Check the exact IDs with `GET https://ki-chat.uni-mainz.de/api/models`.
- Usage rules from the [ZDV AI-chat API usage page](https://www.en-zdv.uni-mainz.de/ai-chat-api-usage/), built into `jgu_translator.py`:
  - At most 1 request per second, one request at a time.
  - At most 200,000 weighted tokens per 5 minutes (output tokens count 4×). The app tracks this per key and waits when needed.
  - HTTP 429 responses are retried with a back-off.
- Long files are split into chunks of about 6,000 characters on line breaks. Each chunk is one request.

## Notes

- Translated files are written next to the app as `translated_<language>.<ext>` (KI@JGU page) or `target_file_<language>.<ext>` (Google page).
- The Google page's language list comes from the `deep-translator` supported-language list.
