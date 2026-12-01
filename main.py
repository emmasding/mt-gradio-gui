# !pip install gradio
# !pip install deep-translator
# !pip install openai

import gradio as gr

import jgu_translator, google_translator

with gr.Blocks() as interface:

    # Navbar for the first page
    navbar = gr.Navbar(
        visible=True,
        main_page_name="KI@JGU"
    )

    jgu_translator.interface.render()

with interface.route("Google Translate"):
    google_translator.interface.render()


if __name__ == "__main__":
    interface.launch()