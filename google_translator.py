import gradio as gr
from deep_translator import GoogleTranslator # import modules
import os # import for getting file extension name

# supported languages, see deep-translator docs: 
# default return type is a list
# langs_list = GoogleTranslator().get_supported_languages()  
# output: [arabic, french, english etc...]
language_supported = ['afrikaans', 'albanian', 'amharic', 'arabic', 'armenian', 'assamese', 'aymara', 'azerbaijani', 'bambara', 'basque', 'belarusian', 'bengali', 'bhojpuri', 'bosnian', 'bulgarian', 'catalan', 'cebuano', 'chichewa', 'chinese (simplified)', 'chinese (traditional)', 'corsican', 'croatian', 'czech', 'danish', 'dhivehi', 'dogri', 'dutch', 'english', 'esperanto', 'estonian', 'ewe', 'filipino', 'finnish', 'french', 'frisian', 'galician', 'georgian', 'german', 'greek', 'guarani', 'gujarati', 'haitian creole', 'hausa', 'hawaiian', 'hebrew', 'hindi', 'hmong', 'hungarian', 'icelandic', 'igbo', 'ilocano', 'indonesian', 'irish', 'italian', 'japanese', 'javanese', 'kannada', 'kazakh', 'khmer', 'kinyarwanda', 'konkani', 'korean', 'krio', 'kurdish (kurmanji)', 'kurdish (sorani)', 'kyrgyz', 'lao', 'latin', 'latvian', 'lingala', 'lithuanian', 'luganda', 'luxembourgish', 'macedonian', 'maithili', 'malagasy', 'malay', 'malayalam', 'maltese', 'maori', 'marathi', 'meiteilon (manipuri)', 'mizo', 'mongolian', 'myanmar', 'nepali', 'norwegian', 'odia (oriya)', 'oromo', 'pashto', 'persian', 'polish', 'portuguese', 'punjabi', 'quechua', 'romanian', 'russian', 'samoan', 'sanskrit', 'scots gaelic', 'sepedi', 'serbian', 'sesotho', 'shona', 'sindhi', 'sinhala', 'slovak', 'slovenian', 'somali', 'spanish', 'sundanese', 'swahili', 'swedish', 'tajik', 'tamil', 'tatar', 'telugu', 'thai', 'tigrinya', 'tsonga', 'turkish', 'turkmen', 'twi', 'ukrainian', 'urdu', 'uyghur', 'uzbek', 'vietnamese', 'welsh', 'xhosa', 'yiddish', 'yoruba', 'zulu']

def file_processing(upload, target_language_input):
# Text muss vorbearbeitet werden: eingelesen
    path = upload.name
    file_name, extension = os.path.splitext(path) # liest den Dateipfad und die Dateierweiterung ein

    with open(path, 'r', encoding='utf-8') as uploaded_file:
        source = uploaded_file.read()

    def translator(source_text, target_language_input): # meine Übersetzer-Funktion
            target_text = GoogleTranslator(source='auto', target=target_language_input).translate(source_text)
            return target_text

    # Text muss nachbearbeitet werden: neue .txt-Datei definieren und überschreiben
    target_txt = translator(source, target_language_input)
    target_filename = f"target_file_{target_language_input}{extension}"

    with open(target_filename, 'w', encoding='utf-8') as target_file:
        target_file.write(target_txt)

    return target_filename, target_txt


# Gradios GUI
with gr.Blocks(title="google txt translator") as interface:

    gr.Markdown("## Google .txt Translate")
    gr.Markdown("Upload a .txt file and translate it into a language of your choice.")
    gr.Markdown("Faster, without API. Character Limit: 5000")
    with gr.Row(): 
        language_input = gr.Dropdown(language_supported, label="Choose a target language")
        file_input = gr.File(label="Upload a .txt/.csv/.html file", file_count='single', file_types=['.txt', '.csv', '.html'])
   
    with gr.Row():
        output_file = gr.File(label="Download translated file", file_types=['.txt', '.csv', '.html'],type='filepath')
        output_box = gr.Textbox(label='Target text', lines=5)

    with gr.Column():
        translate_button = gr.Button("Translate")
        gr.ClearButton([file_input,language_input,output_file, output_box])
        
    translate_button.click(fn=file_processing, inputs=[file_input,language_input], outputs=[output_file, output_box])


if __name__ == "__main__":
    interface.launch()
