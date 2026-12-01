import os
import re
import threading
import time
from collections import deque

import gradio as gr
from openai import OpenAI, APIError, RateLimitError

# ZDV AI-chat API (see https://www.en-zdv.uni-mainz.de/ai-chat-api-usage/)
BASE_URL = "https://ki-chat.uni-mainz.de/api"

# Models named in the ZDV usage docs. Exact IDs can be checked with GET /api/models.
# Custom IDs can be typed into the dropdown.
MODELS = ["GPT OSS 120B", "Qwen3.6", "DeepSeek V4.1 Flash", "Qwen3 235B VL", "Qwen3 Coder 30B"]
DEFAULT_MODEL = "GPT OSS 120B"

# Usage policy limits from the ZDV docs
MIN_REQUEST_INTERVAL = 1.0        # max 1 API request per second
WINDOW_SECONDS = 300              # rolling window for the token budget
WINDOW_TOKEN_BUDGET = 200_000     # weighted tokens per 5 minutes
BUDGET_SAFETY_FACTOR = 0.9        # stay a bit below the limit
MAX_RETRIES = 4                   # retries after HTTP 429

# App-side limits
MAX_CHARS_TOTAL = 65_000          # maximum size of an uploaded file
MAX_CHARS_PER_REQUEST = 6_000     # long files are split into chunks of this size
# Requests are sent one after another, so the "max 2 parallel requests" rule is respected.


class RateLimiter:
    """Keeps requests within the spacing and weighted-token rules of the ZDV API."""

    def __init__(self):
        self.lock = threading.Lock()
        self.last_request = 0.0
        self.usage = deque()  # (timestamp, weighted tokens)

    def wait_turn(self, estimated_weight):
        while True:
            with self.lock:
                now = time.monotonic()
                while self.usage and now - self.usage[0][0] > WINDOW_SECONDS:
                    self.usage.popleft()
                used = sum(weight for _, weight in self.usage)
                interval_wait = max(0.0, MIN_REQUEST_INTERVAL - (now - self.last_request))
                budget = WINDOW_TOKEN_BUDGET * BUDGET_SAFETY_FACTOR
                if used + estimated_weight <= budget:
                    budget_wait = 0.0
                else:
                    budget_wait = (self.usage[0][0] + WINDOW_SECONDS - now) if self.usage else 1.0
                wait = max(interval_wait, budget_wait)
                if wait <= 0:
                    self.last_request = now
                    return
            time.sleep(max(wait, 0.1))

    def record(self, weight):
        with self.lock:
            self.usage.append((time.monotonic(), weight))


# One limiter per API key, because the limits apply to each personal key
_limiters = {}
_limiters_lock = threading.Lock()


def get_limiter(api_key):
    with _limiters_lock:
        if api_key not in _limiters:
            _limiters[api_key] = RateLimiter()
        return _limiters[api_key]


def split_text(text, max_chars):
    """Split text on line boundaries into pieces of at most max_chars (line endings are kept)."""
    chunks, current = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > max_chars:  # a single overlong line
            if current:
                chunks.append(current)
                current = ""
            chunks.append(line[:max_chars])
            line = line[max_chars:]
        if current and len(current) + len(line) > max_chars:
            chunks.append(current)
            current = ""
        current += line
    if current:
        chunks.append(current)
    return chunks


def translate_chunk(client, limiter, model, text, target_language):
    # Rough estimate for the budget check: about 2 characters per token, output weighted 4x
    estimated_weight = max(1, len(text) // 2) * 5

    for attempt in range(MAX_RETRIES):
        limiter.wait_turn(estimated_weight)
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a trained translator."},
                    {"role": "user", "content": (
                        f"Translate the following text in {target_language}.\n"
                        "No further explanation in the response.\n"
                        "Detect and keep any untranslatables in the target text.\n"
                        f"Text: \n {text}"
                    )},
                ],
            )
        except RateLimitError:
            time.sleep(10 * (attempt + 1))  # back off, then try again
            continue
        except APIError as error:
            raise gr.Error(f"KI@JGU API error: {error}")

        usage = response.usage
        if usage is not None:
            limiter.record(4 * usage.completion_tokens + usage.prompt_tokens)
        else:
            limiter.record(estimated_weight)
        return response.choices[0].message.content or ""

    raise gr.Error("The API rate limit is still exceeded. Please wait a few minutes and try again.")


def file_processing(api_key_input, model_input, upload, target_language_input, progress=gr.Progress()):
    if not api_key_input or not api_key_input.strip():
        raise gr.Error("Please enter an API key.")
    if not target_language_input or not target_language_input.strip():
        raise gr.Error("Please enter a target language.")
    if not model_input or not model_input.strip():
        raise gr.Error("Please choose a model.")
    if upload is None:
        raise gr.Error("Please upload a file.")

    api_key = api_key_input.strip()
    model = model_input.strip()
    target_language = target_language_input.strip()

    # Gradio may pass a path string or a file object, depending on the version
    path = upload if isinstance(upload, str) else upload.name
    _, extension = os.path.splitext(path)

    with open(path, 'r', encoding='utf-8') as uploaded_file:
        source = uploaded_file.read()
    if len(source) > MAX_CHARS_TOTAL:
        raise gr.Error(f"The file has {len(source)} characters. The limit is {MAX_CHARS_TOTAL}.")

    client = OpenAI(api_key=api_key, base_url=BASE_URL)
    limiter = get_limiter(api_key)

    chunks = split_text(source, MAX_CHARS_PER_REQUEST)
    translated_parts = []
    for index, chunk in enumerate(chunks, start=1):
        progress((index - 1) / len(chunks), desc=f"Translating part {index} of {len(chunks)}")
        part = translate_chunk(client, limiter, model, chunk, target_language)
        if chunk.endswith("\n") and not part.endswith("\n"):
            part += "\n"
        translated_parts.append(part)
    target_txt = "".join(translated_parts)

    # Language names are used in the file name, so replace characters that are not allowed there
    safe_language = re.sub(r'[^\w-]+', '_', target_language)
    target_filename = f"translated_{safe_language}{extension}"
    with open(target_filename, 'w', encoding='utf-8') as target_file:
        target_file.write(target_txt)

    return target_filename, target_txt


# Gradio GUI
with gr.Blocks(title="jgu txt translator") as interface:
    gr.Markdown("## KI@JGU Translate")
    gr.Markdown("Upload a .txt/.csv/.html/.ass/.srt file and translate it into a language of your choice.")
    gr.Markdown(
        f"Can keep untranslatables in place. Character limit: {MAX_CHARS_TOTAL}. "
        "Long files are split into parts and translated one after another to respect the API rate limits, "
        "so large files can take a few minutes. You need a personal API key. "
        "See https://www.en-zdv.uni-mainz.de/ai-chat-api-usage/ for the usage rules."
    )
    with gr.Row():
        api_input = gr.Textbox(label="API Key", type="password", placeholder="Enter an API key")
        model_input = gr.Dropdown(MODELS, value=DEFAULT_MODEL, allow_custom_value=True, label="Model")
        language_input = gr.Textbox(label="Target language", placeholder='Type a language')
        file_input = gr.File(label="Upload a .txt/.csv/.html file", file_count='single',
                             file_types=['.txt', '.csv', '.html', '.ass', '.srt'])

    with gr.Row():
        output_file = gr.File(label="Download translated file",
                              file_types=['.txt', '.csv', '.html', '.ass', '.srt'], type='filepath')
        output_box = gr.Textbox(label='Target text', lines=5)

    with gr.Column():
        translate_button = gr.Button("Translate")
        gr.ClearButton([file_input, language_input, output_file, output_box])
    translate_button.click(fn=file_processing,
                           inputs=[api_input, model_input, file_input, language_input],
                           outputs=[output_file, output_box])


if __name__ == "__main__":
    interface.launch()
